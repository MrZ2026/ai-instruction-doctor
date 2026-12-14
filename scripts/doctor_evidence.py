"""Join explicitly supplied, redacted observations. No log or credential discovery."""
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import stat

from doctor_scan import checked_stat

EVENTS = {'menu', 'manual-read', 'injected', 'executed', 'disabled'}
LIMIT = 2_000_000


def attach(results, path=None, session=None):
    index = {}
    for job in results:
        for row in job['files']:
            row['loading'] = 'found-candidate'
            row['observations'] = []
            index[(Path(job['root']), row['path'])] = row
    if path:
        source = Path(path).expanduser().absolute()
        info = checked_stat(source)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            raise ValueError('invalid evidence file')
        with source.open('rb') as stream:
            data = stream.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError('evidence too large')
        for line in data.splitlines():
            event = json.loads(line)
            if set(event) != {'root', 'path', 'session', 'event', 'sha256', 'utc', 'id'}:
                raise ValueError('invalid evidence fields')
            if not all(isinstance(v, str) for v in event.values()):
                raise ValueError('invalid evidence types')
            row = index.get((Path(event['root']), event['path']))
            when = datetime.fromisoformat(event['utc'].replace('Z', '+00:00'))
            if (not row or not row.get('sha256') or event['sha256'] != row['sha256']
                    or event['session'] != session or event['event'] not in EVENTS
                    or not re.fullmatch(r'[0-9]{1,10}', event['id'])
                    or when.tzinfo is None or when > datetime.now(timezone.utc)):
                raise ValueError('unmatched observation')
            row['observations'].append({'id': event['id'], 'event': event['event'],
                                        'utc': when.astimezone(timezone.utc).isoformat()})
    for job in results:
        for row in job['files']:
            seen = {o['event'] for o in row['observations']}
            if seen & {'manual-read', 'injected', 'executed'}:
                row['loading'] = 'unknown' if 'disabled' in seen else 'loaded-confirmed'
            elif 'disabled' in seen:
                row['loading'] = 'not-loaded-confirmed'
        job['summary'] = {
            'files': len(job['files']),
            'by_kind': dict(Counter(r['kind'] for r in job['files'])),
            'loading': dict(Counter(r['loading'] for r in job['files'])),
            'gaps': len(job['gaps']),
            'references': sum(len(r.get('refs', [])) for r in job['files']),
            'inspected': sum('sha256' in r for r in job['files']),
            'evidence_source': 'user-supplied' if path else 'discovery-only',
        }
