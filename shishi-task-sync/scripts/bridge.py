"""Desktop file transport. Never edit WeChat's storage database."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid
import preferences

APP = 'wxe48972b0741a3e64'
PREFIX = 'shishi-v2-'
CODE = re.compile(r'SHI-[A-Z2-9]{4}(?:-[A-Z2-9]{4}){2}')
BASE = Path.home() / 'Library/Containers/com.tencent.xinWeChat/Data/Documents/app_data/radium/users'


def locate(code, root=None):
    code = (code or '').strip().upper()
    if not CODE.fullmatch(code):
        raise ValueError('请明确指定正确的 --binding-code')
    root = root or os.getenv('SHISHI_MINIPROGRAM_DATA')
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


def resolve(args):
    if args.binding_code:
        return locate(args.binding_code)
    client = preferences.host(args.client)
    config = preferences.load(client)
    folder, state = locate(config['code'], config.get('root'))
    if config.get('receipt'):
        if config['receipt'] not in state['receipts']:
            raise ValueError('等待本次配对确认，请打开小程序首页后重试，必要时重新连接')
        config.pop('receipt')
        preferences.save(client, config)
    if not state.get('paired'):
        raise ValueError('绑定失效，请重新连接')
    return folder, state


def post(code, payload, wait=5, root=None):
    folder, state = locate(code, root)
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
            current = locate(code, root)[1]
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
    parser.add_argument('action', choices=['pair','status','forget'])
    parser.add_argument('--binding-code')
    parser.add_argument('--receipt')
    parser.add_argument('--client', help='当前 AI 工具名称，如 WorkBuddy 或 Codex')
    args = parser.parse_args()
    if args.action == 'forget':
        preferences.path(args.client).unlink(missing_ok=True)
        return dict(ok=True, forgotten=True)
    if args.action == 'pair':
        client = preferences.host(args.client)
        if not args.binding_code:
            parser.error('首次连接请传入 --binding-code')
        config = dict(code=args.binding_code.strip().upper())
        if os.getenv('SHISHI_MINIPROGRAM_DATA'):
            config['root'] = str(Path(os.environ['SHISHI_MINIPROGRAM_DATA']).expanduser().resolve())
        result = post(config['code'], dict(type='pair', client=client), 8)
        if result['delivery'] != 'acknowledged':
            config['receipt'] = result['receipt']
        preferences.save(client, config)
        result['saved'] = 'receipt' not in config
        return result
    folder, state = resolve(args)
    pending = [p.name for p in folder.glob('msg-*.json')]
    result = dict(ok=True, paired=state['paired'], clients=state.get('clients', []), updatedAt=state['updatedAt'], pending=len(pending))
    if args.receipt:
        result['delivery'] = ('acknowledged' if args.receipt in state['receipts']
                              else 'rejected' if args.receipt in state.get('rejected', [])
                              else 'pending' if args.receipt in pending else 'unknown')
    return result


if __name__ == '__main__':
    run(main)
