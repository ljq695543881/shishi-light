"""Desktop file transport. Never edit WeChat's storage database."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid

APP = 'wxe48972b0741a3e64'
PREFIX = 'shishi-v2-'
CODE = re.compile(r'SHI-[A-Z2-9]{4}(?:-[A-Z2-9]{4}){2}')
BASE = Path.home() / 'Library/Containers/com.tencent.xinWeChat/Data/Documents/app_data/radium/users'


def locate(code):
    code = (code or '').strip().upper()
    if not CODE.fullmatch(code):
        raise ValueError('请明确指定正确的 --binding-code')
    root = os.getenv('SHISHI_MINIPROGRAM_DATA')
    roots = [Path(root).expanduser()] if root else [
        parent / suffix for parent in BASE.glob('*/applet/local/' + APP)
        for suffix in ('usr', '1/usr', '2/usr')
    ]
    found = []
    for parent in roots:
        folder = parent / (PREFIX + code)
        path = folder / 'state.json'
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            continue
        if not root and BASE.resolve() not in folder.resolve().parents:
            continue
        state = json.loads(path.read_text(encoding='utf-8'))
        if state.get('version') == 2 and state.get('code') == code:
            found.append((folder, state))
    if len(found) != 1:
        raise ValueError('未找到唯一绑定目录。请在同一台 Mac 的新版小程序开启文件同步，检查绑定码和文件权限')
    return found[0]


def post(code, payload, wait=5):
    folder, state = locate(code)
    if payload['type'] != 'pair' and not state.get('paired'):
        raise ValueError('请先完成 pair 握手')
    stamp = time.time_ns()
    name = 'msg-%019d-%s.json' % (stamp, uuid.uuid4().hex)
    tmp = folder / (name + '.tmp')
    payload.update(version=2, code=state['code'], time=stamp // 1000000)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as f:
        json.dump(payload, f, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, folder / name)
    end = time.monotonic() + wait
    result = dict(ok=True, id=payload.get('id'), receipt=name, delivery='pending')
    while time.monotonic() < end:
        time.sleep(.2)
        try:
            current = locate(code)[1]
        except (ValueError, OSError):
            continue
        if name in current.get('rejected', []):
            result.update(ok=False, delivery='rejected')
            break
        if name in current['receipts']:
            result['delivery'] = 'acknowledged'
            break
    return result


def run(fn):
    try:
        print(json.dumps(fn(), ensure_ascii=False))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc)), ensure_ascii=False))
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['pair','status'])
    parser.add_argument('--binding-code', required=True)
    parser.add_argument('--receipt')
    parser.add_argument('--client', help='当前 AI 工具名称，如 WorkBuddy 或 Codex')
    args = parser.parse_args()
    if args.action == 'pair':
        client = ' '.join((args.client or '').split())
        if not re.fullmatch(r'[a-zA-Z0-9一-龥 ._+-]{1,40}', client):
            parser.error('pair 需要 --client 当前工具名称（1 至 40 字）')
        return post(args.binding_code, dict(type='pair', client=client), 8)
    folder, state = locate(args.binding_code)
    pending = [p.name for p in folder.glob('msg-*.json')]
    result = dict(ok=True, paired=state['paired'], clients=state.get('clients', []), updatedAt=state['updatedAt'], pending=len(pending))
    if args.receipt:
        result['delivery'] = ('acknowledged' if args.receipt in state['receipts']
                              else 'rejected' if args.receipt in state.get('rejected', [])
                              else 'pending' if args.receipt in pending else 'unknown')
    return result


if __name__ == '__main__':
    run(main)
