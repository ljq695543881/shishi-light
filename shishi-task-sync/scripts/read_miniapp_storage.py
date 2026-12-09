#!/usr/bin/env python3
"""只读：查看微信开发者工具中「事事轻记」的当前任务列表。

用于在写入前判断有没有重复、某件事是否已经完成、当前待办量如何。
不修改任何文件；开发者工具未打开或从未运行时返回 available=false。
"""

import argparse
import json
import os
import sys
from pathlib import Path

STORAGE_KEY = "wb_workbench_v1"


def default_roots():
    roots = []
    explicit = os.environ.get("SHISHI_WECHAT_DEVTOOLS_DATA")
    if explicit:
        roots.append(Path(explicit).expanduser())
    if sys.platform == "darwin":
        roots.append(Path.home() / "Library" / "Application Support" / "微信开发者工具")
    elif os.name == "nt":
        for name in ("APPDATA", "LOCALAPPDATA"):
            value = os.environ.get(name)
            if value:
                roots.extend((Path(value) / "微信开发者工具",
                              Path(value) / "Tencent" / "微信开发者工具"))
    return roots


def storage_files(root):
    patterns = (
        "*/WeappSimulator/WeappStorage/storage_*.json",
        "WeappSimulator/WeappStorage/storage_*.json"
    )
    for pattern in patterns:
        yield from root.glob(pattern)


def read_tasks(roots, storage_key=STORAGE_KEY):
    candidates = []
    seen = set()
    for root in roots:
        for path in storage_files(root):
            resolved = str(path.resolve())
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                with path.open("r", encoding="utf-8") as fh:
                    data = json.load(fh)
                entry = data.get("0", {}).get(storage_key)
                if not entry:
                    continue
                raw = entry.get("data", "[]")
                tasks = json.loads(raw) if isinstance(raw, str) else raw
                if not isinstance(tasks, list):
                    continue
                candidates.append((path.stat().st_mtime, resolved, tasks))
            except (OSError, ValueError, TypeError):
                continue
    if not candidates:
        return None
    candidates.sort(key=lambda x: x[0], reverse=True)
    return candidates[0]


def main():
    parser = argparse.ArgumentParser(description="只读查看事事轻记的开发者工具本地任务")
    parser.add_argument("--root", action="append", help="微信开发者工具数据目录，可重复传入")
    parser.add_argument("--storage-key", default=STORAGE_KEY, help=argparse.SUPPRESS)
    args = parser.parse_args()
    roots = [Path(value).expanduser() for value in args.root] if args.root else default_roots()
    found = read_tasks(roots, args.storage_key)
    if not found:
        print(json.dumps({"available": False, "tasks": [],
                          "note": "未找到开发者工具任务数据；可用 --root 指定数据目录"},
                         ensure_ascii=False))
        return
    mtime, path, tasks = found
    print(json.dumps({
        "available": True,
        "source": path,
        "mtime": mtime,
        "activeCount": sum(1 for t in tasks if not t.get("done")),
        "doneCount": sum(1 for t in tasks if t.get("done")),
        "tasks": tasks
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
