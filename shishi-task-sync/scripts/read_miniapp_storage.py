#!/usr/bin/env python3
"""只读查看已绑定的事事轻记本地任务。"""

import argparse
import json
from pathlib import Path

from storage_bridge import default_roots, read_tasks


def main():
    parser = argparse.ArgumentParser(description="只读查看已绑定的事事轻记本地任务")
    parser.add_argument("--root", action="append", help="本机应用数据目录，可重复传入")
    parser.add_argument("--binding-code", help="多个绑定账号时指定绑定码")
    args = parser.parse_args()
    roots = [Path(value).expanduser() for value in args.root] if args.root else default_roots()
    try:
        found = read_tasks(roots, args.binding_code or "")
    except Exception as error:
        print(json.dumps({"available": False, "tasks": [], "error": str(error)},
                         ensure_ascii=False))
        return
    if not found:
        print(json.dumps({
            "available": False,
            "tasks": [],
            "note": "未找到已绑定的本地任务数据；请先在小程序中打开‘连接 AI’"
        }, ensure_ascii=False))
        return
    mtime, path, tasks, code = found
    print(json.dumps({
        "available": True,
        "source": path,
        "bindingCode": code,
        "mtime": mtime,
        "activeCount": sum(1 for task in tasks if not task.get("done")),
        "doneCount": sum(1 for task in tasks if task.get("done")),
        "tasks": tasks
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
