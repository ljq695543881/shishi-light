"""查询最近一次小程序确认的完成记录。"""
import argparse
from datetime import date, datetime, timedelta
from bridge import resolve, run
from work_items import snapshot


def normalize_title(value):
    return ' '.join(value.lower().split())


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
    parser.add_argument('--binding-code')
    parser.add_argument('--client')
    args = parser.parse_args()

    today = date.today()
    start, end = period_range(args.period, today)
    folder, state = resolve(args)
    state, live, _, _ = snapshot(folder, state['code'])
    tasks, available = live.values(), state['paired']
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
        meta = task.get('workMeta', {})
        result.append({
            'iterationCount': meta.get('iterationCount', 0),
            'updatedAt': meta.get('updatedAt', task.get('doneAt')),
            'lastClient': meta.get('lastClient'),
            "id": str(task.get("id") or ""),
            "title": str(task.get("title") or "").strip(),
            "quad": str(task.get("quad") or "q4"),
            "doneAt": int(task.get("doneAt") or 0),
            "doneAtText": format_time(task.get("doneAt"))
        })

    result.sort(key=lambda item: item["doneAt"], reverse=True)
    return {
        "ok": True,
        "available": available,
        "period": args.period,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "count": len(result),
        "tasks": result,
        "updatedAt": state['updatedAt'],
        "pending": len(list(folder.glob('msg-*.json')))
    }



if __name__ == "__main__":
    run(main)
