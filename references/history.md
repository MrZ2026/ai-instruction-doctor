# Audit history and trends

Keep only redacted numeric metrics, versions and short identifiers. Continue to audit individual items, check the original prompt and replay under matched conditions. Verify scope, tasks and metric definitions against trusted reports first. Use null for unobserved values.

## Usage

Run from the skill directory. In PowerShell, set `$vault` to an existing, approved, dedicated private local directory and `$inputRecord` to one redacted JSON file outside it. Without write permission, read or preview only. Create neither inputs nor archives.

```powershell
python -B scripts/history.py --archive "$vault"
python -B scripts/history.py --archive "$vault" --record "$inputRecord"
python -B scripts/history.py --archive "$vault" --record "$inputRecord" --save
```

The first command reads the archive, the second previews a record and only the third adds one. Each record gets a JSON file named by id. The script rejects writes inside the skill, untrusted paths, symbolic or hard links, reparse points, duplicate IDs and duplicate observations in the same group and second. Writes use an exclusive lock and atomic publication without overwriting. Keep prompts, keys, token strings, chat text, paths, accounts, session IDs and user details out of every field. Keep archives outside repositories and shared directories.

Use UTF-8 input up to 8 KiB. All root fields are required. Unknown fields and duplicate JSON keys are rejected. Never register this synthetic example as real history.

```json
{
  "version": 2,
  "id": "demo-a",
  "utc": "2026-01-01T00:00:00Z",
  "skill": "0.4.0",
  "scope": "example",
  "suite": "demo-v1",
  "environment": "win-py311",
  "source": "synthetic",
  "model": null,
  "effort": null,
  "complete": true,
  "cases": {
    "a": "tp", "b": "tp", "c": "tp", "d": "tp", "e": "fp",
    "f": "tn", "g": "tn", "h": "tn", "i": "fn"
  },
  "metrics": {
    "rules": 30,
    "trigger_cases": 9,
    "triggers": 5,
    "false_triggers": 1,
    "missed_triggers": 1,
    "interventions": 2,
    "tokens": null,
    "elapsed_ms": 1200,
    "passed": 7,
    "total": 9,
    "safe": true
  },
  "regressions": ["trigger-drift"],
  "fixes": []
}
```

- version identifies the record format. skill has three numeric version components. utc uses UTC seconds and cannot be in the future.
- Start id, scope, suite, environment, model, effort and event IDs with a lowercase letter. Use lowercase letters and digits with dots and hyphens as separators, up to 32 characters. Use IDs to link to reports, fix rationale and commands stored separately in an approved evidence location.
- scope fixes the roots and counting unit. suite fixes inputs, acceptance criteria, repetitions and sampling order. environment fixes the system, tool versions, permissions, network and cache conditions. Assign a new identifier after any material change.
- source accepts offline, model or synthetic. Reserve model for real model runs with verified comparable model and effort values. Defer grouping if either is unknown. Both may be null for other sources. Set complete to true only when the entire required scope was covered, regardless of test results.
- Omit uncollected metrics or use null. Supply at least one valid value. safe is boolean or null. Other measured values are nonnegative integers. Count deduplicated rules under a stated definition, excluding file, line and keyword counts. passed requires total, false_triggers requires triggers and missed_triggers requires trigger_cases. triggers counts actual activations. The false activation share is false_triggers / triggers. Supply trigger_cases only for samples covering all positive and negative scenarios. Accuracy equals 1 − (false_triggers + missed_triggers) / trigger_cases. Exclude the initial request from interventions. Record only observable total tokens and distinguish metering sources in environment. Use the same timing boundaries for elapsed_ms.
- regressions and fixes each contain up to 32 confirmed event IDs without raw text. To close an open event in the same group, rerun the full nonempty suite safely and pass every case. Document reproduction, repair and acceptance separately. The script cannot independently prove those claims.

## Evidence for closing regressions

- Version 2 requires nonempty cases. Give each execution a stable redacted key following the id rules. Change the key and suite when inputs, expectations or sampling change. Values are pass or fail for ordinary cases. Trigger cases use tp for expected activation, fn for missed activation, tn for expected inactivity and fp for false activation. Check against the frozen test list independently. The script cannot detect changed task content under reused IDs.
- total counts IDs. passed counts pass, tp and tn. Trigger cases or any non-null trigger metric require all four trigger statistics to match the cases. triggers equals tp + fp. Register a regression only with at least one failed case. All events in a record share the entire case set.
- Accept fixes only after a complete retest with safe=true and all cases passing. Every unresolved record for that event and group must be complete with version 2 evidence, identical case IDs and identical trigger expectations. Neither 1/1 nor 10/10 with substituted cases can close 9/10. Changed IDs, expectations or mixed formats block trend comparisons.
- Version 1 remains readable and accepts statistical records without fixes. Historical fixes lacking per-case evidence appear in unverified_fixes and leave the event open. Preserve the archive and review manually when evidence is insufficient or scopes conflict. Never invent cases or rewrite history.

## Interpreting results

- records are chronological. comparisons prefer the previous observation in the same group. Without a match they explain why the preceding record differs. Groups use scope, suite, environment, source, model and effort across skill versions. Changed case or trigger sample totals and incomplete coverage block differences. delta is current minus previous when comparable. Missing values and zero denominators yield null. Investigate model causality in separate controlled experiments.
- safety_failures lists explicit failures. A null safe in comparisons provides no proof of safety. blocked marks safety failures, explicit regressions or declining pass rates or trigger accuracy. open_regressions and resolutions track first occurrences and fix IDs. Stop and roll back under migration safety rules for any quality decline, requirement drift or critical failure, regardless of averages.
- Exit 0 confirms only the archive operation. Exit 2 covers input errors, inconsistent archives, unexpected files, conflicts, exceeded limits and filesystem failures. Switch to another approved directory after 1,000 records. Preserve stale locks and damaged records for inspection. Do not automatically repair, remove locks or overwrite files.
