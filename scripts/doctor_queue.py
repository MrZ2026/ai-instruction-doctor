"""Compact, evidence-aware pages. Group reading only, never inherit a decision."""
from collections import Counter, defaultdict
from doctor_state import digest

PRIORITY = ('permission-rule-candidate', 'automation-candidate', 'hook-or-automation-candidate',
            'configuration-candidate', 'instruction', 'skill', 'prompt-candidate')
STAGES = ('discovered', 'read', 'understood', 'diagnosed', 'verified')


def effective(part, invalid):
    if not part or part.get('read') is None:
        return 'discovered', 'read'
    if invalid.intersection(part.get(k) for k in ('read', 'manual_source')):
        return 'discovered', 'repair-read'
    for field, stage in [('meaning', 'read'), ('reason', 'understood')]:
        if not part.get(field) or part[field] in invalid:
            return stage, 'supply-' + field
    decision = part['decision']
    if decision in ('confirm', 'unavailable'):
        return 'diagnosed', decision
    if not part.get('verification') or part['verification'] in invalid:
        return 'diagnosed', 'verify'
    return 'verified', None


def segments(parts, end):
    cursor = 1
    for part in parts:
        if cursor < part['first']:
            yield cursor, part['first'] - 1, None
        yield part['first'], part['last'], part
        cursor = part['last'] + 1
    if cursor <= end:
        yield cursor, end, None


def worklist(jobs, plan, result, ledger, limit, offset=0, revision=None):
    """Input is already validated by plan/assess/bind_report."""
    invalid = set(result.get('duplicate_receipts', ())) | set(result.get('unlinked_receipts', ()))
    stamp = digest([plan['snapshot'], ledger, result.get('report_sha256'), sorted(invalid)])
    if offset < 0 or not 1 <= limit <= 500 or (offset or revision) and revision != stamp:
        raise ValueError('stale or invalid page')
    roots = {i: dict(files=0, document_lines=0, manual_items=0, empty_items=0,
                     lines=Counter(), file_stages=Counter(), pending_ranges=0)
             for i in range(1, len(jobs) + 1)}
    by_group = defaultdict(list)
    priorities = {}
    actions = Counter()
    for key, info in plan['files'].items():
        root, index = info['root'], info['row']
        row = jobs[root-1]['files'][index-1]
        metrics = roots[root]
        metrics['files'] += 1
        lines = info['lines']
        if lines is None:
            metrics['manual_items'] += 1
        elif not lines:
            metrics['empty_items'] += 1
        else:
            metrics['document_lines'] += lines
        kind = row.get('kind', '')
        weight = PRIORITY.index(kind) if kind in PRIORITY else len(PRIORITY)
        worst = len(STAGES) - 1
        parts = ledger['files'].get(key, ()) if ledger else ()
        for a, b, part in segments(parts, max(lines or 0, 1)):
            stage, action = effective(part, invalid)
            worst = min(worst, STAGES.index(stage))
            if lines:
                metrics['lines'][stage] += b - a + 1
            if not action:
                continue
            actions[action] += 1
            metrics['pending_ranges'] += 1
            # Metadata, issues and context-specific verdicts require individual work.
            groupable = lines and not row.get('issue') and action in ('read', 'supply-meaning')
            identity = row['sha256'] if groupable else key
            group = (identity, kind, lines, a, b, stage, action)
            priority = (action in ('confirm', 'unavailable'), row.get('loading') != 'loaded-confirmed',
                        weight, root, index, a)
            priorities[group] = min(priorities.get(group, priority), priority)
            by_group[group].append(dict(file=key, root=root, row=index))
        metrics['file_stages'][STAGES[worst]] += 1

    def local_priority(member):
        row = jobs[member['root']-1]['files'][member['row']-1]
        return row.get('loading') != 'loaded-confirmed'

    total = sum(actions.values())
    if offset > total:
        raise ValueError('page exceeds queue')
    items = []
    position = 0
    for group in sorted(by_group, key=priorities.get):
        members = by_group[group]
        start = max(0, offset - position)
        end = min(len(members), offset + limit - position)
        if start < end:
            _, _, _, first, last, stage, action = group
            items.append(dict(group=digest(group), first=first, last=last, stage=stage,
                              action=action, copies=len(members), members=sorted(members, key=local_priority)[start:end]))
        position += len(members)
        if position >= offset + limit:
            break
    return dict(revision=stamp, roots=roots, actions=actions, pending_ranges=total,
                reading_groups=len(by_group), items=items, offset=offset,
                next_offset=offset + limit if offset + limit < total else None,
                invalid_receipt_count=len(invalid), evidence_scope='linked-structure-only')
