import argparse
import re
import uuid
from bridge import post, resolve, run


def main():
    p = argparse.ArgumentParser()
    p.add_argument('title')
    p.add_argument('--quad', default='q4', choices=['q1','q2','q3','q4'])
    p.add_argument('--done', action='store_true')
    p.add_argument('--id')
    p.add_argument('--binding-code')
    p.add_argument('--client')
    args = p.parse_args()
    title = args.title.strip() if args.id else ' '.join(args.title.split())
    if not 1 <= len(title) <= 80 or (args.id is not None and not re.fullmatch('[a-zA-Z0-9_-]{1,128}', args.id)):
        p.error('标题或 ID 不合法')
    folder, state = resolve(args)
    return post(state['code'], dict(type='task', title=title, quad=args.quad,
                id=args.id or 'ai_' + uuid.uuid4().hex, update=bool(args.id), done=args.done), root=folder.parent)


if __name__ == '__main__':
    run(main)
