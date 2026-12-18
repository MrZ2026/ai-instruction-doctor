"""Bounded local discovery. File contents are optional, never included in records."""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import time

from doctor_links import targets

EXCLUDE = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'dist', 'build',
           '.next', 'vendor', 'target', '.pytest_cache', '.mypy_cache', 'site-packages',
           'wheel-cache', '.pnpm-store', 'winsxs'}
CONFIG = {'.codex', '.claude', '.gemini', '.cursor', '.vscode', '.roo', '.github',
          '.windsurf', '.clinerules', '.agents'}
RULES = {'agents.md', 'agents.override.md', 'claude.md', 'claude.local.md', 'gemini.md',
         '.cursorrules', '.windsurfrules', 'copilot-instructions.md', 'context.md',
         'soul.md', 'user.md', 'memory.md', '.clinerules'}
DOCS = {'.md', '.mdx', '.mdc', '.txt', '.rst'}
LIMIT = 50000
MAX_BYTES = 1_500_000
PRIVATE = re.compile(r'(?i)(?:^\.env(?:\.|$)|auth\.json|secrets?\.|credentials?\.|'
                     r'cookie[s]?\.|\.pem$|\.key$|password\.|^(?:sk-|ghp_|eyJ)[\w-]{12,})')


def excluded(parent, name):
    return (name.lower() in EXCLUDE or PRIVATE.search(name) is not None or
            (parent.lower() == '.codex' and name.lower() in {
                'sessions', 'archived_sessions', 'logs', 'visualizations', 'tmp', '.tmp'}))


def path_blocked(root, path):
    if not path.is_relative_to(root):
        return True
    parent = root.name
    for part in path.relative_to(root).parts:
        if excluded(parent, part):
            return True
        parent = part
    return False


def classify(path: Path, parts=None) -> str | None:
    name = path.name.lower()
    if parts is None:
        parts = {p.lower() for p in path.parent.parts}
    suffix = path.suffix.lower()
    if name == 'skill.md':
        return 'skill'
    if name in RULES or name.endswith('.instructions.md'):
        return 'instruction'
    if name == 'automation.toml' and 'automations' in parts:
        return 'automation-candidate'
    if name == 'openai.yaml' and path.parent.name.lower() == 'agents':
        return 'skill-metadata'
    if name in {'mcp.json', '.mcp.json'} or (parts & CONFIG and name in {
            'config.toml', 'settings.json', 'settings.local.json', 'hooks.json', 'requirements.toml'}):
        return 'configuration-candidate'
    if 'hooks' in parts and suffix in {'.py', '.js', '.ts', '.mjs', '.cjs', '.sh', '.ps1', '.json'}:
        return 'hook-or-automation-candidate'
    if 'rules' in parts and suffix == '.rules':
        return 'permission-rule-candidate'
    if 'rules' in parts and '.cursor' in parts and suffix == '.mdc':
        return 'cursor-rule-candidate'
    if suffix in DOCS and ('.clinerules' in parts or ('rules' in parts and parts & CONFIG)):
        return 'rule-candidate'
    if suffix in DOCS and ('prompts' in parts or 'prompt' in name or 'commands' in parts):
        return 'prompt-candidate'
    if 'references' in parts and suffix in DOCS:
        return 'reference'
    if 'memories' in parts or 'memories_v2' in parts:
        return 'memory-candidate' if suffix == '.md' else None
    return None


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


def checked_stat(path):
    # Never resolve a junction before checking the ancestor chain.
    for parent in reversed(path.parents):
        if is_link(parent.lstat()):
            raise LinkSkipped()
    info = path.lstat()
    if is_link(info):
        raise LinkSkipped()
    return info


class LinkSkipped(OSError):
    pass


def relative(root, key):
    if (not isinstance(key, str) or not key or '\0' in key or '\\' in key
            or ':' in key or '..' in Path(key).parts or PureWindowsPath(key).anchor):
        raise ValueError('invalid checkpoint path')
    return root / key


def reference_tree(root, path):
    return 'references' in path.parent.relative_to(root).parts


