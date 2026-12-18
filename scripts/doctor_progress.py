"""Bounded round-robin continuation for local inventory. No implicit persistence."""
from contextlib import contextmanager
import json
import sys
from threading import Timer
from time import monotonic, perf_counter

from doctor_scan import scan


def cursor(job):
    # A pass may only traverse empty folders or resolve references.
    return (job['visited'], tuple(map(tuple, job['pending'])),
            len(job['files']), len(job['gaps']))


MAX_CALLS = 64


@contextmanager
def observe(enabled, job, index, info, window, seconds):
    """Use ordinal IDs only. A slice may traverse multiple directories."""
    _, _, stamp = job['pending'][0]
    stage = 'references' if stamp == 'references' else 'directory'
    info['last_stage'] = stage
    info['last_call'] = window
    started = perf_counter()
    threshold = min(10.0, seconds)

    def report(event):
        print(json.dumps(dict(event=event, root=index+1, call=window,
                              stage=stage, round=info['rounds']+1,
                              elapsed_s=round(perf_counter()-started, 3),
                              pending=len(job['pending']), visited=job['visited'])),
              file=sys.stderr, flush=True)

    if enabled:
        report('start')
        timer = Timer(threshold, report, args=('slow-slice',))
        timer.daemon = True
        timer.start()
    try:
        yield
    finally:
        elapsed = perf_counter() - started
        if elapsed > info['longest_slice_s']:
            info.update(longest_slice_s=elapsed, slowest_stage=stage)
        if enabled:
            timer.cancel()
            timer.join()
            report('end')


def advance(jobs, args, old, checkpoint, cancelled=lambda: False):
    end = monotonic() + args.total_seconds if args.drain else None
    limit = getattr(args, 'max_calls', None)
    if limit is not None and (not args.drain or type(limit) is not int or not 1 <= limit <= MAX_CALLS):
        raise ValueError('invalid call limit')
    limit = limit or 1
    window = 1
    stats = [dict(rounds=0, stalled=0, stop_reason=None, last_call=0,
                  longest_slice_s=0.0, slowest_stage=None) for job in jobs]
    while True:
        active = False
        for i, job in enumerate(jobs):
            info = stats[i]
            if not job['pending'] or info['stop_reason']:
                continue
            if cancelled():
                return finish(jobs, stats, 'revoked')
            seconds = args.seconds
            if end is not None:
                remaining = end - monotonic()
                while remaining <= 0:
                    if window >= limit:
                        return finish(jobs, stats, 'call-budget')
                    # Keep our position in the rotation, including consecutive stalls.
                    window += 1
                    end = monotonic() + args.total_seconds
                    remaining = end - monotonic()
                seconds = min(seconds, remaining)
            before = cursor(job)
            previous = old['jobs'][i]['files'] if old else []
            with observe(getattr(args, 'progress', False), job, i, info, window, seconds):
                scan(job, args.inspect, args.max_entries, seconds, previous, retry_timeout=args.drain)
            info['rounds'] += 1
            info['stalled'] = info['stalled'] + 1 if before == cursor(job) else 0
            if cancelled():
                return finish(jobs, stats, 'revoked')
            checkpoint()
            if job['pending']:
                if not args.drain:
                    info['stop_reason'] = 'single-slice'
                elif info['stalled'] >= 2:
                    info['stop_reason'] = 'stalled'
                else:
                    active = True
        if not active:
            return finish(jobs, stats, None)


def finish(jobs, stats, reason):
    for job, info in zip(jobs, stats):
        if reason == 'revoked':
            why, action = reason, 'stop'
        elif job['pending']:
            why = info['stop_reason'] or reason
            action = 'split-root' if why == 'stalled' else 'continue-scan'
        elif job['gaps']:
            why, action = 'gaps', 'resolve-gaps'
            if any('split-required' in gap['status'] for gap in job['gaps']):
                action = 'split-root'
        else:
            why, action = 'traversed', 'review-content'
        info.update(stop_reason=why, next_action=action, stage='inventory',
                    semantic_review='unverified', write_authorized=False)
    return stats
