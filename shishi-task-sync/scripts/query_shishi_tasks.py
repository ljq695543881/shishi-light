#!/usr/bin/env python3
"""只读查询本机「事事轻记」任务，供 AI 总结使用。

同时读取已经保存到小程序的数据和仍在本机收件箱中的数据，避免小程序
尚未打开接收时遗漏任务。默认查询本周已完成的事项。
"""

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

try:
    from storage_bridge import default_roots, read_tasks
except ImportError:
    default_roots = None
    read_tasks = None


INBOX_FILE = Path.home() / ".shishi-light" / "ai-inbox.json"
LEGACY_INBOX_FILE = Path.home() / ".workbuddy" / "shishi-inbox.json"


def read_json_file(path):
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError, TypeError):
        return None


def read_inbox(binding_code=""):
    source = INBOX_FILE if INBOX_FILE.exists() else LEGACY_INBOX_FILE
    data = read_json_file(source)
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list):
        return [], False
    wanted = str(binding_code or "").strip().upper()
    if wanted:
        return [task for task in data["tasks"]
                if isinstance(task, dict) and
                str(task.get("bindingCode") or "").strip().upper() == wanted], True
    return data["tasks"], True


def normalize_title(value):
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def collect_tasks(binding_code=""):
    """合并小程序数据和未接收收件箱数据，收件箱版本优先。"""
    merged = {}
    available = False
    selected_code = str(binding_code or "").strip().upper()

    if default_roots is not None and read_tasks is not None:
        try:
            found = read_tasks(default_roots(), binding_code)
        except Exception:
            found = None
        if found:
            available = True
            selected_code = str(found[3] or selected_code).strip().upper()
            for task in found[2]:
                if isinstance(task, dict):
                    key = str(task.get("id") or "") or normalize_title(task.get("title"))
                    if key:
                        merged[key] = dict(task)

    inbox_tasks, inbox_available = read_inbox(selected_code)
    available = available or inbox_available
    for task in inbox_tasks:
        if not isinstance(task, dict):
            continue
        key = str(task.get("id") or "") or normalize_title(task.get("title"))
        if key:
            # 收件箱里的任务还没有被小程序确认，通常代表更新版本。
            merged[key] = dict(task)

    return list(merged.values()), available


def period_range(period, today):
    if period == "today":
        return today, today
    if period == "yesterday":
        yesterday = today - timedelta(days=1)
        return yesterday, yesterday
    if period == "recent7":
        return today - timedelta(days=6), today
    monday = today - timedelta(days=today.weekday())
    return monday, today


def local_date(timestamp):
    try:
        value = float(timestamp)
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return None
    try:
        return datetime.fromtimestamp(value / 1000).date()
    except (OverflowError, OSError, ValueError):
        return None


def format_time(timestamp):
    try:
        value = float(timestamp)
        return datetime.fromtimestamp(value / 1000).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return ""


def main():
    parser = argparse.ArgumentParser(description="只读查询本机事事轻记完成记录")
    parser.add_argument(
        "--period",
        choices=("today", "yesterday", "week", "recent7"),
        default="week",
        help="查询范围：today、yesterday、week（默认）或 recent7"
    )
    parser.add_argument("--binding-code", help="多个绑定账号时指定小程序显示的绑定码")
    args = parser.parse_args()

    today = date.today()
    start, end = period_range(args.period, today)
    tasks, available = collect_tasks(args.binding_code or "")
    result = []
    seen = set()
    for task in tasks:
        if task.get("isExample") or not task.get("done"):
            continue
        done_at = local_date(task.get("doneAt"))
        if not done_at or done_at < start or done_at > end:
            continue
        key = str(task.get("id") or "") or (normalize_title(task.get("title")) + "|" + str(task.get("doneAt")))
        if key in seen:
            continue
        seen.add(key)
        result.append({
            "id": str(task.get("id") or ""),
            "title": str(task.get("title") or "").strip(),
            "quad": str(task.get("quad") or "q4"),
            "doneAt": int(task.get("doneAt") or 0),
            "doneAtText": format_time(task.get("doneAt"))
        })

    result.sort(key=lambda item: item["doneAt"], reverse=True)
    print(json.dumps({
        "ok": True,
        "available": available,
        "period": args.period,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "count": len(result),
        "tasks": result
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
