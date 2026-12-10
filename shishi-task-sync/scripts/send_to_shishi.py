#!/usr/bin/env python3
"""把一条任务投递到本机「事事轻记」AI 收件箱。"""

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

try:
    from storage_bridge import write_task
except ImportError:
    write_task = None

PORT = 17890
QUADS = ("q1", "q2", "q3", "q4")
BINDING_PATTERN = re.compile(r"^SHI-[A-Z2-9]{4}(?:-[A-Z2-9]{4}){2}$")
HERE = Path(__file__).resolve().parent
SERVER_SCRIPT = HERE / "ai_sync_server.py"
LOG_FILE = Path.home() / ".shishi-light" / "ai-sync.log"
LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def json_request(path, token="", payload=None, timeout=2):
    headers = {}
    data = None
    method = "GET"
    if token:
        headers["X-Shishi-Token"] = token
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        method = "POST"
    request = urllib.request.Request(
        "http://127.0.0.1:" + str(PORT) + path,
        data=data,
        headers=headers,
        method=method
    )
    # 明确绕过系统代理；127.0.0.1 不应被企业代理或 AI 工具代理接管。
    with LOCAL_OPENER.open(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def pair():
    result = json_request("/pair", timeout=1)
    token = str(result.get("token") or "")
    if not result.get("ok") or not token:
        raise RuntimeError("pairing failed")
    return token


def start_service():
    if not SERVER_SCRIPT.is_file():
        raise RuntimeError("同步服务脚本不存在: " + str(SERVER_SCRIPT))
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    log = LOG_FILE.open("ab")
    kwargs = {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": log, "close_fds": True}
    if os.name == "nt":
        kwargs["creationflags"] = (getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) |
                                     getattr(subprocess, "DETACHED_PROCESS", 0))
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen([sys.executable, str(SERVER_SCRIPT)], **kwargs)
    finally:
        log.close()


def ensure_token():
    try:
        return pair()
    except (OSError, ValueError, RuntimeError, urllib.error.URLError):
        start_service()
    last_error = None
    for _ in range(20):
        time.sleep(0.1)
        try:
            return pair()
        except (OSError, ValueError, RuntimeError, urllib.error.URLError) as error:
            last_error = error
    raise RuntimeError("本机同步服务未就绪: " + str(last_error))


def main():
    parser = argparse.ArgumentParser(description="投递任务到事事轻记本机 AI 收件箱")
    parser.add_argument("title", help="任务名称，不超过 80 字")
    parser.add_argument("--quad", choices=QUADS, default="q4", help="四象限，默认 q4")
    parser.add_argument("--done", action="store_true", help="作为已完成事项投递")
    parser.add_argument("--id", dest="source_id", help="已有任务 ID；再次使用可更新同一事项状态")
    parser.add_argument("--binding-code", help="多个本地账号已绑定时，用绑定码指定目标账号")
    args = parser.parse_args()

    binding_code = str(args.binding_code or "").strip().upper()
    if binding_code and not BINDING_PATTERN.fullmatch(binding_code):
        parser.error("绑定码格式不正确，应为 SHI-XXXX-XXXX-XXXX")

    title = " ".join(str(args.title).split())
    if not title:
        parser.error("任务名称不能为空")
    if len(title) > 80:
        parser.error("任务名称不能超过 80 字")
    payload = {"title": title, "quad": args.quad, "done": args.done}
    if args.source_id:
        payload["sourceId"] = args.source_id
    if binding_code:
        payload["bindingCode"] = binding_code

    # 优先写入已经绑定的小程序本地存储。绑定不存在或数据暂时不可读时，
    # 自动退回本机收件箱，避免一次定位失败丢失任务。
    if write_task is not None:
        direct = write_task(payload, binding_code=binding_code)
        if direct.get("ok"):
            direct.pop("backup", None)
            direct.update({"queued": True, "delivery": "local-storage"})
            print(json.dumps(direct, ensure_ascii=False))
            return 0

    try:
        token = ensure_token()
        result = json_request("/tasks", token=token, payload=payload, timeout=3)
    except (OSError, ValueError, RuntimeError, urllib.error.URLError) as error:
        reason = getattr(error, "reason", error)
        print(json.dumps({"ok": False, "error": str(reason)}, ensure_ascii=False))
        return 1
    if isinstance(result, dict):
        result.setdefault("delivery", "local-inbox")
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
