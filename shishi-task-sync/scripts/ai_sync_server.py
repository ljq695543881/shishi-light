#!/usr/bin/env python3
"""事事轻记本机 AI 收件箱服务。

只监听 127.0.0.1，供同一台电脑上的 AI 工具投递、事事轻记小程序拉取。
仅依赖 Python 3 标准库，可被任意支持命令行的 AI 工具调用。
"""

import json
import os
import re
import secrets
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PORT = 17890
STATE_DIR = Path.home() / ".shishi-light"
CONFIG_FILE = STATE_DIR / "ai-sync.json"
DATA_FILE = STATE_DIR / "ai-inbox.json"
LEGACY_DATA_FILE = Path.home() / ".workbuddy" / "shishi-inbox.json"
MAX_BODY = 64 * 1024
QUADS = ("q1", "q2", "q3", "q4")
BINDING_PATTERN = re.compile(r"^SHI-[A-Z2-9]{4}(?:-[A-Z2-9]{4}){2}$")
DATA_LOCK = threading.Lock()


def _atomic_json_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=2)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)


def load_or_create_token():
    try:
        with CONFIG_FILE.open("r", encoding="utf-8") as fh:
            config = json.load(fh)
        token = str(config.get("token") or "")
        if re.fullmatch(r"[a-f0-9]{64}", token):
            return token
    except (OSError, ValueError, TypeError):
        pass
    token = secrets.token_hex(32)
    _atomic_json_write(CONFIG_FILE, {"version": 1, "port": PORT, "token": token})
    return token


TOKEN = load_or_create_token()


def load_data():
    source = DATA_FILE if DATA_FILE.exists() else LEGACY_DATA_FILE
    try:
        with source.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict) and isinstance(data.get("tasks"), list):
            return data
    except (OSError, ValueError, TypeError):
        pass
    return {"version": 2, "tasks": []}


def ensure_revisions(data):
    changed = False
    for task in data.get("tasks", []):
        if not task.get("revision"):
            task["revision"] = secrets.token_hex(8)
            changed = True
    if data.get("version") != 2:
        data["version"] = 2
        changed = True
    return changed


def save_data(data):
    data["version"] = 2
    _atomic_json_write(DATA_FILE, data)


def title_key(title):
    return re.sub(r"\s+", " ", str(title or "")).strip().lower()


def make_id():
    return "ai_" + format(int(time.time() * 1000), "x") + "_" + secrets.token_hex(2)


def normalize_binding_code(value):
    code = str(value or "").strip().upper()
    return code if BINDING_PATTERN.fullmatch(code) else ""


