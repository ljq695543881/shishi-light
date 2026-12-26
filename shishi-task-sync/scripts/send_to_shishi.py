import argparse
import re
import time
import uuid

import bridge
from work_items import (choose, context, digest, metadata, normalize, revision_id, save_index, snapshot,
                        title_parts, writer)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('title')
    p.add_argument('--quad', default='q4', choices=['q1','q2','q3','q4'])
    status = p.add_mutually_exclusive_group()
    status.add_argument('--done', action='store_true')
    status.add_argument('--reopen', action='store_true', help='明确恢复已完成的待办，须提供原 ID')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--id')
    mode.add_argument('--new', action='store_true', help='明确创建独立的同名事项')
    p.add_argument('--work-key', help='跨版本复用的交付物标识，包含项目和周期')
    p.add_argument('--conversation', help='可选的稳定对话标识')
    p.add_argument('--revision', help='本次交付版本，同一版本重试时保持不变')
    p.add_argument('--binding-code')
    p.add_argument('--client')
    args = p.parse_args()
    title = args.title.strip() if args.id else ' '.join(args.title.split())
    if not 1 <= len(title) <= 80 or (args.id is not None and not re.fullmatch('[a-zA-Z0-9_-]{1,128}', args.id)):
        p.error('标题或 ID 不合法')
    if args.reopen and not args.id:
        p.error('--reopen 需要 --id')
    folder, state = bridge.resolve(args)
    client, chat = context(args)
    key = digest(normalize(args.work_key)) if args.work_key and args.work_key.strip() else None
    clean, match = title_parts(title)
    version = revision_id(args.revision, title, clean)

    with writer(folder) as path:
        state, live, pending, cache = snapshot(folder, state['code'])
        now = time.time_ns() // 1000000
        task = choose({**live, **pending}, args, match, key, chat, now)
        uid = task['id'] if task else 'ai_' + uuid.uuid4().hex
        done = args.done or bool(task and task.get('done') and not args.reopen)
        meta = metadata(task, key, chat, client, version, now)
        # Explicit IDs retain the original-title guard in the mini program.
        label = task['title'] if task else clean
        if args.id and title_parts(label)[1] != match:
            label = title
        payload = dict(type='task', title=label, quad=args.quad, id=uid,
                       update=bool(task), done=done, workMeta=meta)
        result = bridge.post(state['code'], payload, root=folder.parent)
        if result['ok']:
            cache[uid] = dict(receipt=result['receipt'], meta=meta)
            try:
                save_index(path, cache)
            except OSError:
                result['warning'] = '投递已发出，辅助索引未保存，请勿重发'
        result.update(reused=bool(task), title=label, iterationCount=meta['iterationCount'])
        return result


if __name__ == '__main__':
    bridge.run(main)
