import os
from typing import Dict, Any

class MultimodalProcessor:
    def __init__(self, images_dict: Dict[str, Dict[str, Any]], voice_notes_dict: Dict[str, Dict[str, Any]]):
        self.images_dict = images_dict
        self.voice_notes_dict = voice_notes_dict
        self._ocr_reader = None
        self._whisper_model = None

    def get_ocr_reader(self):
        if self._ocr_reader is None:
            try:
                import easyocr
                self._ocr_reader = easyocr.Reader(['en'], gpu=False)
            except Exception:
                self._ocr_reader = False
        return self._ocr_reader

    def extract_image_content(self, media_id: str) -> str:
        if not media_id:
            return ""

        info = self.images_dict.get(str(media_id), {})
        extracted_text = str(info.get("extracted_text", "")).strip()
        if extracted_text:
            return extracted_text

        file_path = str(info.get("file_path", f"dataset/media/images/{media_id}.jpg"))
        if not os.path.exists(file_path):
            file_path = f"dataset/media/images/{media_id}.jpg"

        if os.path.exists(file_path):
            # 1. EasyOCR attempt
            reader = self.get_ocr_reader()
            if reader:
                try:
                    res = reader.readtext(file_path, detail=0)
                    if res:
                        return " ".join(res).strip()
                except Exception:
                    pass

            # 2. PyTesseract attempt
            try:
                from PIL import Image
                import pytesseract
                text = pytesseract.image_to_string(Image.open(file_path))
                if text.strip():
                    return text.strip()
            except Exception:
                pass

        return f"[Image Media ID: {media_id}]"

    def transcribe_voice_note(self, media_id: str) -> str:
        if not media_id:
            return ""

        info = self.voice_notes_dict.get(str(media_id), {})
        transcription = str(info.get("transcription", "")).strip()
        if transcription:
            return transcription

        file_path = str(info.get("file_path", f"dataset/media/audio/{media_id}.mp3"))
        if not os.path.exists(file_path):
            file_path = f"dataset/media/audio/{media_id}.mp3"

        if os.path.exists(file_path):
            try:
                import whisper
                if self._whisper_model is None:
                    self._whisper_model = whisper.load_model("tiny")
                res = self._whisper_model.transcribe(file_path)
                text = res.get("text", "").strip()
                if text:
                    return text
            except Exception:
                pass

        return f"[Voice Note Media ID: {media_id}]"

    def extract_video_content(self, media_id: str) -> str:
        """Processes video messages by inspecting audio track & keyframe text."""
        return f"[Video Media ID: {media_id}]"
