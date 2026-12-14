"""Local, explicit checkpoints and dependency-aware comparison."""
from __future__ import annotations
from collections import defaultdict, deque
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile

from doctor_scan import checked_stat, relative, LIMIT

MAX_STATE = 32 * 1024 * 1024
# This version identifies the persisted checkpoint format, independent of releases.
SCHEMA = "ai-instruction-doctor/0.2.0"


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=True).encode()).hexdigest()


def state_path(path, roots):
    p = Path(os.path.abspath(Path(path).expanduser()))
    if p.suffix.lower() != '.json' or any(p.is_relative_to(root) for root in roots):
        raise ValueError('use a separate .json path outside all scanned roots')
    checked_stat(p.parent)
    if os.path.lexists(p):
        info = checked_stat(p)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('state must be a regular unlinked file')
    return p


def read_state(path, roots, inspect):
    with path.open('rb') as f:
        raw = f.read(MAX_STATE + 1)
    if len(raw) > MAX_STATE:
        raise ValueError('state too large')
    envelope = json.loads(raw)
    data = envelope['data']
    if (data['schema'] != SCHEMA or data['inspect'] is not inspect
            or envelope['digest'] != digest(data)
            or [j['root'] for j in data['jobs']] != list(map(str, roots))):
        raise ValueError('checkpoint integrity or scope mismatch')
    for root, job in zip(roots, data['jobs']):
        if len(job['pending']) > LIMIT * 2:
            raise ValueError('checkpoint queue too large')
        for key, offset, _ in job['pending']:
            relative(root, key)
            if not isinstance(offset, int) or not 0 <= offset <= LIMIT:
                raise ValueError('invalid cursor')
        for row in job['files']:
            relative(root, row['path'])
            for key in row.get('refs', []):
                relative(root, key)
    return data


@contextmanager
def exclusive(path):
    if not path:
        yield
        return
    lock = path.with_name(path.name + '.lock')
    lock.open('x').close()
    try:
        yield
    finally:
        lock.unlink()


def write_state(path, jobs, inspect, baseline):
    data = dict(schema=SCHEMA, inspect=inspect, jobs=jobs, baseline=baseline)
    raw = json.dumps(dict(data=data, digest=digest(data)), ensure_ascii=True).encode()
    if len(raw) > MAX_STATE:
        raise ValueError('state too large; use smaller roots')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        except OSError:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def changes(old, job):
    before = {row['path']: row for row in old['files']}
    after = {row['path']: row for row in job['files']}
    reliable = old['status'] == job['status'] == 'complete'
    added = sorted(after.keys() - before.keys())
    removed = sorted(before.keys() - after.keys()) if reliable else None
    modified = []
    for key in before.keys() & after.keys():
        first, last = before[key], after[key]
        if first != last:
            modified.append(key)
    reverse = defaultdict(set)
    for row in [*before.values(), *after.values()]:
        for target in row.get('refs', []):
            reverse[target].add(row['path'])
    seeds = set(added + modified + (removed or []))
    queue = deque(seeds)
    visited = set(seeds)
    while queue:
        key = queue.popleft()
        for parent in reverse[key] - visited:
            visited.add(parent)
            queue.append(parent)
    return dict(added=added, removed=removed, modified=sorted(modified),
                affected=sorted((visited - seeds) & after.keys()), complete=reliable)