def same_scope(task, binding_code):
    return normalize_binding_code(task.get("bindingCode")) == binding_code


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self):
        supplied = self.headers.get("X-Shishi-Token") or ""
        return secrets.compare_digest(supplied, TOKEN)

    def _require_auth(self):
        if self._authorized():
            return True
        self._send(401, {"ok": False, "error": "unauthorized"})
        return False

    def _read_json(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY:
            self._send(400, {"ok": False, "error": "invalid body size"})
            return None
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._send(400, {"ok": False, "error": "invalid json"})
            return None

    def do_OPTIONS(self):
        self._send(403, {"ok": False, "error": "browser access disabled"})

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/pair":
            # 小程序会把本机 wx.request 标记为 cross-site，不能据此拒绝。
            # 响应不包含 CORS 许可头，普通网页脚本仍无法读取配对令牌。
            self._send(200, {"ok": True, "version": 3, "token": TOKEN})
            return
        if not self._require_auth():
            return
        if path == "/health":
            with DATA_LOCK:
                data = load_data()
                if ensure_revisions(data):
                    save_data(data)
                count = len(data["tasks"])
            self._send(200, {"ok": True, "version": 3, "count": count})
            return
        if path == "/tasks":
            with DATA_LOCK:
                data = load_data()
                if ensure_revisions(data):
                    save_data(data)
            self._send(200, {"ok": True, "version": 3, "tasks": data["tasks"]})
            return
        self._send(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if not self._require_auth():
            return
        path = self.path.split("?")[0]
        if path == "/ack":
            self._ack_tasks()
            return
        if path != "/tasks":
            self._send(404, {"ok": False, "error": "not found"})
            return
        item = self._read_json()
        if item is None:
            return
        if not isinstance(item, dict):
            self._send(400, {"ok": False, "error": "expected object"})
            return

        raw_title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()[:80]
        if not raw_title:
            self._send(400, {"ok": False, "error": "title required"})
            return
        quad = item.get("quad") if item.get("quad") in QUADS else "q4"

        raw_binding_code = str(item.get("bindingCode") or "").strip()
        binding_code = normalize_binding_code(raw_binding_code)
        if raw_binding_code and not binding_code:
            self._send(400, {"ok": False, "error": "invalid bindingCode"})
            return

        raw_done = item.get("done", False)
        if type(raw_done) not in (bool, int) or raw_done not in (False, True, 0, 1):
            self._send(400, {"ok": False, "error": "done must be boolean"})
            return
        done = bool(raw_done)
        now = int(time.time() * 1000)
        try:
            done_at = int(item.get("doneAt") or now) if done else 0
        except (TypeError, ValueError):
            self._send(400, {"ok": False, "error": "doneAt must be a timestamp"})
            return
        if done_at < 0:
            self._send(400, {"ok": False, "error": "doneAt must be a timestamp"})
            return

        incoming_id = str(item.get("sourceId") or item.get("id") or "").strip()
        if incoming_id and not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", incoming_id):
            self._send(400, {"ok": False, "error": "invalid id"})
            return

        with DATA_LOCK:
            data = load_data()
            ensure_revisions(data)
            if incoming_id:
                existing = next((task for task in data["tasks"]
                                 if (str(task.get("id") or "") == incoming_id and
                                     same_scope(task, binding_code))), None)
                if existing:
                    existing.update({
                        "title": raw_title,
                        "quad": quad,
                        "done": done,
                        "doneAt": done_at,
                        "topDate": "" if done else existing.get("topDate", ""),
                        "source": "ai",
                        "revision": secrets.token_hex(8)
                    })
                    if binding_code:
                        existing["bindingCode"] = binding_code
                    save_data(data)
                    self._send(200, {"ok": True, "queued": True, "id": incoming_id,
                                     "created": False, "updated": True,
                                     "count": len(data["tasks"])})
                    return

            key = title_key(raw_title)
            for task in data["tasks"]:
                if (same_scope(task, binding_code) and
                        title_key(task.get("title")) == key and
                        bool(task.get("done")) == done):
                    self._send(200, {"ok": True, "queued": True,
                                     "id": task.get("id", ""), "created": False,
                                     "updated": False, "count": len(data["tasks"])})
                    return

            task = {
                "id": incoming_id or make_id(),
                "title": raw_title,
                "quad": quad,
                "done": done,
                "doneAt": done_at,
                "createdAt": now,
                "topDate": "",
                "isExample": False,
                "source": "ai",
                "revision": secrets.token_hex(8)
            }
            if binding_code:
                task["bindingCode"] = binding_code
            data["tasks"].append(task)
            save_data(data)
        mark = "✓" if done else "+"
        print("[" + time.strftime("%H:%M:%S") + "] " + mark + " " + quad + " " + raw_title,
              flush=True)
        self._send(200, {"ok": True, "queued": True, "id": task["id"],
                         "created": True, "count": len(data["tasks"])})

    def _ack_tasks(self):
        payload = self._read_json()
        if payload is None:
            return
        receipts = payload.get("receipts") if isinstance(payload, dict) else None
        if not isinstance(receipts, list) or len(receipts) > 1000:
            self._send(400, {"ok": False, "error": "receipts must be an array"})
            return
        wanted = {}
        for receipt in receipts:
            if not isinstance(receipt, dict):
                continue
            task_id = str(receipt.get("id") or "")
            revision = str(receipt.get("revision") or "")
            if task_id and revision:
                wanted[task_id] = revision
        with DATA_LOCK:
            data = load_data()
            ensure_revisions(data)
            before = len(data["tasks"])
            data["tasks"] = [
                task for task in data["tasks"]
                if wanted.get(str(task.get("id") or "")) != str(task.get("revision") or "")
            ]
            removed = before - len(data["tasks"])
            if removed:
                save_data(data)
            remaining = len(data["tasks"])
        self._send(200, {"ok": True, "removed": removed, "remaining": remaining})

    def log_message(self, fmt, *args):
        pass


def main():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as error:
        print("事事轻记同步服务启动失败: " + str(error), file=sys.stderr, flush=True)
        return 2
    print("事事轻记 AI 同步服务已启动: http://127.0.0.1:" + str(PORT), flush=True)
    print("数据文件: " + str(DATA_FILE), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
