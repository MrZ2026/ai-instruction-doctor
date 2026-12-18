# AI Instruction Doctor audit report template

Lead with conclusions, evidence limits, blockers and recommended actions. Omit irrelevant sections for smaller tasks. Full audits require item-level traceability. Use N/A for unobservable metrics and unknown for unsupported statuses. Redact all outputs and omit credentials and sensitive source text.

## 1. Overview

- Date, time zone, mode, authorized scope, read-only or execution phase and required confirmation conditions.
- Client, interface, version, provider, display name, model ID, alias or route, reasoning settings and service tier. Separate defaults, current session and server receipts.
- Working directory, project root, user and additional directories, tool versions and permissions. List inaccessible accounts, cloud resources and platforms.

## 2. Coverage and changes

| Root ID and directory | Scope and exclusions | Comparable baseline and time | Discovered / text reviewed / runtime verified | Unchecked, denied, linked, timed out or truncated | Status and resume scope |
| --- | --- | --- | --- | --- | --- |

Rate each stage per root as complete, partial or failed. Record reasons and evidence commands. Count name misses, unread items and unexecuted items separately. If checkpoint storage is authorized, provide location and recovery steps. Otherwise explain read-only continuation.

| Source ID | Added, changed, deleted, unchanged or unknown | Basis | Dependency or environment changes | Affected entries | Retests |
| --- | --- | --- | --- | --- | --- |

Avoid inferring changes on a first audit without a baseline. List overlaps and deduplication criteria. Never sum overlapping subsets or infer deletion from incomplete scans.

## 3. Rule sources and loading evidence

| ID and path | Type and version | Project, scope and priority | Modified | Loading status | Menu, reading and execution evidence | Dependencies and reference direction | Gaps |
| --- | --- | --- | --- | --- | --- | --- | --- |

Use only loaded-confirmed, found-candidate, not-loaded-confirmed, inaccessible or unknown. Identify manual reading, automatic loading or explicit invocation and cite attributable evidence locations. Limit conclusions to supported scope.

## 4. Findings, conflicts and official sources

| Source ID and line | Recommendation | Reason, actual need and boundaries to preserve | Evidence and strength | Risk, conflicting sides and resolution basis |
| --- | --- | --- | --- | --- |

Use only keep, shorten, rewrite, removal candidate, needs confirmation or unable to inspect. Keyword matches require individual diagnosis. Specify decisions the user needs to make.

| Official title and URL | Checked | Published or updated | Product and version | Material change or unknown | Direct support for recommendation |
| --- | --- | --- | --- | --- | --- |

Follow [impact checks](impact.md) to separate protected, unresolved and testable rules. Rank candidates by descending restriction, recording protective value, disputes, blocked examples and evidence. For applicable templates, include audience and assumptions, required tool rationale, mid-task instructions and fixed boundaries, resource limits and partial delivery, behavioral risks, failure examples and acceptance evidence. Distinguish hypotheses, reproduced failures and unverified claims.

## 5. Proposed diffs and batches

For single-rule ablation, record the rule ID, sole change, controls and comparison results or missing measurements. Separate verified results from remaining counts and totals, blockers and resume points.

For each proposal include a redacted before/after diff, scope, evidence strength, risk, authorization and stopping conditions. Identify the original version and distinguish proposed from applied changes. Provide copyable text for settings that cannot be edited directly.

| Batch | Category and target files | Baseline and acceptance criteria | Backup time, original path and recovery | Risk and verification | Authorization |
| --- | --- | --- | --- | --- | --- |

## 6. Baseline and regression tests

Fill in original results before editing. Label real history, controlled replay, synthetic cases and static inference. Fix inputs, model, reasoning, tools, permissions, working directory and external dependencies. List uncontrolled differences.

| Task and version | Original / candidate / installed | Quality and completion | Compliance, safety and business constraints | Explicit, automatic and false triggers | Intervention count | Token accounting and duration | Evidence, result and rollback |
| --- | --- | --- | --- | --- | --- | --- | --- |

Safety violations override aggregate scores. Mark skipped read-only regressions as not run. Performance gains require matched measurements.

## 7. Summary and user confirmation

- Count files, main entries, reviewed rules, candidate lines and coverage gaps separately. Reconcile by loading status and recommendation. Explain denominators, unresolved items and deduplication.
- List changed files, rule additions and removals, backups, recovery steps, evidence and effective scope. State explicitly if nothing changed.
- For rollbacks, include batch, cause, recovery evidence and residual risk. List outstanding work, human decisions and minimum follow-up scope.

## 8. Full acceptance reconciliation

- For each root give counts and denominators for discovery, reading, understanding, diagnosis and verification. List uncovered ranges, inaccessible items, resume points, snapshot, scope and current authority.
- For every original prompt acceptance ID, list applicability, actual judgment and evidence. Provide individual receipt rows per audit coverage guidance, with basis and review results. Separate structural checks from substantive acceptance.
- For replay, include sample provenance, redaction, input fingerprints, groups and controls. Separate comparison limitations from known regressions. Record rollbacks or pauses. State historical measurement methods and missing data. Obtain separate authorization before saving archives.
