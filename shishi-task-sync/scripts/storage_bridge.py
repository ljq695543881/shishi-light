#!/usr/bin/env python3
"""定位并安全读写事事轻记在本机客户端中的本地存储。

绑定码由小程序写入自己的本地存储。脚本只会修改已经通过绑定码识别的
任务文件，不会根据模糊的最近修改时间猜测账号。
"""

import json
import os
import re
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path


STORAGE_KEY = "wb_workbench_v1"
BINDING_KEY = "shishi_bridge_marker_v1"
BINDING_APP = "shishi-light"
BINDING_VERSION = 1
BINDING_PATTERN = re.compile(r"^SHI-[A-Z2-9]{4}(?:-[A-Z2-9]{4}){2}$")
CONFIG_DIR = Path.home() / ".shishi-light"
BINDING_CONFIG = CONFIG_DIR / "miniapp-binding.json"
QUADS = ("q1", "q2", "q3", "q4")
IGNORED_DIRS = {
    ".git", "Cache", "Caches", "GPUCache", "Code Cache", "Crash Reports",
    "node_modules", "IndexedDB", "Service Worker"
}
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class BridgeError(RuntimeError):
    """本地桥接失败，但不应导致 Skill 主流程崩溃。"""


def default_roots():
    roots = []
    explicit = os.environ.get("SHISHI_MINIPROGRAM_DATA")
    if explicit:
        roots.append(Path(explicit).expanduser())
    if sys.platform == "darwin":
        roots.extend((Path.home() / "Library" / "Application Support",
                      Path.home() / "Library" / "Containers",
                      Path.home() / "Library" / "Group Containers"))
    elif os.name == "nt":
        for name in ("APPDATA", "LOCALAPPDATA"):
            value = os.environ.get(name)
            if value:
                roots.append(Path(value))
    else:
        roots.extend((Path.home() / ".config", Path.home() / ".local" / "share"))
    return unique_existing_paths(roots)


def unique_existing_paths(paths):
    result = []
    seen = set()
    for path in paths:
        try:
            resolved = path.expanduser().resolve()
        except OSError:
            continue
        key = str(resolved)
        if key in seen or not resolved.exists():
            continue
        seen.add(key)
        result.append(resolved)
    return result


def storage_files(root, max_depth=10):
    """只扫描可能是小程序存储的 JSON，避免遍历整个用户目录的所有文件。"""
    root = Path(root).expanduser()
    if not root.is_dir():
        return
    try:
        root = root.resolve()
    except OSError:
        return
    for current, directories, filenames in os.walk(root):
        current_path = Path(current)
        try:
            depth = len(current_path.relative_to(root).parts)
        except ValueError:
            continue
        if depth >= max_depth:
            directories[:] = []
        else:
            directories[:] = [name for name in directories if name not in IGNORED_DIRS]
        for filename in filenames:
            lower = filename.lower()
            if not lower.endswith(".json"):
                continue
            if not (lower.startswith("storage_") or
                    lower.startswith("localstorage_") or
                    lower in ("storage.json", "storage_meta.json")):
                continue
            path = current_path / filename
            try:
                if path.stat().st_size > 32 * 1024 * 1024:
                    continue
            except OSError:
                continue
            yield path


def _iter_storage_buckets(document):
    if not isinstance(document, dict):
        return
    if isinstance(document.get("0"), dict):
        yield document["0"]
    for value in document.values():
        if isinstance(value, dict) and value is not document.get("0"):
            yield value


def _decode_entry(entry):
    if isinstance(entry, dict) and "data" in entry:
        value = entry.get("data")
    else:
        value = entry
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (TypeError, ValueError):
            return value
    return value


def _binding_from_document(document):
    for bucket in _iter_storage_buckets(document):
        if BINDING_KEY not in bucket:
            continue
        value = _decode_entry(bucket[BINDING_KEY])
        if not isinstance(value, dict):
            continue
        code = str(value.get("code") or "").upper()
        try:
            version = int(value.get("version") or 0)
        except (TypeError, ValueError):
            version = 0
        if (value.get("app") == BINDING_APP and
                version == BINDING_VERSION and
                BINDING_PATTERN.fullmatch(code)):
            return {"app": BINDING_APP, "version": BINDING_VERSION, "code": code}
    return None


