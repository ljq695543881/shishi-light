"""Index live and queued work by binding. Never merge by conversation alone."""
from contextlib import contextmanager
from datetime import datetime, timedelta
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata

import bridge
import preferences

FILE = re.compile(r'msg-\d{19}-[a-f0-9]{32}\.json')
# Strip only trailing draft markers. Keep project names, episode numbers and dates.
DRAFT = re.compile(
    r'[\s_·—-]*[（(【\[]?\s*(?:(?<![a-zA-Z])[vV]\s*\d+(?:\.\d+)*(?:\s*版本?)?|'
    r'第[一二三四五六七八九十\d]+版|初稿|修订稿|修改稿|修改版|修订版|优化版|定稿|最终稿|最终版|终稿)'
    r'\s*[）)】\]]?$')
NUMERIC = re.compile(r'[\s_·—-]*[（(【\[]?\s*(?<![\d.])\d{1,2}\.\d+(?:\.\d+)*(?:\s*版本?)?\s*[）)】\]]?$')
EXT = re.compile(r'\.(?:mp4|mov|pptx?|docx?|xlsx?|pdf|md|png|jpg)$', re.I)
VERB = re.compile(r'^(?:重新生成|继续优化|制作|生成|修改|优化|修订|导出|完成|更新)\s*')
MEDIA = re.compile(r'视频|短片|宣传片|动画|海报|报告|方案|演示文稿|PPT|文档|周报|月报|清单', re.I)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def title_parts(text):
    title = EXT.sub('', text).strip()
    if MEDIA.search(title) or not re.search(r'发布|上线|升级|版本号|适配|型号|机型|设备', title):
        while True:
            short = DRAFT.sub('', title).strip()
            if short == title and re.search(r'视频|宣传片|短片|动画|文稿|海报|PPT', title, re.I):
                short = NUMERIC.sub('', title).strip()
            if len(short) < 2 or short == title:
                break
            title = short
    key = normalize(title)
    if MEDIA.search(key):
        key = VERB.sub('', key)
    return title or text, key


def revision_id(explicit, title, clean):
    # “视频 2.0”, “修改视频 V2.0.mp4” and --revision v2.0 are one revision.
    marker = explicit or EXT.sub('', title)[len(clean):]
    marker = normalize(marker).strip(' _·—-()【】[]')
    if not marker:
        return None
    number = re.fullmatch(r'v?\s*(\d+(?:\.\d+)*)(?:\s*版本?)?', marker)
    return digest(number.group(1) if number else marker)


def recent(task, now):
    stamp = (task.get('workMeta') or {}).get('updatedAt') or task.get('doneAt') or task.get('createdAt')
    if not stamp:
        return False
    try:
        day = datetime.fromtimestamp(stamp / 1000).date()
    except (TypeError, ValueError, OSError, OverflowError):
        return False
    today = datetime.fromtimestamp(now / 1000).date()
    title = task['title']
    if re.search('日报|每日|每天|打卡|晨会|例会|开会|今天|明天|后天', title):
        return day == today
    if '周报' in title or '每周' in title:
        return day.isocalendar()[:2] == today.isocalendar()[:2]
    if '月报' in title or '每月' in title:
        return (day.year, day.month) == (today.year, today.month)
    return not task.get('done') or today - timedelta(days=6) <= day <= today


def context(args):
    client = preferences.host(args.client) if args.client or not args.binding_code else 'AI'
    thread = args.conversation or (os.getenv('CODEX_THREAD_ID') if client == 'Codex' else None)
    return client, digest(client + ':' + thread) if thread else None


def index_path(folder):
    return Path.home() / '.shishi-light' / 'work-index' / (digest(str(folder.resolve())) + '.json')


@contextmanager
def writer(folder):
    # Serialize the lookup and enqueue across processes, including different AI tools.
    path = index_path(folder)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield path


