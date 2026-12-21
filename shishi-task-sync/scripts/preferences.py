"""Per-client local state, kept outside the public skill directory."""
import json
import os
from pathlib import Path
import re
import tempfile

HOME = Path.home()
DIR = HOME / '.shishi-light' / 'bindings'
HOSTS = {'codex': 'Codex', 'workbuddy': 'WorkBuddy'}


def host(name=None):
    if not name:
        for key in HOSTS:
            if Path(__file__).resolve().parent.parent.parent == HOME / ('.' + key) / 'skills':
                return HOSTS[key]
    label = ' '.join((name or '').split())
    if not re.fullmatch(r'[a-zA-Z0-9一-龥][a-zA-Z0-9一-龥 ._+-]{0,39}', label):
        raise ValueError('请用 --client 指定 AI 工具名称')
    return HOSTS.get(label.lower().replace(' ', ''), label)


def path(client):
    return DIR / (host(client).lower().replace(' ', '') + '.json')


def save(client, data):
    dest = path(client)
    DIR.mkdir(mode=0o700, exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile('w', dir=DIR, delete=False) as tmp:
        json.dump(data, tmp)
    os.replace(tmp.name, dest)


def load(client):
    dest = path(client)
    if not dest.is_file():
        raise ValueError('当前工具未绑定，请从小程序复制连接指令')
    return json.loads(dest.read_text(encoding='utf-8'))