def _read_document(path):
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            document = json.load(handle)
        return document if isinstance(document, dict) else None
    except (OSError, ValueError, TypeError, UnicodeDecodeError):
        return None


def _read_tasks_from_document(document, storage_key=STORAGE_KEY):
    for bucket in _iter_storage_buckets(document):
        entry = bucket.get(storage_key)
        if not entry:
            continue
        raw = _decode_entry(entry)
        if isinstance(raw, list):
            return raw
    return None


def find_bindings(roots=None, binding_code=""):
    wanted = str(binding_code or "").strip().upper()
    candidates = []
    seen = set()
    for root in unique_existing_paths(roots or default_roots()):
        for path in storage_files(root):
            try:
                resolved = str(path.resolve())
            except OSError:
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            document = _read_document(path)
            binding = _binding_from_document(document)
            if not binding or (wanted and binding["code"] != wanted):
                continue
            tasks = _read_tasks_from_document(document) or []
            candidates.append({
                "path": Path(resolved),
                "code": binding["code"],
                "tasks": tasks,
                "mtime": path.stat().st_mtime
            })
    candidates.sort(key=lambda item: item["mtime"], reverse=True)
    return candidates


def _load_config():
    try:
        with BINDING_CONFIG.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _save_config(path, code):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    payload = {"version": 1, "code": code, "path": str(path)}
    temporary = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=CONFIG_DIR,
                                        prefix="miniapp-binding-", suffix=".tmp",
                                        delete=False) as handle:
            temporary = Path(handle.name)
            json.dump(payload, handle, ensure_ascii=False, indent=2)
        try:
            os.chmod(temporary, 0o600)
        except OSError:
            pass
        os.replace(temporary, BINDING_CONFIG)
    finally:
        if temporary and temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


def resolve_storage(roots=None, binding_code="", remember=True):
    """按已绑定标记定位唯一数据文件，返回候选对象或 None。"""
    wanted = str(binding_code or "").strip().upper()
    config = _load_config()
    configured_path = config.get("path")
    configured_code = str(config.get("code") or "").upper()
    if configured_path and (not wanted or configured_code == wanted):
        path = Path(str(configured_path)).expanduser()
        document = _read_document(path)
        binding = _binding_from_document(document)
        if binding and (not wanted or binding["code"] == wanted):
            tasks = _read_tasks_from_document(document) or []
            return {"path": path, "code": binding["code"], "tasks": tasks,
                    "mtime": path.stat().st_mtime}

    candidates = find_bindings(roots=roots, binding_code=wanted)
    if not candidates:
        return None
    if len(candidates) > 1:
        raise BridgeError("找到多个绑定账号，请指定绑定码")
    selected = candidates[0]
    if remember:
        _save_config(selected["path"], selected["code"])
    return selected


def _encode_entry(entry, value):
    if isinstance(entry, dict):
        updated = dict(entry)
        if isinstance(entry.get("data"), str) or entry.get("dataType") == "String":
            updated["data"] = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            updated.setdefault("dataType", "String")
        else:
            updated["data"] = value
        return updated
    return {"data": json.dumps(value, ensure_ascii=False, separators=(",", ":")),
            "dataType": "String"}


def _find_bucket(document):
    if not isinstance(document, dict):
        raise BridgeError("本地数据格式不是对象")
    if isinstance(document.get("0"), dict):
        return document["0"]
    for bucket in _iter_storage_buckets(document):
        return bucket
    document["0"] = {}
    return document["0"]


def _title_key(title):
    return re.sub(r"\s+", " ", str(title or "")).strip().lower()


def _make_id():
    return "ai_" + format(int(time.time() * 1000), "x") + "_" + secrets.token_hex(2)