def inline_base(root, path, item, child):
    # Only attempt a skill-relative fallback after a definite local miss.
    if '..' in item.parts or not reference_tree(root, path):
        return child
    try:
        checked_stat(child)
        return child
    except FileNotFoundError:
        pass
    except OSError:
        return child

    for base in path.parents:
        if not base.is_relative_to(root):
            break
        try:
            marker = checked_stat(base / 'SKILL.md')
        except FileNotFoundError:
            continue
        except OSError:
            break
        # The closest marker owns this document. Never cross a nested skill.
        if (not stat.S_ISREG(marker.st_mode)
                or path.relative_to(base).parts[0] != 'references'):
            break
        fallback = base / item
        if path_blocked(root, fallback):
            break
        try:
            if stat.S_ISREG(checked_stat(fallback).st_mode):
                return fallback
        except OSError:
            pass
        break
    return child


def doc_refs(root, path, body):
    refs = set()
    blocked = 0
    inline = set()
    for raw in targets(body, inline=inline):
        item = Path(raw.replace('\\', '/'))
        if item.suffix.lower() not in DOCS:
            continue
        if PureWindowsPath(raw).anchor or ':' in raw or '\0' in raw:
            blocked += 1
            continue
        child = Path(os.path.abspath(path.parent / item))
        if path_blocked(root, child):
            blocked += 1
            continue
        if raw in inline:
            child = inline_base(root, path, item, child)
        refs.add(child.relative_to(root).as_posix())
        if len(refs) >= 256:
            blocked += 1
            break
    return sorted(refs), blocked


def record(root, path, info, kind, inspect, previous):
    row = dict(path=path.relative_to(root).as_posix(), kind=kind, size_bytes=info.st_size,
               modified_utc=datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat(),
               loading='found-candidate', evidence='metadata')
    if not inspect or kind not in {'instruction', 'skill', 'reference', 'prompt-candidate',
                                    'cursor-rule-candidate', 'rule-candidate'}:
        return row
    if info.st_size > MAX_BYTES:
        row['issue'] = 'size-limit'
        return row
    with path.open('rb') as stream:
        current = os.fstat(stream.fileno())
        if not os.path.samestat(current, info):
            row['issue'] = 'changed-during-read'
            return row
        data = stream.read(MAX_BYTES + 1)
        after = os.fstat(stream.fileno())
    if len(data) != info.st_size or after.st_mtime_ns != info.st_mtime_ns:
        row['issue'] = 'changed-during-read'
        return row
    row.update(sha256=hashlib.sha256(data).hexdigest(), evidence='content-hash')
    # Bare inline references depend on directory state even for unchanged text.
    dynamic_base = reference_tree(root, path) and b'references' in data and b'\x60' in data
    if (previous and not dynamic_base and previous.get('sha256') == row['sha256']
            and 'refs' in previous and 'lines' in previous):
        row['refs'] = previous['refs']
        row['lines'] = previous['lines']
        return row
    try:
        body = data.decode('utf-8-sig')
        row['lines'] = len(body.splitlines())
        row['refs'], blocked = doc_refs(root, path, body)
        if blocked:
            row['issue'] = 'references-blocked-or-limited'
    except (UnicodeError, ValueError, RecursionError):
        row['issue'] = 'unreadable-reference-text'
    return row


def fresh(root):
    return dict(root=str(root), pending=[['.', 0, None]], files=[], gaps=[], excluded=0,
                visited=0, status='paused', started_utc=datetime.now(timezone.utc).isoformat())


def listing(path):
    # Limit memory even if a directory contains millions of entries.
    items = []
    with os.scandir(path) as entries:
        for entry in entries:
            if len(items) == LIMIT:
                return None
            items.append(entry)
    # The checkpoint offset counts all names, including exclusions.
    items.sort(key=lambda item: item.name)
    return items


