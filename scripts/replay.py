"""Replay a closed set of local checks on explicitly supplied sanitized inputs."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import tempfile
import time
import unicodedata

from doctor_scan import PRIVATE, checked_stat, fresh, scan
from validate_skill import inspect_skill

MAX_SUITE = 2_000_000
MAX_FILE = 100_000
MAX_TASKS = 64
MAX_FILES = 128
SECRET = re.compile(
    r'(?i)(?:\b(?:sk-|ghp_|github_pat_|eyJ)[\w-]{10,}|-----BEGIN [\w ]*PRIVATE KEY'
    r'|\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|authorization|cookie)'
    r'[\x22\x27]?\s*[:=]\s*[\x22\x27]?[^\s\x22\x27]{4,}|\bbearer\s+\S{5,})'
)
KINDS = {'instruction', 'skill', 'automation-candidate', 'skill-metadata',
         'configuration-candidate', 'hook-or-automation-candidate', 'permission-rule-candidate',
         'cursor-rule-candidate', 'rule-candidate', 'prompt-candidate', 'reference',
         'memory-candidate'}


def require(condition):
    if not condition:
        raise ValueError('invalid replay input')


def fingerprint(record):
    raw = json.dumps(record, ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result)
        result[key] = value
    return result


def clean_string(value, limit):
    require(isinstance(value, str) and len(value.encode('utf-8')) <= limit)
    require(not SECRET.search(value) and '\0' not in value)


def safe_key(key):
    clean_string(key, 180)
    parts = key.split('/')
    require(len(parts) <= 12 and not PureWindowsPath(key).anchor)
    for part in parts:
        require(part and part not in {'.', '..'} and not part.endswith((' ', '.')))
        require(not re.search(r'[\x00-\x1f\\:*?"<>|]', part))
        reserved = (os.path.isreserved(part) if hasattr(os.path, 'isreserved')
                    else PureWindowsPath(part).is_reserved())
        require(not reserved and not PRIVATE.search(part))
    return unicodedata.normalize('NFC', key).casefold()


def validate_files(files):
    require(isinstance(files, dict) and 1 <= len(files) <= MAX_FILES)
    names = set()
    for key, body in files.items():
        normalized = safe_key(key)
        require(normalized not in names)
        names.add(normalized)
        clean_string(body, MAX_FILE)
    for key in names:
        require(not any(p.as_posix() in names for p in Path(key).parents))


def validate_task(task):
    common = {'id', 'source', 'operation', 'expect'}
    require(isinstance(task, dict) and common <= task.keys())
    clean_string(task['id'], 64)
    require(re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', task['id']))
    require(task['source'] in ('history', 'synthetic'))
    expected = task['expect']
    require(isinstance(expected, dict))
    op = task['operation']
    if op == 'manual':
        require(set(task) == common | {'prompt'} and set(expected) == {'criteria'})
        clean_string(task['prompt'], MAX_FILE)
        checks = expected['criteria']
        require(task['prompt'].strip() and isinstance(checks, list) and 1 <= len(checks) <= 32)
        for entry in checks:
            clean_string(entry, 1000)
            require(entry.strip())
        return
    require(op in ('inventory', 'validate'))
    require(set(task) == common | ({'files', 'skill_name'} if op == 'validate' else {'files'}))
    validate_files(task['files'])
    if op == 'validate':
        require(set(expected) == {'valid'} and type(expected['valid']) is bool)
        require('SKILL.md' in task['files'])
        name = task['skill_name']
        safe_key(name)
        require(re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name) and len(name) <= 64)
    else:
        require(set(expected) == {'counts', 'status'})
        require(expected['status'] in ('complete', 'partial'))
        counts = expected['counts']
        require(isinstance(counts, dict) and counts.keys() <= KINDS)
        require(all(type(n) is int and 0 < n <= MAX_FILES for n in counts.values()))


def load_manifest(path):
    path = Path(path).absolute()
    require(path.suffix.lower() == '.json' and not PRIVATE.search(path.name))
    require(not PureWindowsPath(str(path)).drive.startswith('\\\\'))
    require(not {'sessions', 'archived_sessions', 'memories', 'memories_v2'} &
            {part.lower() for part in path.parts})
    info = checked_stat(path)
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= MAX_SUITE)
    with path.open('rb') as source:
        require(os.path.samestat(info, os.fstat(source.fileno())))
        raw = source.read(MAX_SUITE + 1)
    require(len(raw) == info.st_size)
    data = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_keys)
    validate_manifest(data)
    return data


def validate_manifest(data):
    require(isinstance(data, dict) and set(data) == {'version', 'tasks'})
    require(type(data['version']) is int and data['version'] == 1)
    tasks = data['tasks']
    require(isinstance(tasks, list) and 1 <= len(tasks) <= MAX_TASKS)
    for task in tasks:
        validate_task(task)
    require(len({t['id'] for t in tasks}) == len(tasks))


def execute(task):
    # Only data is staged. Never change cwd, sys.path or import a file from this directory.
    validate_task(task)
    require(task['operation'] in ('inventory', 'validate'))
    with tempfile.TemporaryDirectory(prefix='doctor-replay-') as directory:
        root = Path(directory) / task.get('skill_name', 'fixture')
        root.mkdir()
        checked_stat(root)
        for key, value in task['files'].items():
            child = root / key
            child.parent.mkdir(parents=True, exist_ok=True)
            checked_stat(child.parent)
            with child.open('xb') as stream:
                stream.write(value.encode('utf-8'))
        if task['operation'] == 'inventory':
            job = scan(fresh(root), True, 5000, 10)
            return {'counts': dict(Counter(r['kind'] for r in job['files'])),
                    'status': job['status'], 'gaps': len(job['gaps'])}
        if task['operation'] == 'validate':
            # Absence of the parser must never count as a successful negative test.
            import yaml
            require(hasattr(yaml, 'SafeLoader'))
            errors, notes = inspect_skill(root)
            return {'valid': not errors, 'errors': len(errors), 'notes': len(notes)}
        raise ValueError('unsupported operation')


def evaluate(task, run):
    result = {k: task[k] for k in ('id', 'source', 'operation')}
    result.update(input_sha256=fingerprint(task), actual=None, elapsed_ms=None, checks={},
                  status='planned', tokens=None, interventions=None)
    if task['operation'] == 'manual':
        result['status'] = 'manual-pending'
    elif run:
        start = time.perf_counter()
        try:
            result['actual'] = actual = execute(task)
            result['checks'] = {k: actual[k] == value for k, value in task['expect'].items()}
            result['status'] = 'passed' if all(result['checks'].values()) else 'failed'
        except (OSError, ValueError, ImportError, RecursionError, OverflowError):
            result['status'] = 'error'
            result['error'] = 'isolated-check-unavailable'
        result['elapsed_ms'] = round((time.perf_counter() - start) * 1000, 3)
    return result


def replay(manifest, run=False, manual=None):
    validate_manifest(manifest)
    require(type(run) is bool)
    version_text = (Path(__file__).resolve().parents[1] / 'SKILL.md').read_text(encoding='utf-8-sig')
    match = re.search(r'(?m)^\s+version:\s*([0-9]+\.[0-9]+\.[0-9]+)\s*$', version_text)
    require(match and not (run and manual is not None))
    results = [evaluate(task, run) for task in manifest['tasks']]
    report = dict(version=1, skill_version=match[1], suite_sha256=fingerprint(manifest),
                  tasks=results, counts=dict(Counter(row['status'] for row in results)))
    if manual is not None:
        selected = [t for t in manifest['tasks'] if t['operation'] == 'manual' and t['id'] == manual]
        require(len(selected) == 1)
        report['manual_input'] = selected[0]
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--manifest', type=Path, required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--run', action='store_true', help='Opt in to isolated temporary files.')
    group.add_argument('--manual', help='Display the approved redacted prompt and criteria by id.')
    args = parser.parse_args()
    try:
        report = replay(load_manifest(args.manifest), args.run, args.manual)
    except (ValueError, OSError, TypeError, OverflowError, RecursionError):
        print('Invalid, unsafe or inaccessible replay input. Check references/replay.md.', file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if any(k in report['counts'] for k in ('failed', 'error')):
        return 1
    return 3 if args.run and 'manual-pending' in report['counts'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
