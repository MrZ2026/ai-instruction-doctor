"""Evidence coverage gate for Doctor reports. Does not grant edit permission."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat

from doctor_scan import checked_stat, PRIVATE
from doctor_state import digest
from doctor_queue import STAGES, worklist

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = 'd746f6b518ac4c8464296d222f24dd2780ad2cb6568c395ea790ff816c1026c5'
MAPPING = 'e37fa742af42f92146156bbcff91fffc67476489f91661aa7821a2136dbc8cb2'

DECISIONS = {'keep', 'simplify', 'rewrite', 'delete-candidate', 'confirm', 'unavailable'}
MAX_INPUT = 32 * 1024 * 1024


def require(ok):
    if not ok:
        raise ValueError('invalid review')


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def read_bytes(path, limit=MAX_INPUT):
    path = path.absolute()
    require(not PureWindowsPath(str(path)).drive.startswith('\\\\'))
    info = checked_stat(path)
    require(stat.S_ISREG(info.st_mode) and info.st_size <= limit)
    with path.open('rb') as fp:
        require(os.path.samestat(info, os.fstat(fp.fileno())))
        raw = fp.read(limit + 1)
    require(len(raw) == info.st_size)
    return raw


def load(path):
    require(path.suffix.lower() == '.json' and not PRIVATE.search(path.name))
    return json.loads(read_bytes(path).decode('utf-8-sig'), object_pairs_hook=unique)


def inspect_contract(root=ROOT):
    ref = root / 'references'
    original = read_bytes(ref / 'original-prompt.txt', 50000)
    require(hashlib.sha256(original).hexdigest() == ORIGINAL)
    mapping = read_bytes(ref / 'acceptance.md', 50000).decode('utf8').replace('\r\n', '\n').strip()
    require(hashlib.sha256(mapping.encode()).hexdigest() == MAPPING)
    clauses = {n for n, line in enumerate(original.decode().splitlines(), 1)
               if line.strip('\\ *')}
    assigned = []
    checks = {}
    documents, sections = {}, {}
    for row in mapping.splitlines():
        if not re.match(r'^\|[ADEP]\d\d\|', row):
            continue
        code, numbers, owner, section, _ = row.strip('|').split('|')
        require(code not in checks)
        checks[code] = [int(x) for x in numbers.split(',')]
        assigned.extend(checks[code])
        if owner not in documents:
            path = root / 'SKILL.md' if owner == 'SKILL' else ref / (owner + '.md')
            documents[owner] = read_bytes(path, 200000).decode('utf8')
        lines = documents[owner].splitlines()
        hits = [i for i, line in enumerate(lines)
                if re.match(r'^#{2,4} ' + re.escape(section), line)]
        require(len(hits) == 1)
        start = hits[0]
        level = len(lines[start].split(' ', 1)[0])
        body = []
        for line in lines[start+1:]:
            heading = re.match(r'^(#{1,6}) ', line)
            if heading and len(heading[1]) <= level:
                break
            if not heading and line.strip():
                body.append(line)
        require(body)
        sections[code] = digest([owner, section, body])
    require(sorted(assigned) == sorted(clauses) and len(checks) == 36)
    return checks, sections


def contract(root=ROOT):
    return inspect_contract(root)[0]


def plan(jobs):
    require(type(jobs) is list and 1 <= len(jobs) <= 64)
    checks, sections = inspect_contract()
    files, scope, gaps = {}, [], []
    seen = set()
    for i, job in enumerate(jobs, 1):
        require(job['inventory_version'] == '0.4.0' and job['inspect'] is True)
        require(job['status'] in ('paused', 'partial', 'complete'))
        rows = job['files']
        require(isinstance(rows, list) and job['summary']['files'] == len(rows))
        require(job['root'] not in seen)
        seen.add(job['root'])
        if job['status'] != 'complete' or job['gaps'] or job['pending_count']:
            gaps.append(i)
        scope.append([job['root'], job['status'], job['excluded'], job['gaps'], job['pending_count']])
        for j, row in enumerate(rows, 1):
            doc = row.get('sha256')
            if doc is not None:
                require(re.fullmatch('[0-9a-f]{64}', doc))
                require(type(row.get('lines')) is int and 0 <= row['lines'] <= 1500001)
            if row.get('issue') and i not in gaps:
                gaps.append(i)
            # Root and file offsets point into the supplied inventory; never echo raw paths.
            key = digest([job['root'], row['path']])
            require(key not in files)
            files[key] = dict(root=i, row=j, lines=row.get('lines') if doc else None,
                              basis='document' if doc else 'manual',
                              fingerprint=digest(row))
    fingerprint = digest([ORIGINAL, MAPPING, sections, scope, files])
    return dict(snapshot=fingerprint, sections=sections, files=files, checks=checks, incomplete_roots=gaps)


def receipt(code):
    require(isinstance(code, str) and re.fullmatch('[A-Z]{1,6}[1-9][0-9]{0,8}', code))


def progress(part, manual):
    fields = ('read', 'meaning', 'decision', 'reason', 'verification')
    require(set(part) <= {'first', 'last', *fields, 'manual_source'})
    for name in ('read', 'meaning', 'reason', 'verification', 'manual_source'):
        if name in part:
            receipt(part[name])
    if manual and 'read' in part:
        require('manual_source' in part)
    else:
        require('manual_source' not in part)
    if 'decision' in part:
        require(part['decision'] in DECISIONS)
    n = sum(name in part for name in fields)
    require(n != 3 and all(name in part for name in fields[:n]))
    if part.get('decision') in {'confirm', 'unavailable'}:
        return 'diagnosed'
    return STAGES[{0: 0, 1: 1, 2: 2, 4: 3, 5: 4}[n]]


def coverage(file, parts):
    require(isinstance(parts, list))
    last = 0
    pending = []
    # Metadata-only records need an independently attested rule review, not a file hash.
    manual = file['basis'] == 'manual'
    end = max(1, file['lines'] or 0)
    for part in parts:
        a, b = part['first'], part['last']
        require(type(a) is int and type(b) is int and last < a <= b <= end)
        if a > last + 1:
            pending.append(dict(first=last + 1, last=a - 1, stage='discovered'))
        stage = progress(part, manual)
        if stage != 'verified':
            pending.append(dict(first=a, last=b, stage=stage))
        last = b
    if last < end:
        pending.append(dict(first=last + 1, last=end, stage='discovered'))
    return min((p['stage'] for p in pending), key=STAGES.index, default='verified'), pending


def assess(jobs, ledger):
    return _assess(plan(jobs), ledger)


def _assess(expected, ledger):
    require(set(ledger) == {'snapshot', 'version', 'phase', 'checks', 'files'})
    require(type(ledger['version']) is int and ledger['version'] == 1)
    require(ledger['phase'] in ('report', 'migration'))
    require(ledger['snapshot'] == expected['snapshot'])
    require(ledger['files'].keys() <= expected['files'].keys())
    require(ledger['checks'].keys() <= expected['checks'].keys())
    failed, exempt = [], []
    for code, check in ledger['checks'].items():
        require(set(check) == {'result', 'evidence'})
        receipt(check['evidence'])
        verdict = check['result']
        require(verdict in ('pass', 'fail', 'na'))
        if verdict == 'na':
            require(ledger['phase'] == 'report' and code in {'E02', 'E04', 'E05', 'E06', 'E07', 'E08'})
            exempt.append(code)
        if verdict == 'fail':
            failed.append(code)
    missing = sorted(expected['checks'].keys() - ledger['checks'].keys())
    counts = Counter({s: 0 for s in STAGES})
    pending = {}
    for key, file in expected['files'].items():
        stage, remainder = coverage(file, ledger['files'].get(key, []))
        counts[stage] += 1
        if remainder:
            pending[key] = remainder
    incomplete = pending or missing or expected['incomplete_roots'] or not expected['files']
    status = 'blocked' if failed else 'incomplete' if incomplete else 'awaiting-report'
    return dict(status=status, snapshot=expected['snapshot'], phase=ledger['phase'],
                evidence='operator-attested', counts=counts, pending=pending,
                incomplete_roots=expected['incomplete_roots'], missing_checks=missing,
                failed_checks=sorted(failed), exempt=sorted(exempt))


def bind_report(result, ledger, report):
    """Only count claims backed by a matching local report, never print the evidence text."""
    # IDs identify assertions, not documents. One source can support distinct assertions.
    bindings = [(v['evidence'], f"{code}/{v['result']}") for code, v in ledger['checks'].items()]
    for key, parts in ledger['files'].items():
        for part in parts:
            target = f"{key}/{part['first']}-{part['last']}/"
            for field in ('read', 'meaning', 'reason', 'verification', 'manual_source'):
                if field in part:
                    suffix = '/' + part['decision'] if field == 'reason' else ''
                    bindings.append((part[field], target + field + suffix))
    required = dict(bindings)
    repeated = {k for k, n in Counter(k for k, _ in bindings).items() if n > 1}
    declared, seen, statements = set(), set(), {}
    if report is not None:
        require(report.suffix.lower() in {'.md', '.txt'} and not PRIVATE.search(report.name))
        data = read_bytes(report, 4 * 1024 * 1024)
        text = data.decode('utf-8-sig')
        require(text.splitlines()[:1] == ['snapshot ' + result['snapshot']])
        for line in text.splitlines():
            match = re.fullmatch(r'\[([A-Z]{1,6}[1-9][0-9]{0,8})\] +(.+)', line)
            if match:
                code, content = match.groups()
                require(code not in declared)
                declared.add(code)
                pieces = [x.strip() for x in content.split('|', 2)]
                if len(pieces) != 3 or pieces[0] != required.get(code):
                    continue
                _, source, fact = pieces
                normalized = ' '.join(fact.casefold().split())
                if not source or len(re.findall(r'\w', normalized)) < 4:
                    continue
                if normalized in statements:
                    repeated.update([code, statements[normalized]])
                statements[normalized] = code
                seen.add(code)
        result['report_sha256'] = hashlib.sha256(data).hexdigest()
    result['unlinked_receipts'] = sorted(required.keys() - seen)
    result['duplicate_receipts'] = sorted(repeated)
    result['semantic_review'] = 'independent-verification-required'
    if result['status'] == 'awaiting-report':
        missing = report is None or required.keys() - seen or repeated
        result['status'] = 'incomplete' if missing else 'structure-complete'
    return result


def next_action(result):
    status = result['status']
    if status == 'contract-only':
        return 'inventory'
    if result.get('incomplete_roots'):
        return 'resolve-roots'
    if status == 'blocked':
        return 'resolve-failures'
    queue = result.get('queue', {})
    if queue.get('pending_ranges'):
        if set(queue['actions']) <= {'confirm', 'unavailable'} and not result.get('missing_checks'):
            return 'check-decision-and-access'
        return 'review-content'
    if status == 'plan' or result.get('pending') or result.get('missing_checks'):
        return 'review-content'
    if status == 'structure-complete':
        return 'verify-independently'
    return 'check-report-and-scope'


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--inventory', type=Path)
    parser.add_argument('--ledger', type=Path)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--batch-size', type=int, help='Compact review page, 1 to 500 pending intervals')
    parser.add_argument('--offset', type=int, default=0)
    parser.add_argument('--revision', help='Page fingerprint required for nonzero offsets')
    args = parser.parse_args()
    try:
        require(not args.report or args.ledger)
        require(args.batch_size is None or args.inventory)
        require(args.batch_size is not None or not (args.offset or args.revision))
        ledger = None
        if args.inventory:
            jobs = load(args.inventory)
            expected = plan(jobs)
        if args.ledger:
            require(args.inventory)
            ledger = load(args.ledger)
            result = bind_report(_assess(expected, ledger), ledger, args.report)
        elif args.inventory:
            result = dict(status='plan', **expected)
        else:
            result = dict(status='contract-only', checks=contract())
        if args.batch_size is not None:
            result['queue'] = worklist(jobs, expected, result, ledger, args.batch_size,
                                       args.offset, args.revision)
            for name in ('files', 'sections', 'pending', 'checks'):
                result.pop(name, None)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
        print(json.dumps({'status': 'invalid', 'reason': 'check contract, scope, snapshot and receipts'}))
        return 2
    result.update(next_action=next_action(result), write_authorized=False,
                  semantic_review='independent-verification-required')
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] in {'plan', 'contract-only', 'structure-complete'} else 1


if __name__ == '__main__':
    raise SystemExit(main())