def scan(job, inspect, max_entries, seconds, previous=(), *, retry_timeout=False):
    root = Path(job['root'])
    queue = deque(job['pending'])
    deadline = time.monotonic() + seconds
    rows = {r['path']: r for r in job['files']}
    cached = {r['path']: r for r in previous}
    gaps = job['gaps']
    remaining = max_entries

    def read_once_more(operation, *args, **kwargs):
        # Only retry idempotent local reads. Never retry permission failures.
        try:
            return operation(*args, **kwargs)
        except TimeoutError:
            if not retry_timeout or time.monotonic() >= deadline:
                raise
            return operation(*args, **kwargs)

    def gap(key, status):
        gaps.append(dict(path=key, status=status))

    def capture(p, info, kind):
        row = read_once_more(record, root, p, info, kind, inspect,
                             cached.get(p.relative_to(root).as_posix()))
        rows[row['path']] = row
        if 'issue' in row:
            gap(row['path'], row['issue'])

    while queue and remaining > 0 and time.monotonic() < deadline:
        if len(queue) + len(rows) + len(gaps) >= LIMIT:
            gap('.', 'root-budget-split-required')
            queue.clear()
            break
        key, index, stamp = queue.popleft()
        if stamp == 'references':
            break
        path = relative(root, key)
        if path_blocked(root, path):
            gap(key, 'unsafe-checkpoint-path')
            continue
        try:
            info = read_once_more(checked_stat, path)
            if not stat.S_ISDIR(info.st_mode):
                gap(key, 'not-directory')
                continue
            if stamp is not None and info.st_mtime_ns != stamp:
                gap(key, 'directory-changed-rescan')
                continue
            entries = read_once_more(listing, path)
            if entries is None:
                gap(key, 'directory-budget-split-required')
                continue
            if not entries:
                remaining -= 1
            parts = {part.lower() for part in path.parts}
            while index < len(entries):
                if remaining <= 0 or time.monotonic() >= deadline:
                    queue.appendleft([key, index, info.st_mtime_ns])
                    break
                entry = entries[index]
                name = entry.name
                index += 1
                remaining -= 1
                job['visited'] += 1
                if excluded(path.name, name):
                    job['excluded'] += 1
                    continue
                rel = name if key == '.' else f'{key}/{name}'
                try:
                    # A junction may look like a directory even with follow_symlinks=False.
                    meta = read_once_more(entry.stat, follow_symlinks=False)
                    if is_link(meta):
                        gap(rel, 'link-skipped')
                    elif stat.S_ISDIR(meta.st_mode):
                        queue.append([rel, 0, None])
                    elif stat.S_ISREG(meta.st_mode):
                        p = path / name
                        kind = classify(p, parts)
                        if not kind:
                            continue
                        # Windows DirEntry metadata can be stale and lacks file IDs.
                        # Use fresh identity for record() and its fstat comparison.
                        current = read_once_more(p.lstat)
                        if is_link(current):
                            gap(rel, 'link-skipped')
                        elif not stat.S_ISREG(current.st_mode):
                            gap(rel, 'not-regular')
                        else:
                            capture(p, current, kind)
                except TimeoutError:
                    gap(rel, 'read-timeout')
                except (OSError, ValueError, OverflowError):
                    gap(rel, 'inaccessible')
        except TimeoutError:
            gap(key, 'read-timeout')
        except LinkSkipped:
            gap(key, 'link-skipped')
        except (OSError, ValueError):
            gap(key, 'inaccessible')
    if not queue and inspect:
        missing = {ref for row in rows.values() for ref in row.get('refs', [])} - rows.keys()
        visited = {g['path'] for g in gaps}
        missing.difference_update(visited)
        while missing:
            if len(rows) + len(gaps) >= LIMIT:
                gap('.', 'reference-budget-split-required')
                break
            if remaining <= 0 or time.monotonic() >= deadline:
                queue.append(['.', 0, 'references'])
                break
            key = missing.pop()
            if key in visited:
                continue
            visited.add(key)
            remaining -= 1
            try:
                path = relative(root, key)
                if path.suffix.lower() not in DOCS or path_blocked(root, path):
                    gap(key, 'unsafe-reference')
                    continue
                info = read_once_more(checked_stat, path)
                if not stat.S_ISREG(info.st_mode):
                    gap(key, 'not-regular')
                    continue
                capture(path, info, 'reference')
                missing.update(ref for ref in rows[key].get('refs', []) if ref not in rows)
            except TimeoutError:
                gap(key, 'read-timeout')
            except (OSError, ValueError, OverflowError):
                gap(key, 'missing-or-unsafe-reference')
    job['pending'] = list(queue)
    job['files'] = sorted(rows.values(), key=lambda r: r['path'])
    job['updated_utc'] = datetime.now(timezone.utc).isoformat()
    job['status'] = 'paused' if queue else ('partial' if gaps else 'complete')
    return job
