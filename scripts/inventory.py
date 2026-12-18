"""Read-only discovery by default. Optional explicit state never stores file bodies."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path

from doctor_scan import classify, fresh, scan
from doctor_evidence import attach
from doctor_progress import MAX_CALLS, advance
from doctor_state import changes, digest, exclusive, read_state, state_path, write_state


def scan_root(root: Path) -> list[dict]:
    """Metadata-only convenience API. Report gaps instead of returning false emptiness."""
    job = scan(fresh(Path(os.path.abspath(root))), False, 100000, 30)
    issues = [dict(kind='scan-gap', **gap) for gap in job['gaps']]
    if job['pending']:
        issues.append(dict(kind='scan-gap', path='.', status='paused'))
    return job['files'] + issues


def roots_for(args):
    roots = [Path(p).expanduser() for p in (args.root or ['.']) + args.extra_root]
    if args.include_user_configs:
        roots.extend(Path.home() / name for name in
                     ('.codex', '.agents', '.claude', '.gemini', '.cursor'))
    # Keep logical paths; resolving before checking reparse points would follow junctions.
    return list(dict.fromkeys(Path(os.path.abspath(p)) for p in roots))


def audit(args):
    roots = roots_for(args)
    if len(roots) > 64:
        raise ValueError('too many roots')
    state = state_path(args.resume or args.state, roots) if args.resume or args.state else None
    reference = state_path(args.compare, roots) if args.compare else None
    if reference and state == reference:
        raise ValueError('use a different output path')
    with exclusive(state):
        if args.state and os.path.lexists(state):
            raise ValueError('state already exists')
        old = read_state(reference, roots, args.inspect) if reference else None
        if old and any(j['status'] != 'complete' for j in old['jobs']):
            raise ValueError('baseline is not complete')
        baseline = digest(old) if old else None
        if args.resume:
            saved = read_state(state, roots, args.inspect)
            jobs = saved['jobs']
            if saved['baseline'] != baseline or not any(j['pending'] for j in jobs):
                raise ValueError('resume requires the original comparison and a paused state')
        else:
            jobs = [fresh(root) for root in roots]
        def checkpoint():
            if state and not args.evidence:
                write_state(state, jobs, args.inspect, baseline)

        progress = advance(jobs, args, old, checkpoint)
        results = []
        for i, job in enumerate(jobs):
            public = {k: v for k, v in job.items() if k != 'pending'}
            public.update(progress[i])
            public['files'] = [row.copy() for row in job['files']]
            public['reported_utc'] = datetime.now(timezone.utc).isoformat()
            public['inventory_version'] = '0.4.0'
            public['inspect'] = args.inspect
            public['pending_count'] = len(job['pending'])
            if old:
                public['changes'] = changes(old['jobs'][i], job)
            results.append(public)
        attach(results, args.evidence, args.session)
        if state and args.evidence:
            write_state(state, jobs, args.inspect, baseline)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', action='append', default=[])
    parser.add_argument('--extra-root', action='append', default=[])
    parser.add_argument('--include-user-configs', action='store_true')
    parser.add_argument('--format', choices=('json', 'text'), default='text')
    parser.add_argument('--inspect', action='store_true', help='Hash rule documents and inspect local links.')
    parser.add_argument('--max-entries', type=int, default=100000, help='Processing budget per root per slice.')
    parser.add_argument('--seconds', type=float, default=30, help='Soft time budget per root.')
    parser.add_argument('--drain', action='store_true', help='Continue slices in memory until idle or bounded.')
    parser.add_argument('--total-seconds', type=float, help='Soft call limit for --drain (default 120).')
    parser.add_argument('--max-calls', type=int,
                        help=f'In-memory --drain windows, 1 to {MAX_CALLS} (default 1).')
    parser.add_argument('--progress', action='store_true',
                        help='Emit path-free slice events and slow warnings on stderr.')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--state', help='Create a new private .json checkpoint outside the roots.')
    group.add_argument('--resume', help='Continue a trusted local checkpoint in place.')
    parser.add_argument('--compare', help='Compare with a complete checkpoint of the same scope.')
    parser.add_argument('--evidence', help='Join verified local observations from a private JSONL file.')
    parser.add_argument('--session', help='Expected non-secret run label for --evidence.')
    args = parser.parse_args()
    if args.max_calls is not None and (not args.drain or not 1 <= args.max_calls <= MAX_CALLS):
        parser.error(f'--max-calls requires --drain and 1 to {MAX_CALLS} windows')
    if args.total_seconds is not None and (not args.drain or not 0 < args.total_seconds <= 3600):
        parser.error('total budget requires --drain and 0 < seconds <= 3600')
    if args.total_seconds is None:
        args.total_seconds = 120
    if bool(args.evidence) != bool(args.session) or (args.evidence and not args.inspect):
        parser.error('evidence requires --session and --inspect')
    if not 1 <= args.max_entries <= 1000000 or not 0 < args.seconds <= 3600:
        parser.error('invalid scan budget')
    try:
        results = audit(args)
    except FileExistsError:
        parser.error('state locked or already exists')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
        parser.error('state unavailable, invalid or inconsistent; verify roots, flags, paths and limits')
    if args.format == 'json':
        print(json.dumps(results, ensure_ascii=True, indent=2))
    else:
        for job in results:
            print(f"{job['status']} {job['root']} | visited={job['visited']} "
                  f"excluded={job['excluded']} pending={job['pending_count']} rounds={job['rounds']} next={job['next_action']} reason={job['stop_reason']}")
            for row in job['files']:
                print(f"  [{row['kind']} {row['loading']}] {row['path']} ({row['size_bytes']} bytes; {row['modified_utc']})")
            for row in job['gaps']:
                print(f"  [{row['status']}] {row['path']}")
            if 'changes' in job:
                print(json.dumps(job['changes'], ensure_ascii=True))
        print('Discovery does not prove runtime loading. Use --format json for evidence and dependencies.')
    return 0 if all(j['status'] == 'complete' for j in results) else 2


if __name__ == '__main__':
    raise SystemExit(main())
