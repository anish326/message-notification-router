import os
import pandas as pd
from typing import Dict, Any, Optional

class DatasetLoader:
    def __init__(self, dataset_dir: str = "dataset"):
        self.dataset_dir = dataset_dir
        self.users: Dict[str, Dict[str, Any]] = {}
        self.groups: Dict[str, Dict[str, Any]] = {}
        self.group_members: Dict[str, Dict[str, Any]] = {}
        self.business_accounts: Dict[str, Dict[str, Any]] = {}
        self.user_business_history: Dict[str, Dict[str, Any]] = {}
        self.message_history: Dict[str, Dict[str, Any]] = {}
        self.message_events: Dict[str, Dict[str, Any]] = {}
        self.images: Dict[str, Dict[str, Any]] = {}
        self.voice_notes: Dict[str, Dict[str, Any]] = {}
        self.daily_summary: Dict[str, Dict[str, Any]] = {}
        
        self.load_all()

    def _read_csv(self, filename: str) -> pd.DataFrame:
        path = os.path.join(self.dataset_dir, filename)
        if os.path.exists(path):
            return pd.read_csv(path).fillna("")
        return pd.DataFrame()

    def load_all(self):
        # 1. Users
        df_users = self._read_csv("users.csv")
        for _, row in df_users.iterrows():
            self.users[str(row.get("user_id", ""))] = row.to_dict()

        # 2. Groups
        df_groups = self._read_csv("groups.csv")
        for _, row in df_groups.iterrows():
            self.groups[str(row.get("group_id", ""))] = row.to_dict()

        # 3. Group Members (Key: user_id:group_id)
        df_gm = self._read_csv("group_members.csv")
        for _, row in df_gm.iterrows():
            key = f"{row.get('user_id', '')}:{row.get('group_id', '')}"
            self.group_members[key] = row.to_dict()

        # 4. Business Accounts
        df_biz = self._read_csv("business_accounts.csv")
        for _, row in df_biz.iterrows():
            self.business_accounts[str(row.get("business_id", ""))] = row.to_dict()

        # 5. User Business History (Key: user_id:business_id)
        df_ubh = self._read_csv("user_business_history.csv")
        for _, row in df_ubh.iterrows():
            key = f"{row.get('user_id', '')}:{row.get('business_id', '')}"
            self.user_business_history[key] = row.to_dict()

        # 6. Message History
        df_mh = self._read_csv("message_history.csv")
        for _, row in df_mh.iterrows():
            self.message_history[str(row.get("message_id", ""))] = row.to_dict()

        # 7. Message Events
        df_me = self._read_csv("message_events.csv")
        for _, row in df_me.iterrows():
            msg_id = str(row.get("message_id", ""))
            self.message_events[msg_id] = row.to_dict()

        # 8. Images
        df_img = self._read_csv("images.csv")
        for _, row in df_img.iterrows():
            img_id = str(row.get("image_id", "") or row.get("media_id", ""))
            self.images[img_id] = row.to_dict()

        # 9. Voice Notes
        df_vn = self._read_csv("voice_notes.csv")
        for _, row in df_vn.iterrows():
            vn_id = str(row.get("voice_note_id", "") or row.get("media_id", ""))
            self.voice_notes[vn_id] = row.to_dict()

        # 10. Daily Notification Summary
        df_dns = self._read_csv("daily_notification_summary.csv")
        for _, row in df_dns.iterrows():
            self.daily_summary[str(row.get("user_id", ""))] = row.to_dict()

    def get_incoming_messages(self) -> pd.DataFrame:
        return self._read_csv("messages.csv")
