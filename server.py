import os
import json
import urllib.parse
from http.server import HTTPServer, SimpleHTTPRequestHandler
import webbrowser
import pandas as pd

from src.data_loader import DatasetLoader
from src.multimodal import MultimodalProcessor
from src.context_builder import ContextBuilder
from src.router import MessageRouterEngine
from src.packager import SubmissionPackager

DATASET_DIR = "dataset"
loader = None
multimodal_proc = None
context_builder = None
router_engine = None

def init_engine():
    global loader, multimodal_proc, context_builder, router_engine
    if loader is None:
        loader = DatasetLoader(DATASET_DIR)
        multimodal_proc = MultimodalProcessor(loader.images, loader.voice_notes)
        context_builder = ContextBuilder(loader)
        router_engine = MessageRouterEngine()

class AgentWebHandler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # Serve static web_ui files
        parsed = urllib.parse.urlparse(path)
        rel_path = parsed.path.lstrip('/')
        if not rel_path or rel_path == "":
            rel_path = "index.html"
        return os.path.join(os.path.dirname(__file__), "web_ui", rel_path)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/messages":
            self.send_api_messages()
        elif parsed.path == "/api/sample_test":
            self.send_api_sample_test()
        elif parsed.path == "/api/stats":
            self.send_api_stats()
        elif parsed.path.startswith("/media/"):
            # Serve media files from dataset/media/
            media_rel = parsed.path.replace("/media/", "")
            file_path = os.path.join(DATASET_DIR, "media", media_rel)
            if os.path.exists(file_path):
                self.send_response(200)
                if file_path.endswith(".jpg") or file_path.endswith(".jpeg"):
                    self.send_header("Content-type", "image/jpeg")
                elif file_path.endswith(".mp3"):
                    self.send_header("Content-type", "audio/mpeg")
                else:
                    self.send_header("Content-type", "application/octet-stream")
                self.end_headers()
                with open(file_path, "rb") as f:
                    self.wfile.write(f.read())
            else:
                self.send_error(404, "Media file not found")
        else:
            super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/route":
            content_len = int(self.headers.get("Content-Length", 0))
            post_body = self.rfile.read(content_len)
            data = json.loads(post_body.decode("utf-8"))
            self.send_api_route(data)
        elif parsed.path == "/api/run_pipeline":
            self.send_api_run_pipeline()
        else:
            self.send_error(404, "API endpoint not found")

    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode("utf-8"))

    def send_api_messages(self):
        init_engine()
        messages_df = loader.get_incoming_messages()
        res = []
        for idx, row in messages_df.iterrows():
            ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
            pred = router_engine.route_message(ctx)
            item = pred.to_csv_dict()
            item["combined_text"] = ctx["combined_text"]
            item["conversation_type"] = ctx["conversation_type"]
            item["in_quiet_hours"] = ctx["in_quiet_hours"]
            item["is_group_muted"] = ctx["is_group_muted"]
            item["is_sender_group_admin"] = ctx["is_sender_group_admin"]
            item["is_biz_verified"] = ctx["is_biz_verified"]
            item["media_type"] = ctx["media_type"]
            item["media_id"] = ctx["media_id"]
            res.append(item)
        self.send_json({"messages": res})

    def send_api_stats(self):
        init_engine()
        messages_df = loader.get_incoming_messages()
        notify_cnt = 0
        digest_cnt = 0
        mute_cnt = 0
        categories = {}

        for idx, row in messages_df.iterrows():
            ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
            pred = router_engine.route_message(ctx)
            if pred.action == "notify":
                notify_cnt += 1
            elif pred.action == "digest":
                digest_cnt += 1
            elif pred.action == "mute":
                mute_cnt += 1
            
            categories[pred.message_type] = categories.get(pred.message_type, 0) + 1

        self.send_json({
            "total_messages": len(messages_df),
            "notify": notify_cnt,
            "digest": digest_cnt,
            "mute": mute_cnt,
            "categories": categories
        })

    def send_api_sample_test(self):
        init_engine()
        sample_path = os.path.join(DATASET_DIR, "sample_messages.csv")
        if not os.path.exists(sample_path):
            self.send_json({"error": "Sample messages not found"}, 404)
            return

        samples_df = pd.read_csv(sample_path).fillna("")
        results = []
        correct_action = 0
        correct_type = 0

        for idx, row in samples_df.iterrows():
            ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
            pred = router_engine.route_message(ctx)
            gt_action = str(row.get("action", ""))
            gt_type = str(row.get("message_type", ""))
            gt_ev = str(row.get("evidence_message_ids", "none"))

            action_pass = (pred.action == gt_action)
            type_pass = (pred.message_type == gt_type)

            if action_pass:
                correct_action += 1
            if type_pass:
                correct_type += 1

            results.append({
                "message_id": str(row.get("message_id", "")),
                "gt_action": gt_action,
                "pred_action": pred.action,
                "gt_type": gt_type,
                "pred_type": pred.message_type,
                "gt_evidence": gt_ev,
                "pred_evidence": pred.evidence_message_ids,
                "action_pass": action_pass,
                "type_pass": type_pass,
                "reason": pred.reason,
                "confidence": pred.confidence
            })

        action_acc = (correct_action / len(samples_df)) * 100
        type_acc = (correct_type / len(samples_df)) * 100

        self.send_json({
            "total": len(samples_df),
            "action_accuracy": round(action_acc, 2),
            "type_accuracy": round(type_acc, 2),
            "results": results
        })

    def send_api_route(self, data):
        init_engine()
        user_input = data.get("text", "")
        message_id = data.get("message_id", "custom_msg")
        override_quiet = data.get("in_quiet_hours", False)
        override_admin = data.get("is_admin", False)
        override_verified = data.get("is_verified", False)

        # Check if input matches dataset message ID
        messages_df = loader.get_incoming_messages()
        matched_row = None
        for _, r in messages_df.iterrows():
            if str(r.get("message_id", "")) == message_id or str(r.get("message_id", "")) == user_input:
                matched_row = r.to_dict()
                break

        if matched_row is None:
            matched_row = {
                "message_id": message_id,
                "user_id": data.get("user_id", "u1"),
                "conversation_type": data.get("conversation_type", "personal"),
                "group_id": data.get("group_id", ""),
                "business_id": data.get("business_id", ""),
                "sender_user_id": data.get("sender_id", "u2"),
                "created_at": "2026-08-01 14:00:00",
                "message_text": user_input,
                "media_type": data.get("media_type", ""),
                "media_id": data.get("media_id", ""),
                "forwarded_count": int(data.get("forwarded_count", 0))
            }

        ctx = context_builder.build_enriched_context(matched_row, multimodal_proc)
        if override_quiet:
            ctx["in_quiet_hours"] = True
        if override_admin:
            ctx["is_sender_group_admin"] = True
        if override_verified:
            ctx["is_biz_verified"] = True

        pred = router_engine.route_message(ctx)

        self.send_json({
            "prediction": pred.to_csv_dict(),
            "context": {
                "combined_text": ctx["combined_text"],
                "conversation_type": ctx["conversation_type"],
                "in_quiet_hours": ctx["in_quiet_hours"],
                "is_group_muted": ctx["is_group_muted"],
                "is_sender_group_admin": ctx["is_sender_group_admin"],
                "has_direct_mention": ctx["has_direct_mention"],
                "is_biz_verified": ctx["is_biz_verified"],
                "domain": ctx["domain"],
                "has_active_order": ctx["has_active_order"],
                "has_opted_out": ctx["has_opted_out"],
                "evidence_message_ids": ctx["evidence_message_ids"]
            }
        })

    def send_api_run_pipeline(self):
        init_engine()
        messages_df = loader.get_incoming_messages()
        predictions = []
        for idx, row in messages_df.iterrows():
            ctx = context_builder.build_enriched_context(row.to_dict(), multimodal_proc)
            pred = router_engine.route_message(ctx)
            predictions.append(pred.to_csv_dict())

        out_path = "output.csv"
        zip_path = "code.zip"
        pd.DataFrame(predictions).to_csv(out_path, index=False)
        SubmissionPackager.validate_output(out_path)
        SubmissionPackager.build_code_zip(zip_path)

        self.send_json({
            "status": "success",
            "message": f"Generated {len(predictions)} predictions in {out_path} and built {zip_path}",
            "output_path": out_path,
            "zip_path": zip_path
        })

def start_server(port=8000, open_browser=True):
    server_address = ('', port)
    httpd = HTTPServer(server_address, AgentWebHandler)
    url = f"http://localhost:{port}"
    print(f"\n[+] WhatsApp Notification Router Web UI running at: {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[+] Web server stopped.")
        httpd.server_close()

if __name__ == "__main__":
    start_server()