def _normalized_incoming(item):
    if not isinstance(item, dict):
        raise BridgeError("任务格式不正确")
    title = re.sub(r"\s+", " ", str(item.get("title") or "")).strip()[:80]
    if not title:
        raise BridgeError("任务名称不能为空")
    quad = item.get("quad") if item.get("quad") in QUADS else "q4"
    done = bool(item.get("done", False))
    now = int(time.time() * 1000)
    source_id = str(item.get("sourceId") or item.get("id") or "").strip()
    if source_id and not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", source_id):
        source_id = ""
    try:
        done_at = int(item.get("doneAt") or now) if done else 0
    except (TypeError, ValueError):
        done_at = now if done else 0
    try:
        created_at = int(item.get("createdAt") or now)
    except (TypeError, ValueError):
        created_at = now
    return {
        "id": source_id or _make_id(),
        "title": title,
        "quad": quad,
        "done": done,
        "doneAt": max(0, done_at),
        "createdAt": max(0, created_at),
        "topDate": "",
        "isExample": False,
        "source": "ai"
    }


def merge_task(tasks, item):
    if not isinstance(tasks, list):
        raise BridgeError("任务数据不是数组")
    incoming = _normalized_incoming(item)
    incoming_id = incoming["id"]
    for existing in tasks:
        if isinstance(existing, dict) and str(existing.get("id") or "") == incoming_id:
            existing.update({
                "title": incoming["title"], "quad": incoming["quad"],
                "done": incoming["done"], "doneAt": incoming["doneAt"],
                "topDate": "" if incoming["done"] else existing.get("topDate", ""),
                "source": "ai"
            })
            return incoming_id, False, True
    key = _title_key(incoming["title"])
    for existing in tasks:
        if (isinstance(existing, dict) and
                _title_key(existing.get("title")) == key and
                bool(existing.get("done")) == incoming["done"]):
            return str(existing.get("id") or incoming_id), False, False
    tasks.append(incoming)
    return incoming_id, True, True


def _backup(path):
    backup_dir = CONFIG_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / (path.name + "." + stamp + ".bak")
    shutil.copy2(path, backup_path)
    return backup_path


def write_task(item, roots=None, binding_code=""):
    """直接合并一条任务；未找到绑定时返回明确原因，不抛出异常。"""
    try:
        selected = resolve_storage(roots=roots, binding_code=binding_code)
        if not selected:
            return {"ok": False, "reason": "binding_not_found"}
        path = selected["path"]
        document = _read_document(path)
        if document is None:
            return {"ok": False, "reason": "storage_unreadable"}
        bucket = _find_bucket(document)
        entry = bucket.get(STORAGE_KEY)
        tasks = _read_tasks_from_document(document)
        if entry is None or tasks is None:
            return {"ok": False, "reason": "task_storage_not_found"}
        task_id, created, changed = merge_task(tasks, item)
        if not changed:
            return {"ok": True, "mode": "local-storage", "created": False,
                    "updated": False, "id": task_id}
        backup = _backup(path)
        bucket[STORAGE_KEY] = _encode_entry(entry, tasks)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent,
                                            prefix=path.name + ".", suffix=".tmp",
                                            delete=False) as handle:
                temporary = Path(handle.name)
                json.dump(document, handle, ensure_ascii=False, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            try:
                os.chmod(temporary, path.stat().st_mode & 0o777)
            except OSError:
                pass
            os.replace(temporary, path)
        finally:
            if temporary and temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
        return {"ok": True, "mode": "local-storage", "created": created,
                "updated": not created, "id": task_id,
                "backup": str(backup)}
    except (OSError, ValueError, TypeError, BridgeError) as error:
        return {"ok": False, "reason": str(error)}


def read_tasks(roots=None, binding_code=""):
    selected = resolve_storage(roots=roots, binding_code=binding_code)
    if not selected:
        return None
    return (selected["mtime"], str(selected["path"]), selected["tasks"], selected["code"])