def save_index(path, items):
    with tempfile.NamedTemporaryFile('w', dir=path.parent, delete=False) as tmp:
        json.dump(items, tmp)
    os.replace(tmp.name, path)


def snapshot(folder, code):
    # List messages first, then re-read state so a just-consumed item cannot disappear.
    messages = []
    for file in sorted(folder.glob('msg-*.json')):
        if not FILE.fullmatch(file.name) or file.is_symlink():
            continue
        try:
            data = json.loads(file.read_text(encoding='utf-8'))
        except (FileNotFoundError, ValueError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get('id'), str):
            continue
        if not isinstance(data.get('title'), str) or not isinstance(data.get('done'), bool):
            continue
        if not isinstance(data.get('time'), int) or data.get('quad') not in ('q1', 'q2', 'q3', 'q4'):
            continue
        if not isinstance(data.get('workMeta', {}), dict):
            continue
        if data.get('code') == code and data.get('version') == 2 and data.get('type') == 'task':
            messages.append((file.name, data))
    _, state = bridge.locate(code, folder.parent)
    handled = set(state['receipts'] + state.get('rejected', []))
    path = index_path(folder)
    cache = json.loads(path.read_text()) if path.exists() else {}
    live = {}
    for t in state['tasks']:
        if not t.get('id') or t.get('isExample'):
            continue
        t = dict(t)
        live[t['id']] = t
        # Older v2 clients retain ID and title but omit workMeta.
        item = cache.get(t['id'])
        if item and not t.get('workMeta') and item['receipt'] in state['receipts']:
            t['workMeta'] = item['meta']
    queued = {}
    for name, msg in messages:
        if name in handled:
            continue
        uid = msg['id']
        prev = queued.get(uid, live.get(uid))
        if (not prev and msg.get('update')) or (prev and prev['title'] != msg['title']):
            continue
        task = dict(prev or dict(id=uid, source='ai', title=msg['title'],
                                 quad=msg['quad'], createdAt=msg['time']))
        task.update(done=msg['done'], pendingReceipt=name)
        if msg.get('workMeta'):
            task['workMeta'] = msg['workMeta']
        queued[uid] = task
    current = {**live, **queued}
    return state, live, queued, {k: v for k, v in cache.items() if k in current}


def choose(items, args, key, work_key, conversation, now):
    if args.id:
        if args.id not in items:
            raise ValueError('没有找到这个 ID，请重新读取任务')
        return items[args.id]
    if args.new:
        return None
    ranked = []
    for t in items.values():
        if t.get('source') != 'ai':
            continue
        meta = t.get('workMeta', {})
        saved = meta.get('key')
        if work_key and saved and saved != work_key:
            continue
        exact = work_key and work_key == saved
        if not exact and (key != title_parts(t['title'])[1] or not recent(t, now)):
            continue
        same_chat = bool(conversation and conversation in meta.get('conversations', []))
        ranked.append(((bool(exact), same_chat), t))
    if not ranked:
        return None
    best = max(rank for rank, _ in ranked)
    matches = [t for rank, t in ranked if rank == best]
    if len(matches) != 1:
        raise ValueError('有多个同名事项，请对照任务列表用 --id 指定，独立成果用 --new')
    return matches[0]


def metadata(task, work_key, conversation, client, revision, now):
    meta = dict((task or {}).get('workMeta', {}))
    if work_key:
        if meta.get('key') and meta['key'] != work_key:
            raise ValueError('工作标识与原任务不符，请检查 --id 和 --work-key')
        meta['key'] = work_key
    if conversation:
        history = meta.get('conversations', [])
        meta['conversations'] = ([c for c in history if c != conversation] + [conversation])[-8:]
    versions = meta.get('revisions', [])
    count = meta.get('iterationCount', 0)
    if revision and revision not in versions:
        if task and (task.get('done') or versions):
            count += 1
        meta['revisions'] = (versions + [revision])[-64:]
    meta.update(iterationCount=count, updatedAt=now, lastClient=client)
    return meta
