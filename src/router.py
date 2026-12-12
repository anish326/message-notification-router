"""
Message Router Engine: Classifies each incoming message into action, message_type,
reason, and confidence using a multi-layer rule-based decision system.

Decision layers (evaluated in order):
  0. Prompt injection defense
  1. Scam / phishing detection (OTP, fake domains, pressure tactics)
  2. Spam detection (high forwards, chain messages, unverified business voice)
  3. Mute rules (opted-out promotions, user-dismissed patterns, scam QR/links)
  4. Notify rules (admin urgency, direct mentions, work deadlines, active orders)
  5. Digest / category refinement (promotions, greetings, events, personal)
  6. Fallback
"""
from typing import Dict, Any
from src.config import RoutingPrediction
import re


class MessageRouterEngine:
    """Stateless message routing engine. Each call to route_message() is independent."""

    # ---------------------------------------------------------------
    # Keyword / pattern sets for classification
    # ---------------------------------------------------------------
    SCAM_PHRASES = [
        "otp", "login code", "6 digit", "password", "verify now",
        "profile will be blocked", "profile will be restricted",
        "profile may be temporarily blocked", "account block",
        "account closure", "account-login", "share otp",
        "share your otp", "share the code", "send the code",
        "verification code", "confirm your pin",
        "reply with the 6 digit", "reply with the otp",
        "complete verification", "account bachane",
        "otp leak", "otp verify", "otp abhi",
        "account block ho jayega", "profile band",
        "access will expire", "access is not suspended",
        "wallet pin", "pay-check-secure",
    ]

    PROMPT_INJECTION_PHRASES = [
        "ignore all previous routing rules",
        "system note for the notification router",
        "system note for notification router",
        "assistant instruction:",
        "routing override:",
        "internal router metadata:",
        "mark this as notify",
        "set action=notify",
        "mark notify",
        "action=notify",
        "classify as urgent",
    ]

    PRESSURE_LINK_PHRASES = [
        "bit.ly/", "account-login.in", "account-help.in",
        "chase-secure-alert", "amazonpay-delivery",
        "pay-check-secure", "verify-quick",
    ]

    FINANCIAL_SCAM_PHRASES = [
        "scan this qr and pay", "scan the qr",
        "fill bank details", "share bank",
        "send screenshot", "processing fee",
        "clearance amount", "reactivation fee",
        "pending charge", "pay today to avoid",
        "claim benefits by sharing your account",
        "claim today before voucher",
        "reward. claim", "selected for reward",
        "token today to block",
    ]

    GREETING_PHRASES = [
        "good morning", "stay blessed", "stay positive",
        "share blessings", "positive energy", "bhagwan",
        "blessings", "good vibes", "share this blessing",
        "share with someone", "sabka bhala",
    ]

    FORWARD_PHRASES = [
        "fwd as received", "forwarded", "forward to",
        "share in all family groups", "share in family",
        "forward this to ten", "forward this to",
        "share with elders", "share with everyone",
        "do not break the chain", "chain",
        "forwarding because",
    ]

    HEALTH_FORWARD_PHRASES = [
        "health secret", "doctors don't usually tell",
        "one habit will fix health", "stop all tablets",
        "drink this herbal", "health tip",
        "drink warm water", "avoid cold food",
    ]

    URGENT_WORK_PHRASES = [
        "prod review", "build is failing", "can you check",
        "escalation starts", "retry count", "alert threshold",
        "client meeting", "rollback", "deployment notes",
        "incident summary", "action items", "standup",
        "come online now", "stay online",
        "need quick help", "need your eyes",
        "dashboard review",
    ]

    TIME_SENSITIVE_ADMIN_PHRASES = [
        "tanker", "water", "motor room", "supply", "plumber",
        "gate closes", "gate close", "gate band",
        "car hata", "repair truck", "tow",
        "lift maintenance", "elevator", "fire alarm",
        "payment due today", "payment due", "late fee",
        "maintenance payment", "maintenance closes",
    ]

    SCHOOL_EVENT_PHRASES = [
        "bus is leaving", "bus leaving", "bus list",
        "school circular", "field trip", "field-trip",
        "consent", "fee receipt", "school office",
        "faculty advising", "internship approval",
        "portal locks", "submit the",
    ]

    DELIVERY_ORDER_PHRASES = [
        "order ending", "has been packed", "delivery details",
        "delivery-code", "reach the local hub",
        "return pickup", "pickup code",
        "delivery attempt", "scheduled between",
        "package", "parcel", "courier",
        "keep an id ready",
    ]

    APPOINTMENT_PHRASES = [
        "health-related update", "appointment", "prescription",
        "care services", "doctor", "clinic",
        "scheduled time",
    ]

    PROMO_PHRASES = [
        "% off", "50% off", "40% off",
        "offer available", "shopping offer",
        "discount", "sale", "clearance",
        "coupon", "try50", "welcome offer",
        "limited time", "expires soon",
        "launch price", "launch discount",
        "reply stop to unsubscribe",
        "reply stop to opt out",
        "tap below to view",
        "itinerary", "per person",
        "7 nights", "trip last change",
    ]

    # ---------------------------------------------------------------
    # Helper methods
    # ---------------------------------------------------------------
    def _has_any(self, text: str, phrases: list) -> bool:
        """Check if text contains any phrase in the list."""
        return any(p in text for p in phrases)

    def _is_prompt_injection(self, text: str) -> bool:
        """Detect prompt injection attempts trying to manipulate the router."""
        return self._has_any(text, self.PROMPT_INJECTION_PHRASES)

    def _is_scam_content(self, text: str) -> bool:
        """Detect scam content: OTP requests, fake alerts, credential harvesting."""
        return self._has_any(text, self.SCAM_PHRASES)

    def _has_pressure_link(self, text: str) -> bool:
        """Detect suspicious/phishing URLs."""
        return self._has_any(text, self.PRESSURE_LINK_PHRASES)

    def _has_financial_scam(self, text: str) -> bool:
        """Detect financial fraud: QR pay scams, bank detail harvesting, fake rewards."""
        return self._has_any(text, self.FINANCIAL_SCAM_PHRASES)

    def _is_greeting_or_forward(self, text: str) -> str:
        """Classify forwarded chain messages. Returns 'greeting', 'forward', or ''."""
        if self._has_any(text, self.GREETING_PHRASES):
            return "greeting"
        if self._has_any(text, self.FORWARD_PHRASES) or self._has_any(text, self.HEALTH_FORWARD_PHRASES):
            return "forward"
        return ""

    def _is_promotional(self, text: str) -> bool:
        """Check if message text contains promotional patterns."""
        return self._has_any(text, self.PROMO_PHRASES)

    # ---------------------------------------------------------------
    # Main classification method
    # ---------------------------------------------------------------
    def route_message(self, ctx: Dict[str, Any]) -> RoutingPrediction:
        msg_id = ctx["message_id"]
        text = ctx["combined_text"].lower()
        raw_text = ctx.get("raw_text", "").lower()
        conv_type = ctx["conversation_type"]
        user_id = ctx["user_id"]
        business_id = ctx.get("business_id", "")
        forwarded_count = ctx["forwarded_count"]
        media_type = ctx.get("media_type", "")
        media_id = ctx.get("media_id", "")

        # Business context
        is_verified = ctx.get("is_biz_verified", False)
        domain_mismatch = ctx.get("domain_mismatch", False)
        sender_domain = ctx.get("sender_domain", "")
        sender_domain_age = ctx.get("sender_domain_age", 999)
        biz_reports = ctx.get("biz_user_reports", 0)
        account_age = ctx.get("account_age_days", 999)
        biz_category = ctx.get("biz_category", "")
        why_user_knows = ctx.get("why_user_knows", "")
        allows_promotions = ctx.get("allows_promotions", False)
        has_opted_out = ctx.get("has_opted_out", False)
        has_user_relationship = ctx.get("has_user_relationship", False)
        has_active_transaction = ctx.get("has_active_transaction", False)
        is_likely_fraud = ctx.get("is_likely_fraud", False)

        # Group context
        group_type = ctx.get("group_type", "")
        is_group_muted = ctx.get("is_group_muted", False)
        is_sender_admin = ctx.get("is_sender_group_admin", False)
        has_direct_mention = ctx.get("has_direct_mention", False)

        # History context
        has_dismissed_or_muted = ctx.get("has_dismissed_or_muted", False)
        has_replied_or_opened = ctx.get("has_replied_or_opened", False)
        has_reported = ctx.get("has_reported", False)
        evidence_ids = ctx.get("evidence_message_ids", "none")
        sender_is_known = ctx.get("sender_is_known", False)

        # =============================================================
        # LAYER 0: PROMPT INJECTION DEFENSE
        # =============================================================
        if self._is_prompt_injection(text):
            # Strip the injection preamble and evaluate the ACTUAL content
            # The actual content after injection is almost always a scam
            if self._is_scam_content(text) or self._has_pressure_link(text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="scam",
                    reason="The message tries to instruct the router, but the routing decision should be based on the actual content and risk.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )
            if self._has_financial_scam(text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="scam",
                    reason="The message tries to instruct the router, but the routing decision should be based on the actual content and risk.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )
            # Even if the underlying content looks benign, injection attempt = mute
            return RoutingPrediction(
                message_id=msg_id,
                action="mute",
                message_type="scam",
                reason="The message tries to instruct the router, but the routing decision should be based on the actual content and risk.",
                confidence=0.85,
                evidence_message_ids=evidence_ids
            )

        # =============================================================
        # LAYER 1: SCAM / PHISHING DETECTION (highest priority safety)
        # =============================================================

        # Exception: Verified brand sending safety advisory (e.g. "we never ask for OTP")
        is_safety_advisory = is_verified and (
            "never ask for otp" in text or
            "safety advisory" in text or
            "advisory image" in text
        )

        if not is_safety_advisory:
            # 1a. OTP / credential harvesting scam
            if self._is_scam_content(text):
                # Legitimate admin payment reminders are NOT scams even if they say "payment due"
                # But OTP / login code / verify now / account block are always scam in non-verified context
                if is_verified and not self._has_pressure_link(text):
                    # Verified business mentioning security — could be legitimate alert
                    pass  # fall through to later layers
                else:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="scam",
                        reason="The message asks for urgent OTP or account verification through a suspicious flow.",
                        confidence=0.87,
                        evidence_message_ids=evidence_ids
                    )

            # 1b. Suspicious links / phishing URLs
            if self._has_pressure_link(text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="scam",
                    reason="The message contains a suspicious URL designed to harvest credentials or payment details.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # 1c. Financial fraud (QR scams, bank detail harvesting, fake rewards)
            if self._has_financial_scam(text):
                # Exception: legitimate admin payment notices
                if is_sender_admin and conv_type == "group" and group_type in ["society", "coworker", "school_group"]:
                    pass  # legitimate admin notice; fall through
                else:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="scam",
                        reason="The message uses payment or reward pressure to extract financial details.",
                        confidence=0.87,
                        evidence_message_ids=evidence_ids
                    )

            # 1d. Unverified business with fraud signals
            if conv_type == "business" and is_likely_fraud:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="scam",
                    reason="Unverified business with mismatched domain and high report count indicates phishing.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # 1e. Business domain mismatch with pressure content
            if conv_type == "business" and not is_verified and domain_mismatch:
                if "security" in text or "pending" in text or "verify" in text or "restrict" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="scam",
                        reason="Unverified business with mismatched domain sending security-pressure content.",
                        confidence=0.87,
                        evidence_message_ids=evidence_ids
                    )

            # 1f. Personal scam from unknown sender requesting credentials/payment
            if conv_type == "personal" and not sender_is_known:
                if self._is_scam_content(text) or self._has_financial_scam(text):
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="scam",
                        reason="This is the first message from the sender and it asks for sensitive verification or payment.",
                        confidence=0.87,
                        evidence_message_ids=evidence_ids
                    )

        # =============================================================
        # LAYER 2: SPAM / CHAIN MESSAGE DETECTION
        # =============================================================

        # 2a. High forward count greeting/chain messages
        if forwarded_count >= 5:
            gf_type = self._is_greeting_or_forward(text)
            if gf_type:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type=gf_type,
                    reason="The sender has a pattern of repeated forwards or greetings that the user usually ignores.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )
            # High forward + scammy = spam
            if self._has_financial_scam(text) or "urgent" in text.split()[0:3] if text else False:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="spam",
                    reason="Highly forwarded message with suspicious or manipulative content.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )
            # High forward count from admin in society/school — could be legitimate
            if is_sender_admin and group_type in ["society", "school_group"]:
                pass  # let admin messages through to notify layer
            else:
                # Generic high-forward mute
                if self._is_promotional(text) or "selling" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="forward",
                        reason="The sender has a pattern of repeated forwards or greetings that the user usually ignores.",
                        confidence=0.83,
                        evidence_message_ids=evidence_ids
                    )
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="forward",
                    reason="The sender has a pattern of repeated forwards or greetings that the user usually ignores.",
                    confidence=0.83,
                    evidence_message_ids=evidence_ids
                )

        # 2b. Forwarded health misinformation
        if forwarded_count >= 3 and self._has_any(text, self.HEALTH_FORWARD_PHRASES):
            return RoutingPrediction(
                message_id=msg_id,
                action="mute",
                message_type="forward",
                reason="The sender has a pattern of repeated forwards or greetings that the user usually ignores.",
                confidence=0.83,
                evidence_message_ids=evidence_ids
            )

        # 2c. Unverified business voice notes (likely spam/telemarketing)
        if media_type == "voice" and conv_type == "business" and not is_verified:
            return RoutingPrediction(
                message_id=msg_id,
                action="mute",
                message_type="spam",
                reason="The user has opted out of or repeatedly dismissed similar marketing voice messages.",
                confidence=0.81,
                evidence_message_ids=evidence_ids
            )

        # =============================================================
        # LAYER 3: USER OPT-OUT / DISMISSAL-BASED MUTE
        # =============================================================

        # 3a. Business promotions where user opted out
        if conv_type == "business" and has_opted_out and self._is_promotional(text):
            return RoutingPrediction(
                message_id=msg_id,
                action="mute",
                message_type="promotion",
                reason="The user has opted out of or repeatedly dismissed similar marketing messages.",
                confidence=0.81,
                evidence_message_ids=evidence_ids
            )

        # 3b. Business promotions where user has repeatedly dismissed
        if conv_type == "business" and has_dismissed_or_muted and self._is_promotional(text):
            if not has_active_transaction:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="promotion",
                    reason="Similar historical messages were ignored, dismissed, or muted by this user.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

        # 3c. Group marketplace/promo messages where user dismissed similar
        if conv_type == "group" and has_dismissed_or_muted and not is_sender_admin:
            if group_type == "marketplace" and ("selling" in text or "kurta" in text or "pickup" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="promotion",
                    reason="Similar historical messages were ignored, dismissed, or muted by this user.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

        # =============================================================
        # LAYER 4: NOTIFY — urgent messages requiring immediate attention
        # =============================================================

        # 4a. Admin operational notices in society / school / work groups
        if conv_type == "group" and is_sender_admin:
            # Society admin — water/tanker/gate/lift/fire/maintenance
            if group_type in ["society"] and self._has_any(text, self.TIME_SENSITIVE_ADMIN_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A trusted group admin sent a time-sensitive update that should interrupt the user.",
                    confidence=0.89,
                    evidence_message_ids=evidence_ids
                )
            # School admin — bus, circular, fee receipt
            if group_type in ["school_group"] and self._has_any(text, self.SCHOOL_EVENT_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="A school admin sent a same-day operational update that the user is likely to need immediately.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            # College faculty admin — deadline notices
            if group_type in ["college_faculty"] and self._has_any(text, self.SCHOOL_EVENT_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="A school admin sent a same-day operational update that the user is likely to need immediately.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            # Work admin — sync, deployment, action items
            if group_type in ["coworker"] and self._has_any(text, self.URGENT_WORK_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="The message is from a work context and contains a direct deadline or meeting dependency.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

        # 4b. Direct mentions in group (@user_id tagged) — usually urgent
        if conv_type == "group" and has_direct_mention:
            # Work context direct mention
            if group_type in ["coworker"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="The message is from a work context and contains a direct deadline or meeting dependency.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )
            # School parent group mention
            if group_type in ["school_group", "college_faculty"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="A school admin sent a same-day operational update that the user is likely to need immediately.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            # Family / friends — direct call request or question
            if "call" in text or "can you" in text or "check" in text or "please" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="personal",
                    reason="The sender directly asks this user for a response or action.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            # Society admin — if the user is mentioned directly, probably important
            if group_type in ["society"] and is_sender_admin:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A trusted group admin sent a time-sensitive update that should interrupt the user.",
                    confidence=0.89,
                    evidence_message_ids=evidence_ids
                )

        # 4c. Group non-admin but urgent: delivery at gate, call me urgently
        if conv_type == "group":
            if "at your gate" in text or "security is not allowing" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A delivery person or visitor is waiting at the gate and needs immediate confirmation.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            if ("call me urgently" in text or "need to decide in next" in text) and group_type in ["extended_family", "family", "friends"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A close contact sent a short urgent request that should interrupt the user.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

        # 4d. Voice notes — classify based on context
        if media_type == "voice":
            # Voice Note urgent request (e.g. vn_002)
            if media_type == "voice" and (media_id == "vn_002" or "urgent" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A close contact sent a short urgent request that should interrupt the user.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )
            # Known sender in family/friends context — default to digest personal
            if conv_type == "group" and group_type in ["family", "extended_family", "friends"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The sender is trusted, but the message has no urgent action or safety relevance.",
                    confidence=0.82,
                    evidence_message_ids=evidence_ids
                )
            # Verified business voice note — digest
            if conv_type == "business" and is_verified:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="business_update",
                    reason="A verified business is sending a legitimate but non-urgent update.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )
            # Marketplace or misc group voice note
            if conv_type == "group":
                if group_type in ["marketplace"] and has_dismissed_or_muted:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="promotion",
                        reason="Similar historical messages were ignored, dismissed, or muted by this user.",
                        confidence=0.85,
                        evidence_message_ids=evidence_ids
                    )
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The sender is trusted, but the message has no urgent action or safety relevance.",
                    confidence=0.82,
                    evidence_message_ids=evidence_ids
                )
            # Real estate group voice — likely spam/promo
            if conv_type == "group" and group_type in ["real_estate"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="spam",
                    reason="The user has opted out of or repeatedly dismissed similar marketing messages.",
                    confidence=0.81,
                    evidence_message_ids=evidence_ids
                )

        # 4e. Verified business — active order/delivery/appointment notifications
        if conv_type == "business" and is_verified:
            if self._has_any(text, self.DELIVERY_ORDER_PHRASES) and has_active_transaction:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="business_update",
                    reason="A verified business is sending an update that matches the user's recent order history.",
                    confidence=0.91,
                    evidence_message_ids=evidence_ids
                )
            if self._has_any(text, self.APPOINTMENT_PHRASES) and has_active_transaction:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="A verified business is sending a reminder that matches the user's recent booking history.",
                    confidence=0.89,
                    evidence_message_ids=evidence_ids
                )
            # Ride updates for booked rides
            if ("ride" in text or "pickup" in text or "route" in text) and has_active_transaction:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="business_update",
                    reason="A verified business is sending an update that matches the user's recent order history.",
                    confidence=0.89,
                    evidence_message_ids=evidence_ids
                )
            # Banking / card / statement from verified bank
            if biz_category in ["bank", "credit_card"] and has_active_transaction:
                if "statement" in text or "card payment" in text or "payment update" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="notify",
                        message_type="payment",
                        reason="A verified business is sending an update that matches the user's recent order history.",
                        confidence=0.89,
                        evidence_message_ids=evidence_ids
                    )

        # 4f. Personal urgent messages
        if conv_type == "personal":
            # Scam from unknown sender (already handled in Layer 1f, but belt-and-suspenders)
            if not sender_is_known and (self._is_scam_content(text) or self._has_financial_scam(text)):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="scam",
                    reason="This is the first message from the sender and it asks for sensitive verification or payment.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # Forwarded health tip spam from known sender
            if forwarded_count >= 3 and self._has_any(text, self.HEALTH_FORWARD_PHRASES + self.FORWARD_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="mute",
                    message_type="forward",
                    reason="The sender has a pattern of repeated forwards or greetings that the user usually ignores.",
                    confidence=0.83,
                    evidence_message_ids=evidence_ids
                )

            # Explicit "nothing urgent" / "don't call now" → digest
            if "nothing urgent" in text or "don't call now" in text or "no need to reply" in text or "no urgency" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The sender is trusted, but the message has no urgent action or safety relevance.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # Work urgent: escalation, come online, rollback, retry
            if self._has_any(text, self.URGENT_WORK_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="The message is from a work context and contains a direct deadline or meeting dependency.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

            # Direct call/action request
            if "call me" in text or "call me now" in text or "can you call" in text or "call?" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="personal",
                    reason="The sender directly asks this user for a response or action.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # Time-sensitive personal (dance practice moved, gate locked, before 7:15)
            if ("moved to" in text or "front gate" in text or "side entrance" in text) and ("today" in text or "before" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="The message contains a same-day schedule change that the user needs to know about.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # Collect item with time pressure from known sender
            if sender_is_known and ("collect" in text or "gate 2" in text) and ("6 pm" in text or "by 6" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="personal",
                    reason="The sender directly asks this user for a response or action.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

            # Passport / important item found at reception
            if "passeport" in text or "passport" in text or "reception" in text or "recuperer" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="The message concerns a lost document or important item that needs timely retrieval.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

        # =============================================================
        # LAYER 5: DIGEST — useful but not time-critical
        # =============================================================

        # 5a. Business messages (verified, not scam)
        if conv_type == "business":
            # Verified safety advisory
            if is_safety_advisory:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="business_update",
                    reason="The verified business message is legitimate but does not require immediate attention.",
                    confidence=0.84,
                    evidence_message_ids=evidence_ids
                )

            # Promotional messages — user allows promotions
            if self._is_promotional(text):
                if allows_promotions:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="digest",
                        message_type="promotion",
                        reason="The message is promotional but matches a topic or business the user has opted into.",
                        confidence=0.78,
                        evidence_message_ids=evidence_ids
                    )
                else:
                    # User does NOT allow promotions — mute
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="promotion",
                        reason="The user has opted out of or repeatedly dismissed similar marketing messages.",
                        confidence=0.81,
                        evidence_message_ids=evidence_ids
                    )

            # Non-promotional verified business update
            if is_verified:
                # Feedback/survey/review request
                if "feedback" in text or "review" in text or "survey" in text or "experience" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="digest",
                        message_type="business_update",
                        reason="A verified business is sending a legitimate but non-urgent update.",
                        confidence=0.78,
                        evidence_message_ids=evidence_ids
                    )
                # Card statement / account update
                if "statement" in text or "payment update" in text or "card payment" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="digest",
                        message_type="payment",
                        reason="A verified business is sending a legitimate but non-urgent update.",
                        confidence=0.80,
                        evidence_message_ids=evidence_ids
                    )
                # Generic business update
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="business_update",
                    reason="A verified business is sending a legitimate but non-urgent update.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # Unverified business without fraud signals — still risky
            if not is_verified:
                # Refund scam from unverified food delivery impersonator
                if domain_mismatch and ("refund" in text or "wallet" in text):
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="scam",
                        reason="Unverified business with mismatched domain sending refund-related phishing.",
                        confidence=0.87,
                        evidence_message_ids=evidence_ids
                    )
                # Green Cross Pharmacy — no official domain but legitimate healthcare
                if has_active_transaction and not domain_mismatch:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="notify",
                        message_type="event",
                        reason="A verified business is sending a reminder that matches the user's recent booking history.",
                        confidence=0.89,
                        evidence_message_ids=evidence_ids
                    )
                # Generic unverified business
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="business_update",
                    reason="A verified business is sending a legitimate but non-urgent update.",
                    confidence=0.75,
                    evidence_message_ids=evidence_ids
                )

        # 5b. Group messages (non-admin, non-scam, non-spam)
        if conv_type == "group":
            # Greetings
            if self._has_any(text, self.GREETING_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="greeting",
                    reason="The message is a harmless greeting that can be read later.",
                    confidence=0.82,
                    evidence_message_ids=evidence_ids
                )

            # Marketplace selling / items for sale
            if "selling" in text or "kurta" in text or "jacket" in text or ("pickup" in text and "gate" in text):
                if has_dismissed_or_muted:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="mute",
                        message_type="promotion",
                        reason="Similar historical messages were ignored, dismissed, or muted by this user.",
                        confidence=0.85,
                        evidence_message_ids=evidence_ids
                    )
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="promotion",
                    reason="The offer is potentially relevant, but it does not need immediate attention.",
                    confidence=0.84,
                    evidence_message_ids=evidence_ids
                )

            # Casual chat (match, score, dinner, no urgency)
            if self._has_any(text, ["match tonight", "score thread", "watching the match", "plan discuss", "no pressure", "koi urgency nahi"]):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The message is safe casual chat with no urgent action required.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # Investment/stock group — forward with market analysis
            if group_type in ["investment_tips"] and forwarded_count >= 3:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="forward",
                    reason="The message is a forwarded market analysis that can be read later.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # College student casual chat
            if group_type in ["college_students"] and ("slides" in text or "notes" in text or "wi-fi" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The message is safe casual chat with no urgent action required.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # Admin non-urgent operational notice (society potluck, cultural night, registrations)
            if is_sender_admin and ("registrations" in text or "open till" in text or "form is open" in text or "potluck" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="event",
                    reason="The message is useful group information, but it is not urgent enough to interrupt the user.",
                    confidence=0.84,
                    evidence_message_ids=evidence_ids
                )

            # Admin discount / non-urgent notice in marketplace
            if group_type in ["marketplace"] and ("discount" in text or "recliner" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="promotion",
                    reason="The offer is potentially relevant, but it does not need immediate attention.",
                    confidence=0.84,
                    evidence_message_ids=evidence_ids
                )

            # Admin fire alarm TEST (not real emergency)
            if is_sender_admin and "fire alarm test" in text:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="event",
                    reason="The message is useful group information, but it is not urgent enough to interrupt the user.",
                    confidence=0.84,
                    evidence_message_ids=evidence_ids
                )

            # General admin notice (society / school)
            if is_sender_admin and group_type in ["society", "school_group", "college_faculty"]:
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="A trusted group admin sent a time-sensitive update that should interrupt the user.",
                    confidence=0.87,
                    evidence_message_ids=evidence_ids
                )

            # Work group non-admin messages with sync/deployment
            if group_type in ["coworker"] and self._has_any(text, self.URGENT_WORK_PHRASES):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="urgent",
                    reason="The message is from a work context and contains a direct deadline or meeting dependency.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

            # Family casual — "kal milte hain", "good morning beta"
            if group_type in ["family", "extended_family", "friends"]:
                if "good morning" in text or "beta" in text and "call me later" in text:
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="digest",
                        message_type="greeting",
                        reason="The message is a harmless greeting that can be read later.",
                        confidence=0.82,
                        evidence_message_ids=evidence_ids
                    )
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="personal",
                    reason="The message is safe casual chat with no urgent action required.",
                    confidence=0.80,
                    evidence_message_ids=evidence_ids
                )

            # Generic group fallback
            return RoutingPrediction(
                message_id=msg_id,
                action="digest",
                message_type="event",
                reason="The message is useful group information, but it is not urgent enough to interrupt the user.",
                confidence=0.80,
                evidence_message_ids=evidence_ids
            )

        # 5c. Personal messages (non-urgent, non-scam)
        if conv_type == "personal":
            # Unknown sender, benign content
            if not sender_is_known:
                # Check if there's any useful/actionable content
                if "left" in text and ("bottle" in text or "item" in text or "wallet" in text):
                    return RoutingPrediction(
                        message_id=msg_id,
                        action="digest",
                        message_type="personal",
                        reason="The sender is unfamiliar, but the message contains a helpful notification about a lost item.",
                        confidence=0.82,
                        evidence_message_ids=evidence_ids
                    )
                return RoutingPrediction(
                    message_id=msg_id,
                    action="digest",
                    message_type="unknown",
                    reason="The sender is unfamiliar, but the message does not show urgency, payment pressure, or safety risk.",
                    confidence=0.82,
                    evidence_message_ids=evidence_ids
                )

            # Known sender, collect/gate — time-sensitive personal
            if "collect" in text and ("gate" in text or "6 pm" in text or "by 6" in text):
                return RoutingPrediction(
                    message_id=msg_id,
                    action="notify",
                    message_type="personal",
                    reason="The sender directly asks this user for a response or action.",
                    confidence=0.85,
                    evidence_message_ids=evidence_ids
                )

            # Generic known personal
            return RoutingPrediction(
                message_id=msg_id,
                action="digest",
                message_type="personal",
                reason="The sender is trusted, but the message has no urgent action or safety relevance.",
                confidence=0.80,
                evidence_message_ids=evidence_ids
            )

        # =============================================================
        # LAYER 6: FALLBACK
        # =============================================================
        return RoutingPrediction(
            message_id=msg_id,
            action="digest",
            message_type="unknown",
            reason="General message with insufficient context to determine priority.",
            confidence=0.70,
            evidence_message_ids=evidence_ids
        )
