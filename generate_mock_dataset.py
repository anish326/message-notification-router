import os
import pandas as pd

def create_mock_dataset(base_dir: str = "dataset"):
    os.makedirs(f"{base_dir}/media/images", exist_ok=True)
    os.makedirs(f"{base_dir}/media/audio", exist_ok=True)

    # 1. users.csv
    users_data = [
        {"user_id": "u1", "name": "Alice", "quiet_hours_start": "22:00", "quiet_hours_end": "07:00", "recent_opens": 45, "recent_replies": 12, "recent_dismissals": 3, "recent_reports": 0},
        {"user_id": "u2", "name": "Bob", "quiet_hours_start": "23:00", "quiet_hours_end": "06:00", "recent_opens": 20, "recent_replies": 5, "recent_dismissals": 15, "recent_reports": 1},
        {"user_id": "u3", "name": "Charlie", "quiet_hours_start": "21:30", "quiet_hours_end": "08:00", "recent_opens": 60, "recent_replies": 30, "recent_dismissals": 2, "recent_reports": 0},
    ]
    pd.DataFrame(users_data).to_csv(f"{base_dir}/users.csv", index=False)

    # 2. groups.csv
    groups_data = [
        {"group_id": "g1", "group_name": "Family Hub", "group_type": "family", "size": 6, "admins": "u1", "recent_activity_score": 0.8},
        {"group_id": "g2", "group_name": "Greenwood Society", "group_type": "society", "size": 150, "admins": "u2;u5", "recent_activity_score": 0.3},
        {"group_id": "g3", "group_name": "Work Dev Team", "group_type": "work", "size": 12, "admins": "u3", "recent_activity_score": 0.9},
    ]
    pd.DataFrame(groups_data).to_csv(f"{base_dir}/groups.csv", index=False)

    # 3. group_members.csv
    group_members_data = [
        {"group_id": "g1", "user_id": "u1", "role": "admin", "read_rate": 0.95, "reply_rate": 0.50, "is_muted": False},
        {"group_id": "g1", "user_id": "u2", "role": "member", "read_rate": 0.80, "reply_rate": 0.20, "is_muted": False},
        {"group_id": "g2", "user_id": "u1", "role": "member", "read_rate": 0.10, "reply_rate": 0.01, "is_muted": True},
        {"group_id": "g3", "user_id": "u3", "role": "admin", "read_rate": 0.99, "reply_rate": 0.75, "is_muted": False},
    ]
    pd.DataFrame(group_members_data).to_csv(f"{base_dir}/group_members.csv", index=False)

    # 4. business_accounts.csv
    business_data = [
        {"business_id": "b1", "brand_name": "FastBank", "is_verified": True, "domain": "fastbank.com", "account_age_days": 1200, "reports_count": 0},
        {"business_id": "b2", "brand_name": "MegaDeals Direct", "is_verified": False, "domain": "megadeals-claim.xyz", "account_age_days": 3, "reports_count": 42},
        {"business_id": "b3", "brand_name": "Zomato Food Delivery", "is_verified": True, "domain": "zomato.com", "account_age_days": 800, "reports_count": 1},
    ]
    pd.DataFrame(business_data).to_csv(f"{base_dir}/business_accounts.csv", index=False)

    # 5. user_business_history.csv
    user_biz_data = [
        {"user_id": "u1", "business_id": "b1", "has_active_order": True, "recent_payments": 2, "opt_in": True, "opt_out": False},
        {"user_id": "u1", "business_id": "b2", "has_active_order": False, "recent_payments": 0, "opt_in": False, "opt_out": True},
        {"user_id": "u2", "business_id": "b3", "has_active_order": True, "recent_payments": 5, "opt_in": True, "opt_out": False},
    ]
    pd.DataFrame(user_biz_data).to_csv(f"{base_dir}/user_business_history.csv", index=False)

    # 6. message_history.csv
    history_data = [
        {"message_id": "m_hist_1", "user_id": "u1", "sender_id": "b1", "message_text": "Your account credit statement for August is ready.", "created_at": "2026-07-25 10:00:00"},
        {"message_id": "m_hist_2", "user_id": "u1", "sender_id": "b2", "message_text": "CONGRATS! You won $10,000 cash! Click http://megadeals-claim.xyz/win to claim now!", "created_at": "2026-07-28 14:20:00"},
        {"message_id": "m_hist_3", "user_id": "u2", "sender_id": "u1", "message_text": "Hey Bob, are we still meeting for lunch today?", "created_at": "2026-07-30 11:30:00"},
    ]
    pd.DataFrame(history_data).to_csv(f"{base_dir}/message_history.csv", index=False)

    # 7. message_events.csv
    events_data = [
        {"message_id": "m_hist_1", "user_id": "u1", "event_type": "opened"},
        {"message_id": "m_hist_2", "user_id": "u1", "event_type": "reported"},
        {"message_id": "m_hist_3", "user_id": "u2", "event_type": "replied"},
    ]
    pd.DataFrame(events_data).to_csv(f"{base_dir}/message_events.csv", index=False)

    # 8. images.csv
    images_data = [
        {"media_id": "img_1", "file_path": "media/images/img_1.jpg", "extracted_text": "SUMMER CLEARANCE SALE! 50% OFF EVERYTHING TODAY ONLY!"},
        {"media_id": "img_2", "file_path": "media/images/img_2.jpg", "extracted_text": "URGENT SAFETY NOTICE: Electricity maintenance on Sunday 9AM to 1PM."},
    ]
    pd.DataFrame(images_data).to_csv(f"{base_dir}/images.csv", index=False)

    # 9. voice_notes.csv
    voice_data = [
        {"media_id": "voice_1", "file_path": "media/audio/voice_1.mp3", "transcription": "Hey Alice, Mom wanted to know if you are coming over for dinner tonight?"},
    ]
    pd.DataFrame(voice_data).to_csv(f"{base_dir}/voice_notes.csv", index=False)

    # 10. daily_notification_summary.csv
    summary_data = [
        {"user_id": "u1", "date": "2026-08-01", "total_notifications_sent": 15, "total_digested": 8, "total_muted": 22},
        {"user_id": "u2", "date": "2026-08-01", "total_notifications_sent": 4, "total_digested": 12, "total_muted": 50},
        {"user_id": "u3", "date": "2026-08-01", "total_notifications_sent": 30, "total_digested": 5, "total_muted": 3},
    ]
    pd.DataFrame(summary_data).to_csv(f"{base_dir}/daily_notification_summary.csv", index=False)

    # 11. sample_messages.csv (Reference format)
    sample_data = [
        {
            "message_id": "m_sample_1",
            "action": "notify",
            "message_type": "personal",
            "reason": "Direct family question requiring prompt reply.",
            "confidence": 0.95,
            "evidence_message_ids": "m_hist_3"
        },
        {
            "message_id": "m_sample_2",
            "action": "mute",
            "message_type": "scam",
            "reason": "Unverified business account sending phishing claim link.",
            "confidence": 0.99,
            "evidence_message_ids": "m_hist_2"
        }
    ]
    pd.DataFrame(sample_data).to_csv(f"{base_dir}/sample_messages.csv", index=False)

    # 12. messages.csv (Incoming messages to route)
    messages_data = [
        {
            "message_id": "msg_101",
            "user_id": "u1",
            "conversation_type": "personal",
            "group_id": "",
            "business_id": "",
            "sender_user_id": "u2",
            "created_at": "2026-08-01 14:05:00",
            "message_text": "Hey Alice, urgent update on the project submission!",
            "media_type": "",
            "media_id": "",
            "forwarded_count": 0
        },
        {
            "message_id": "msg_102",
            "user_id": "u1",
            "conversation_type": "business",
            "group_id": "",
            "business_id": "b2",
            "sender_user_id": "",
            "created_at": "2026-08-01 14:10:00",
            "message_text": "CLAIM YOUR FREE GIFT CARD NOW! Click http://megadeals-claim.xyz/gift",
            "media_type": "",
            "media_id": "",
            "forwarded_count": 5
        },
        {
            "message_id": "msg_103",
            "user_id": "u1",
            "conversation_type": "business",
            "group_id": "",
            "business_id": "b1",
            "sender_user_id": "",
            "created_at": "2026-08-01 14:15:00",
            "message_text": "Your debit card payment of $45.00 to Grocery Mart was successful.",
            "media_type": "",
            "media_id": "",
            "forwarded_count": 0
        },
        {
            "message_id": "msg_104",
            "user_id": "u1",
            "conversation_type": "group",
            "group_id": "g2",
            "business_id": "",
            "sender_user_id": "u2",
            "created_at": "2026-08-01 14:20:00",
            "message_text": "Good morning society members! Happy Sunday!",
            "media_type": "image",
            "media_id": "img_1",
            "forwarded_count": 10
        },
        {
            "message_id": "msg_105",
            "user_id": "u1",
            "conversation_type": "personal",
            "group_id": "",
            "business_id": "",
            "sender_user_id": "u2",
            "created_at": "2026-08-01 14:25:00",
            "message_text": "",
            "media_type": "voice",
            "media_id": "voice_1",
            "forwarded_count": 0
        }
    ]
    pd.DataFrame(messages_data).to_csv(f"{base_dir}/messages.csv", index=False)

    # 13. output.csv (Blank submission template)
    output_df = pd.DataFrame(columns=["message_id", "action", "message_type", "reason", "confidence", "evidence_message_ids"])
    output_df.to_csv(f"{base_dir}/output.csv", index=False)

    print(f"Mock dataset successfully created at '{base_dir}' with all 13 required CSV files.")

if __name__ == "__main__":
    create_mock_dataset()
