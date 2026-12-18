"""Prioritize redacted rule assessments. No rule execution or edits."""
import argparse
import json
import re

from compare import load

IMPACT = ('high', 'medium', 'low', 'unknown')


def check(condition):
    if not condition:
        raise ValueError('invalid assessment')


def priority(data):
    check(isinstance(data, list) and 1 <= len(data) <= 4096)
    seen = set()
    result = {'protected': [], 'pending': [], 'candidates': []}
    for row in data:
        check(isinstance(row, dict) and set(row) == {'id', 'impact', 'value', 'disputed'})
        key = row['id']
        check(isinstance(key, str) and re.fullmatch('R[1-9][0-9]{0,7}', key) and key not in seen)
        seen.add(key)
        check(row['impact'] in IMPACT and type(row['disputed']) is bool)
        check(row['value'] in ('protected', 'unknown', 'contextual', 'low'))
        if row['value'] == 'protected':
            result['protected'].append(key)
        elif row['value'] == 'unknown' or row['impact'] == 'unknown':
            result['pending'].append(key)
        else:
            single = row['impact'] == 'high' or row['disputed']
            result['candidates'].append(dict(id=key, impact=row['impact'],
                                             experiment='single' if single else 'same-class'))
    result['candidates'].sort(key=lambda item: IMPACT.index(item['impact']))
    return result


def removal_delta(before, after, target):
    """One fingerprint per logical rule in the entire frozen scope."""
    for snapshot in (before, after):
        check(isinstance(snapshot, dict) and len(snapshot) <= 4096)
        for key, digest in snapshot.items():
            check(isinstance(key, str) and re.fullmatch('R[1-9][0-9]{0,7}', key))
            check(isinstance(digest, str) and re.fullmatch('[a-f0-9]{64}', digest))
    check(target in before and target not in after)
    check(after == {k: v for k, v in before.items() if k != target})


def assess(data):
    check(isinstance(data, dict) and 'rules' in data)
    result = priority(data['rules'])
    if set(data) == {'rules'}:
        return result
    check(set(data) == {'rules', 'before', 'after', 'target'})
    check(set(data['before']) == {row['id'] for row in data['rules']})
    check(any(row['id'] == data['target'] for row in result['candidates']))
    removal_delta(data['before'], data['after'], data['target'])
    result['single_removal_only'] = data['target']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True)
    try:
        report = assess(load(parser.parse_args().input))
    except (ValueError, OSError, TypeError, RecursionError, RuntimeError, OverflowError):
        print('{"status":"invalid"}')
        return 2
    print(json.dumps(report))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
