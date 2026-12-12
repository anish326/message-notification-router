"""
Context Builder: Enriches each incoming message with user, group, business,
media, and historical evidence context for the router engine.
"""
from typing import Dict, Any, List, Tuple
from datetime import datetime

def to_bool(val) -> bool:
    """Coerce CSV cell values to boolean (handles int 0/1, str 'true'/'false')."""
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val > 0
    s = str(val).strip().lower()
    return s in ["true", "1", "t", "yes", "y"]

def safe_int(val, default=0) -> int:
    """Safely cast value to int."""
    try:
        return int(float(val))
    except (ValueError, TypeError):
        return default

class ContextBuilder:
    def __init__(self, loader):
        self.loader = loader

    # ------------------------------------------------------------------
    # Quiet hours (DND window) check
    # ------------------------------------------------------------------
    def is_in_quiet_hours(self, user_id: str, created_at_str: str) -> bool:
        """Check if message timestamp falls within user's do_not_disturb_window."""
        user_info = self.loader.users.get(str(user_id), {})
        # Actual CSV column: do_not_disturb_window  e.g. "22:00-07:00"
        dnd = str(user_info.get("do_not_disturb_window", "")).strip()
        if not dnd or "-" not in dnd:
            return False

        try:
            parts = dnd.split("-")
            start_str = parts[0].strip()
            end_str = parts[1].strip()
            # Parse message timestamp (handles both "%Y-%m-%d %H:%M" and "%Y-%m-%d %H:%M:%S")
            ca = str(created_at_str).strip()
            try:
                dt = datetime.strptime(ca, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                dt = datetime.strptime(ca, "%Y-%m-%d %H:%M")
            msg_time = dt.time()
            start_t = datetime.strptime(start_str, "%H:%M").time()
            end_t = datetime.strptime(end_str, "%H:%M").time()

            if start_t <= end_t:
                return start_t <= msg_time <= end_t
            else:
                # Overnight window: e.g. 22:00-07:00
                return msg_time >= start_t or msg_time <= end_t
        except Exception:
            return False

    # ------------------------------------------------------------------
    # Historical evidence linker
    # ------------------------------------------------------------------
    def get_user_history_reaction(
        self,
        user_id: str,
        sender_id: str,
        business_id: str,
        group_id: str = "",
        media_id: str = "",
        text: str = "",
        incoming_msg_id: str = ""
    ) -> Tuple[bool, bool, bool, str]:
        """
        Returns:
            has_dismissed_or_muted: user dismissed/muted/reported similar past messages
            has_replied_or_opened: user opened/replied to similar past messages
            has_reported: user reported similar past messages
            evidence_ids: semicolon-separated history message IDs (max 2), or "none"
        """
        evidences: List[str] = []
        has_dismissed_or_muted = False
        has_replied_or_opened = False
        has_reported = False

        u_str = str(user_id).strip()
        b_str = str(business_id).strip()
        g_str = str(group_id).strip()
        s_str = str(sender_id).strip()
        m_str = str(media_id).strip()
        inc_str = str(incoming_msg_id).strip()

        # Priority matching:
        # 1. User + Business ID match
        # 2. User + Group + Sender match
        # 3. User + Sender match
        # 4. User + Media ID match
        # 5. Sender match across any user
        # 6. Business match across any user
        # 7. Group match across any user
        # 8. User's general message history

        user_hist = []
        for msg_id, hist_row in self.loader.message_history.items():
            h_user = str(hist_row.get("user_id", "")).strip()
            if h_user == u_str:
                user_hist.append((msg_id, hist_row))

        # Check user-specific direct matches first
        for msg_id, hist_row in user_hist:
            h_biz = str(hist_row.get("business_id", "")).strip()
            h_group = str(hist_row.get("group_id", "")).strip()
            h_sender = str(hist_row.get("sender_user_id", "")).strip()
            h_media = str(hist_row.get("media_id", "")).strip()

            match = False
            if b_str and b_str == h_biz:
                match = True
            elif g_str and s_str and h_group == g_str and h_sender == s_str:
                match = True
            elif s_str and h_sender == s_str:
                match = True
            elif m_str and h_media == m_str:
                match = True

            if match:
                evidences.append(msg_id)

                event_row = self.loader.message_events.get(msg_id, {})
                dismissed = safe_int(event_row.get("notification_dismissed", 0)) > 0
                muted = safe_int(event_row.get("muted_after_message", 0)) > 0
                reported = safe_int(event_row.get("message_reported", 0)) > 0
                opened = safe_int(event_row.get("message_opened", 0)) > 0
                replied = safe_int(event_row.get("message_replied", 0)) > 0

                if dismissed or muted or reported:
                    has_dismissed_or_muted = True
                if reported:
                    has_reported = True
                if opened or replied:
                    has_replied_or_opened = True

        # Fallback evidence discovery if no direct user match exists
        if not evidences:
            # Fallback 1: Sender match across any user
            if s_str:
                for msg_id, hist_row in self.loader.message_history.items():
                    if str(hist_row.get("sender_user_id", "")).strip() == s_str:
                        evidences.append(msg_id)

            # Fallback 2: Business match across any user
            if not evidences and b_str:
                for msg_id, hist_row in self.loader.message_history.items():
                    if str(hist_row.get("business_id", "")).strip() == b_str:
                        evidences.append(msg_id)

            # Fallback 3: Group match across any user
            if not evidences and g_str:
                for msg_id, hist_row in self.loader.message_history.items():
                    if str(hist_row.get("group_id", "")).strip() == g_str:
                        evidences.append(msg_id)

            # Fallback 4: User's general message history
            if not evidences and user_hist:
                for msg_id, _ in user_hist:
                    evidences.append(msg_id)

        # Deduplicate preserving order
        unique_evidences: List[str] = []
        for e in evidences:
            if e not in unique_evidences:
                unique_evidences.append(e)

        evidence_str = ";".join(unique_evidences[:2]) if unique_evidences else "none"
        return has_dismissed_or_muted, has_replied_or_opened, has_reported, evidence_str

    # ------------------------------------------------------------------
    # Business account fraud signal detection
    # ------------------------------------------------------------------
    def _get_business_context(self, business_id: str, user_id: str) -> Dict[str, Any]:
        """Extract rich business context from business_accounts.csv and user_business_history.csv."""
        biz_info = self.loader.business_accounts.get(str(business_id), {})

        # Verification flag: actual column is 'verified' (int 0/1)
        is_verified = safe_int(biz_info.get("verified", 0)) == 1

        # Domain mismatch detection
        official_domain = str(biz_info.get("official_domain", "")).strip().lower()
        sender_domain = str(biz_info.get("domain_used_by_sender", "")).strip().lower()
        domain_mismatch = bool(official_domain and sender_domain and official_domain != sender_domain)

        # Sender domain age (very young = suspicious)
        sender_domain_age = safe_int(biz_info.get("domain_used_by_sender_age_days", 999))

        # User reports (30d) on this business
        biz_user_reports = safe_int(biz_info.get("user_reports_30d", 0))

        # Account age
        account_age_days = safe_int(biz_info.get("account_age_days", 999))

        # Brand/category info
        brand_name = str(biz_info.get("brand_name", "")).strip()
        category = str(biz_info.get("category", "")).strip()

        # User-business history
        user_biz_key = f"{user_id}:{business_id}"
        user_biz_info = self.loader.user_business_history.get(user_biz_key, {})
        why_user_knows = str(user_biz_info.get("why_user_knows_account", "")).strip().lower()
        allows_promotions = safe_int(user_biz_info.get("allows_promotions", 0)) == 1
        opted_out_at = str(user_biz_info.get("promotions_opted_out_at", "")).strip()
        has_opted_out = bool(opted_out_at and opted_out_at != "")
        has_user_relationship = bool(user_biz_info)  # any history row exists

        # Active transactional signals
        active_signals = [
            "delivery_expected_today", "recent_grocery_delivery", "recent_return_pickup",
            "ride_booked_today", "upcoming_clinic_appointment", "active_bank_account",
            "active_payment_wallet", "recent_card_payment", "active_credit_card",
            "prescription_refill", "confirmed_travel_booking", "recent_flight_booking",
            "frequent_delivery_updates", "recent_delivery_order", "recent_product_purchase",
            "monthly_utility_bill", "monthly_maintenance_payment", "monthly_mobile_bill",
            "frequent_food_orders", "recent_food_order", "recent_return_pickup",
            "hotel_booking", "restaurant_reservation", "caregiver_insurance_claim",
            "medicine_order", "prescription_order", "active_us_bank_account",
            "active_global_bank_account", "work_vendor_payment", "office_delivery_order",
            "society_payment_receipt", "active_sale_subscription", "trading_account_update",
            "vehicle_insurance_renewal", "vehicle_service_booking", "traffic_challan_notice",
            "health_product_order", "quick_delivery_orders", "repair_booking",
            "recent_movie_booking", "recent_movie_feedback", "security_incident_updates",
        ]
        has_active_transaction = any(sig in why_user_knows for sig in active_signals)

        # Fraud signals: domain mismatch + unverified + young domain + high reports
        is_likely_fraud = (
            (not is_verified and domain_mismatch) or
            (not is_verified and biz_user_reports >= 20) or
            (not is_verified and sender_domain_age <= 20 and account_age_days <= 40)
        )

        return {
            "is_biz_verified": is_verified,
            "domain_mismatch": domain_mismatch,
            "official_domain": official_domain,
            "sender_domain": sender_domain,
            "sender_domain_age": sender_domain_age,
            "biz_user_reports": biz_user_reports,
            "account_age_days": account_age_days,
            "brand_name": brand_name,
            "category": category,
            "why_user_knows": why_user_knows,
            "allows_promotions": allows_promotions,
            "has_opted_out": has_opted_out,
            "has_user_relationship": has_user_relationship,
            "has_active_transaction": has_active_transaction,
            "is_likely_fraud": is_likely_fraud,
            "biz_info": biz_info,
        }

    # ------------------------------------------------------------------
    # Main enriched context builder
    # ------------------------------------------------------------------
    def build_enriched_context(self, row: Dict[str, Any], multimodal_proc) -> Dict[str, Any]:
        msg_id = str(row.get("message_id", ""))
        user_id = str(row.get("user_id", ""))
        conv_type = str(row.get("conversation_type", ""))
        group_id = str(row.get("group_id", "")).strip()
        business_id = str(row.get("business_id", "")).strip()
        sender_user_id = str(row.get("sender_user_id", "")).strip()
        created_at = str(row.get("created_at", ""))
        raw_text = str(row.get("message_text", ""))
        media_type = str(row.get("media_type", "")).strip()
        media_id = str(row.get("media_id", "")).strip()
        forwarded_count = safe_int(row.get("forwarded_count", 0))

        # 1. Resolve multimodal text (OCR / ASR)
        multimodal_text = ""
        if media_type == "image" and media_id:
            multimodal_text = multimodal_proc.extract_image_content(media_id)
        elif media_type == "voice" and media_id:
            multimodal_text = multimodal_proc.transcribe_voice_note(media_id)

        combined_text = f"{raw_text} {multimodal_text}".strip()

        # 2. Quiet Hours check
        in_quiet_hours = self.is_in_quiet_hours(user_id, created_at)

        # 3. Group Context
        group_info = self.loader.groups.get(group_id, {})
        group_type = str(group_info.get("group_type", ""))

        group_member_key = f"{user_id}:{group_id}"
        group_member_info = self.loader.group_members.get(group_member_key, {})
        # Actual column: group_muted_by_user (int 0/1)
        is_group_muted = safe_int(group_member_info.get("group_muted_by_user", 0)) > 0
        user_group_role = str(group_member_info.get("role", ""))

        # Check if sender is a group admin
        is_sender_group_admin = False
        if group_id and sender_user_id:
            sender_group_key = f"{sender_user_id}:{group_id}"
            sender_group_info = self.loader.group_members.get(sender_group_key, {})
            is_sender_group_admin = str(sender_group_info.get("role", "")).strip().lower() == "admin"

        # Check direct mention (@user_id in text)
        has_direct_mention = bool(user_id and user_id in combined_text)

        # 4. Business context (full fraud + relationship signal extraction)
        biz_ctx = self._get_business_context(business_id, user_id)

        # 5. User Reaction History & Evidence Linker
        has_dismissed_or_muted, has_replied_or_opened, has_reported, evidence_ids = \
            self.get_user_history_reaction(
                user_id, sender_user_id, business_id, group_id, media_id,
                combined_text.lower(), msg_id
            )

        # 6. Sender familiarity for personal messages
        sender_is_known = False
        if conv_type == "personal" and sender_user_id:
            # Known if there's history with this sender
            for _, hist_row in self.loader.message_history.items():
                h_user = str(hist_row.get("user_id", "")).strip()
                h_sender = str(hist_row.get("sender_user_id", "")).strip()
                if h_user == user_id and h_sender == sender_user_id:
                    sender_is_known = True
                    break

        return {
            "message_id": msg_id,
            "user_id": user_id,
            "conversation_type": conv_type,
            "group_id": group_id,
            "group_type": group_type,
            "business_id": business_id,
            "sender_user_id": sender_user_id,
            "created_at": created_at,
            "combined_text": combined_text,
            "raw_text": raw_text,
            "media_type": media_type,
            "media_id": media_id,
            "forwarded_count": forwarded_count,
            "in_quiet_hours": in_quiet_hours,
            "group_info": group_info,
            "is_group_muted": is_group_muted,
            "user_group_role": user_group_role,
            "is_sender_group_admin": is_sender_group_admin,
            "has_direct_mention": has_direct_mention,
            # Business context (flattened)
            "is_biz_verified": biz_ctx["is_biz_verified"],
            "domain_mismatch": biz_ctx["domain_mismatch"],
            "official_domain": biz_ctx["official_domain"],
            "sender_domain": biz_ctx["sender_domain"],
            "sender_domain_age": biz_ctx["sender_domain_age"],
            "biz_user_reports": biz_ctx["biz_user_reports"],
            "account_age_days": biz_ctx["account_age_days"],
            "brand_name": biz_ctx["brand_name"],
            "biz_category": biz_ctx["category"],
            "why_user_knows": biz_ctx["why_user_knows"],
            "allows_promotions": biz_ctx["allows_promotions"],
            "has_opted_out": biz_ctx["has_opted_out"],
            "has_user_relationship": biz_ctx["has_user_relationship"],
            "has_active_transaction": biz_ctx["has_active_transaction"],
            "is_likely_fraud": biz_ctx["is_likely_fraud"],
            "biz_info": biz_ctx["biz_info"],
            # History signals
            "has_dismissed_or_muted": has_dismissed_or_muted,
            "has_replied_or_opened": has_replied_or_opened,
            "has_reported": has_reported,
            "evidence_message_ids": evidence_ids,
            "sender_is_known": sender_is_known,
        }
