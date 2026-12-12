import os
import zipfile
import pandas as pd
from src.config import ALLOWED_ACTIONS, ALLOWED_MESSAGE_TYPES

class SubmissionPackager:
    @staticmethod
    def validate_output(output_csv_path: str = "output.csv") -> bool:
        if not os.path.exists(output_csv_path):
            print(f"[ERROR] Output file '{output_csv_path}' does not exist.")
            return False

        df = pd.read_csv(output_csv_path).fillna("")
        expected_cols = ["message_id", "action", "message_type", "reason", "confidence", "evidence_message_ids"]
        
        if list(df.columns) != expected_cols:
            print(f"[ERROR] Columns mismatch! Found: {list(df.columns)}, Expected: {expected_cols}")
            return False

        for idx, row in df.iterrows():
            action = str(row["action"])
            msg_type = str(row["message_type"])
            conf = float(row["confidence"])
            evidence = str(row["evidence_message_ids"])

            if action not in ALLOWED_ACTIONS:
                print(f"[ERROR] Row {idx}: Invalid action '{action}'. Allowed: {ALLOWED_ACTIONS}")
                return False

            if msg_type not in ALLOWED_MESSAGE_TYPES:
                print(f"[ERROR] Row {idx}: Invalid message_type '{msg_type}'. Allowed: {ALLOWED_MESSAGE_TYPES}")
                return False

            if not (0.0 <= conf <= 1.0):
                print(f"[ERROR] Row {idx}: Invalid confidence {conf}. Must be between 0 and 1.")
                return False

            if not evidence:
                print(f"[ERROR] Row {idx}: evidence_message_ids cannot be empty. Use 'none' if no evidence.")
                return False

        print(f"[SUCCESS] 'output.csv' validation passed with {len(df)} predictions.")
        return True

    @staticmethod
    def build_code_zip(zip_path: str = "code.zip"):
        files_to_zip = []
        for root, dirs, files in os.walk("."):
            if "dataset" in root or "__pycache__" in root or ".git" in root or ".venv" in root or ".brain" in root:
                continue
            for file in files:
                if file.endswith((".py", ".txt", ".md", ".json", ".yaml", ".yml", ".csv")) and file not in ["output.csv", "code.zip", "source_code.zip"]:
                    rel_path = os.path.join(root, file)
                    files_to_zip.append(rel_path)

        for out_zip in [zip_path, "source_code.zip"]:
            with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zipf:
                for file in files_to_zip:
                    zipf.write(file, os.path.relpath(file, "."))

        print(f"[SUCCESS] Successfully created '{zip_path}' and 'source_code.zip' with {len(files_to_zip)} source files.")
