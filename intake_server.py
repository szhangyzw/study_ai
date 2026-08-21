"""Small local server for the V1 '新增错题' intake workflow.
Run: python3 intake_server.py
Open: http://127.0.0.1:8766/化学学习小助手.html
"""
import json
import mimetypes
import re
import shutil
import uuid
from datetime import datetime
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "intake_data"
UPLOAD_DIR = DATA_DIR / "uploads"
RECORD_FILE = DATA_DIR / "records.json"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


class IntakeStore:
    def __init__(self, base=DATA_DIR):
        self.base = Path(base)
        self.uploads = self.base / "uploads"
        self.record_file = self.base / "records.json"
        self.uploads.mkdir(parents=True, exist_ok=True)
        if not self.record_file.exists():
            self._save({"records": [], "pending_tags": [], "learning_queue": []})

    def _read(self):
        return json.loads(self.record_file.read_text(encoding="utf-8"))

    def _save(self, payload):
        self.record_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    def list_records(self):
        return self._read()["records"]

    def create_upload(self, filename, content, content_type, source=""):
        if content_type not in IMAGE_TYPES:
            raise ValueError("仅支持 JPG、PNG 或 WebP 图片")
        if not content or len(content) > MAX_UPLOAD_BYTES:
            raise ValueError("图片为空或超过 12MB")
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name) or "upload.jpg"
        stored = f"{uuid.uuid4().hex}_{safe}"
        (self.uploads / stored).write_bytes(content)
        record = {
            "id": "IN-" + uuid.uuid4().hex[:10].upper(),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "source_name": filename,
            "stored_name": stored,
            "source": source or "新上传资料",
            "ai_status": "待 AI 处理",
            "ai_note": "V1 尚未接入 OCR/自动判错；请在确认区填写题目与学习状态。",
            "confirmation_status": "待孩子/家长确认",
            "subject": "", "location": "", "summary": "", "student_answer": "",
            "judgement": "", "student_state": "", "understanding": "", "cause": "",
            "module": "", "point": "", "learning_candidate": False,
        }
        payload = self._read(); payload["records"].insert(0, record); self._save(payload)
        return record

    def confirm(self, record_id, form):
        payload = self._read()
        record = next((x for x in payload["records"] if x["id"] == record_id), None)
        if not record:
            raise ValueError("未找到该上传记录")
        add = bool(form.get("add_to_learning"))
        if add and (not str(form.get("point", "")).strip() or not str(form.get("student_state", "")).strip()):
            raise ValueError("进入学习档案需要填写学习状态和知识点")
        allowed = ["subject", "location", "summary", "student_answer", "judgement", "student_state", "understanding", "cause", "module", "point"]
        for key in allowed:
            if key in form:
                record[key] = str(form[key]).strip()
        record["learning_candidate"] = add
        record["confirmation_status"] = "已确认"
        record["confirmed_at"] = datetime.now().isoformat(timespec="seconds")
        point = record["point"]
        if point.startswith("新知识点："):
            name = point.removeprefix("新知识点：").strip()
            if name and not any(x["name"] == name for x in payload["pending_tags"]):
                payload["pending_tags"].append({"name": name, "module": record["module"], "record_id": record_id, "status": "待家长确认"})
        if add and not any(x["record_id"] == record_id for x in payload["learning_queue"]):
            payload["learning_queue"].append({"record_id": record_id, "status": "待安排", "plan": "原题订正 → 次日变式 → 第7天复测"})
        self._save(payload)
        return record

    def payload(self):
        return self._read()


STORE = IntakeStore()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def _json(self, code, body):
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw))); self.end_headers(); self.wfile.write(raw)

    def do_GET(self):
        if urlparse(self.path).path == "/api/intake/records":
            return self._json(200, STORE.payload())
        return super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            if path == "/api/intake/upload":
                content_type = self.headers.get("Content-Type", "")
                match = re.search(r"boundary=([^;]+)", content_type)
                if not match:
                    raise ValueError("上传格式无效")
                boundary = match.group(1).strip('"').encode()
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                fields = self._multipart(raw, boundary)
                image = fields.get("image")
                if not image:
                    raise ValueError("请选择图片")
                record = STORE.create_upload(image["filename"], image["body"], image["content_type"], fields.get("source", {}).get("body", b"").decode("utf-8", "replace"))
                return self._json(201, {"record": record})
            if path == "/api/intake/confirm":
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                form = json.loads(raw.decode("utf-8"))
                record = STORE.confirm(form.pop("id"), form)
                return self._json(200, {"record": record})
            return self._json(404, {"error": "not found"})
        except (ValueError, json.JSONDecodeError) as exc:
            return self._json(400, {"error": str(exc)})

    @staticmethod
    def _multipart(raw, boundary):
        fields = {}
        for part in raw.split(b"--" + boundary):
            if b"Content-Disposition" not in part:
                continue
            header, _, body = part.partition(b"\r\n\r\n")
            body = body.rstrip(b"\r\n-")
            name = re.search(br'name="([^"]+)"', header)
            if not name:
                continue
            key = name.group(1).decode()
            filename = re.search(br'filename="([^"]*)"', header)
            mime = re.search(br"Content-Type:\s*([^\r\n]+)", header)
            fields[key] = {"filename": filename.group(1).decode("utf-8", "replace") if filename else "", "content_type": mime.group(1).decode() if mime else "text/plain", "body": body}
        return fields


if __name__ == "__main__":
    print("小步学伴 V1 服务：http://127.0.0.1:8765/化学学习小助手.html")
    ThreadingHTTPServer(("0.0.0.0", 8765), Handler).serve_forever()
