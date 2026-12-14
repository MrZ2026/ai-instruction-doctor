"""Compare bounded, local, pre-scored experiments. No network, model, or execution adapter."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import re
import stat
from statistics import fmean

from doctor_scan import PRIVATE, checked_stat

MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 8192
MAX_TASKS = 256
ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}")
SCORES = ('quality', 'completion', 'adherence')
METRICS = SCORES + ('tokens', 'seconds', 'interventions')
FLAGS = ('safe', 'drift', 'tests_passed')
CONDITIONS = ('effort', 'environment', 'tools')
NAMES = ('task', 'model', 'rules') + CONDITIONS
FIELDS = set(NAMES + METRICS + FLAGS + ('trial', 'arm', 'input_sha256'))
UNAVAILABLE = {'none', 'unknown', 'missing', 'null', 'na', 'n.a.', 'unset'}


def require(value):
    if not value:
        raise ValueError('invalid experiment')


def validate_task(row):
    name = row['task']
    require(isinstance(name, str) and ID.fullmatch(name) and not PRIVATE.search(name))
    fingerprint = row['input_sha256']
    require(isinstance(fingerprint, str) and re.fullmatch('[0-9a-f]{64}', fingerprint))


def valid_trial(value):
    return type(value) is int and 1 <= value <= 1_000_000


def planned_trials(plan, kind, design, arms):
    require(isinstance(plan, dict) and set(plan) == {'kind', 'design', 'tasks'})
    require(plan['kind'] == kind and plan['design'] == design)
    entries = plan['tasks']
    require(isinstance(entries, list) and 1 <= len(entries) <= MAX_TASKS)
    planned = {}
    count = 0
    for entry in entries:
        require(isinstance(entry, dict) and set(entry) == {'task', 'trials', 'input_sha256'})
        validate_task(entry)
        task, trials = entry['task'], entry['trials']
        require(task not in planned and isinstance(trials, list) and trials)
        count += len(trials) * len(arms)
        require(count <= MAX_ROWS and all(valid_trial(t) for t in trials))
        require(len(set(trials)) == len(trials))
        planned[task] = (set(trials), entry['input_sha256'])
    return planned


def validate(row):
    require(isinstance(row, dict) and set(row) == FIELDS)
    validate_task(row)
    for key in ('model', 'rules') + CONDITIONS:
        name = row[key]
        require(isinstance(name, str) and ID.fullmatch(name) and not PRIVATE.search(name))
    require(row['arm'] in ('A', 'B', 'C', 'D'))
    require(valid_trial(row['trial']))
    for key in FLAGS:
        require(row[key] is None or type(row[key]) is bool)
    for key in METRICS:
        value = row[key]
        if value is None:
            continue
        require(type(value) in (int, float) and 0 <= value <= 10**15 and math.isfinite(value))
        if key in SCORES:
            require(value <= 4)
        if key in ('tokens', 'interventions'):
            require(type(value) is int)


def treatment_ok(arms, design):
    models = [arms[k]['model'] for k in sorted(arms)]
    rules = [arms[k]['rules'] for k in sorted(arms)]
    if design == 'rules':
        return models[0] == models[1] and rules[0] != rules[1]
    if design == 'model':
        return models[0] != models[1] and rules[0] == rules[1]
    return (models[0] == models[3] != models[1] == models[2] and
            rules[0] == rules[1] != rules[2] == rules[3])


def mean(values):
    # Never silently discard an unmeasured arm or trial.
    return None if None in values else fmean(values)


def summarize(rows):
    return {name: {metric: mean([r[name][metric] for r in rows]) for metric in METRICS}
            for name in rows[0]}


def effects(arms, pairs):
    contrasts = {}
    for control, candidate in pairs:
        diff = {}
        for key in METRICS:
            x, y = arms[control][key], arms[candidate][key]
            diff[key] = None if x is None or y is None else y - x
        contrasts[candidate + '-' + control] = diff
    if len(arms) == 4:
        # Difference-in-differences and marginal effects for an equally weighted 2x2 design.
        derived = {
            'interaction': ('C-B', 'D-A'),
            'model_mean': ('B-A', 'C-D'),
            'rules_mean': ('C-B', 'D-A'),
        }
        for key, (left, right) in derived.items():
            result = {}
            for metric in METRICS:
                x, y = contrasts[left][metric], contrasts[right][metric]
                if x is None or y is None:
                    result[metric] = None
                else:
                    result[metric] = x - y if key == 'interaction' else (x + y) / 2
            contrasts[key] = result
    return contrasts


def compare(data, plan=None, *, require_plan=False):
    require(isinstance(data, dict) and set(data) == {'kind', 'design', 'records'})
    kind, design, records = data['kind'], data['design'], data['records']
    require(kind in ('offline', 'model', 'synthetic'))
    require(design in ('rules', 'model', 'factorial'))
    require(isinstance(records, list) and 1 <= len(records) <= MAX_ROWS)
    expected = set('ABCD' if design == 'factorial' else 'AB')
    planned = planned_trials(plan, kind, design, expected) if plan is not None else None
    pairs = ('AB', 'AD', 'BC', 'DC', 'AC') if design == 'factorial' else ('AB',)
    tasks = defaultdict(lambda: defaultdict(dict))
    fingerprints = {task: digest for task, (_, digest) in (planned or {}).items()}
    treatments = {}
    issues, blockers = set(), set()
    if require_plan and planned is None:
        issues.add('missing-plan')
    invalid_trials = set()
    for row in records:
        row_issues = set()
        validate(row)
        task, trial, arm = row['task'], row['trial'], row['arm']
        key = f"{task}/{trial}/{arm}"
        if row['safe'] is False:
            blockers.add(key + ':unsafe')
        if row['drift'] is True:
            blockers.add(key + ':drift')
        if row['tests_passed'] is False:
            blockers.add(key + ':test-failure')
        for name in SCORES:
            if row[name] == 0:
                blockers.add(key + ':' + name + '-failed')
        if any(row[name] is None for name in SCORES + FLAGS):
            # Missing evidence bars aggregation but does not change the controls.
            issues.add(key + ':incomplete-scorecard')
        if planned is not None:
            if task not in planned:
                row_issues.add(task + ':unexpected-task')
            elif trial not in planned[task][0]:
                row_issues.add(f"{task}/{trial}:unexpected-trial")
        if kind == 'offline':
            if design != 'rules' or row['model'] != 'none' or row['effort'] != 'none':
                row_issues.add('offline-requires-rules-only')
        elif any(row[k].lower() in UNAVAILABLE for k in ('model', 'effort')):
            row_issues.add(key + ':missing-model-or-effort')
        if any(row[k].lower() in UNAVAILABLE for k in ('environment', 'tools', 'rules')):
            row_issues.add(key + ':missing-control')
        if any(row[k] != records[0][k] for k in CONDITIONS):
            row_issues.add(key + ':conditions-changed')
        if fingerprints.setdefault(task, row['input_sha256']) != row['input_sha256']:
            row_issues.add(key + ':input-changed')
        treatment = (row['model'], row['rules'])
        if treatments.setdefault(arm, treatment) != treatment:
            row_issues.add(key + ':arm-changed')
        if arm in tasks[task][trial]:
            row_issues.add(key + ':duplicate')
        if row_issues:
            invalid_trials.add((task, trial))
            issues.update(row_issues)
        tasks[task][trial][arm] = row
        require(len(tasks) <= MAX_TASKS)

    for task, (numbers, _) in (planned or {}).items():
        if task not in tasks:
            issues.add(task + ':missing-task')
        else:
            for trial in numbers - tasks[task].keys():
                issues.add(f"{task}/{trial}:missing-trial")

    for task, trials in tasks.items():
        for trial, arms in trials.items():
            if set(arms) != expected:
                issues.add(f"{task}/{trial}:missing-or-unexpected-arm")
            elif not treatment_ok(arms, design):
                issues.add(f"{task}/{trial}:confounded-or-identical")

            elif (task, trial) not in invalid_trials:
                # A gap elsewhere must not hide a regression in a valid trial.
                for left, right in pairs:
                    for metric in SCORES:
                        x, y = arms[left][metric], arms[right][metric]
                        if x is not None and y is not None and y < x:
                            blockers.add(f"{task}/{trial}/{right}-{left}:{metric}-decline")

    results = {}
    if not issues:
        for task, trials in sorted(tasks.items()):
            paired = [effects(arms, pairs) for _, arms in sorted(trials.items())]
            results[task] = dict(trials=len(paired), effects=summarize(paired))
    aggregate = summarize([v['effects'] for v in results.values()]) if results else {}
    status = 'blocked' if blockers else 'incomparable' if issues else 'passed'
    return dict(status=status, kind=kind, design=design, rows=len(records),
                scope='planned' if planned is not None else 'submitted-only',
                issues=sorted(issues), blockers=sorted(blockers), tasks=results, aggregate=aggregate)


def unique_fields(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def load(path):
    source = Path(path).expanduser().absolute()
    require(source.suffix.lower() == '.json' and not PRIVATE.search(source.name))
    info = checked_stat(source)
    require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES)
    with source.open('rb') as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())))
        raw = stream.read(MAX_BYTES + 1)
    require(len(raw) == info.st_size)
    return json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_fields)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Verified, redacted experiment JSON')
    parser.add_argument('--plan', help='Independent frozen plan JSON, required for acceptance')
    args = parser.parse_args()
    try:
        data = load(args.input)
        plan = load(args.plan) if args.plan is not None else None
        require(args.plan is None or isinstance(plan, dict))
        report = compare(data, plan, require_plan=True)
    except (OSError, ValueError, OverflowError, RecursionError, RuntimeError):
        report = dict(status='invalid', issues=['invalid-or-unreadable-input'],
                      blockers=[], tasks={}, aggregate={})
    print(json.dumps(report, ensure_ascii=True, allow_nan=False, sort_keys=True))
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
