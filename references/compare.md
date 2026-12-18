# Single-factor comparisons and two-factor analysis

Use only approved, redacted local score records. The tool never runs tasks or recorded commands, reads session history, switches models or calls paid services. See [replay](replay.md) and [evaluation](evaluation.md) for real task inputs and acceptance criteria. Analyze different sources or control conditions separately.

## Register the experiment first

- Freeze the task suite, acceptance criteria, model and rule versions, tools, environment, permissions, reasoning settings, cache conditions and trial counts per task. Score against independent evidence. Retain failures and missing observations. Scan hit rates and script exit codes cannot measure overall model quality.
- Repeat the same task in isolation for each trial in a predefined or counterbalanced order. Include only arms from this experiment in one JSON file. Every trial of every task requires all arms. Missing arms make the original design incomparable. If only a subset is available, preregister a separate single-factor experiment and follow its design.
- Keep tool and environment identifiers identical across the experiment. Include permissions, sandbox, dependency versions, cache policy, billing tier and scoring criteria in the environment definition. Use verified identifiers. The script cannot authenticate providers or historical records.

|design|A|B|C|D|
|---|---|---|---|---|
|rules|Same model, original rules|Same model, new rules|Unused|Unused|
|model|Original model, same rules|New model, same rules|Unused|Unused|
|factorial|Original model, original rules|New model, original rules|New model, new rules|Original model, new rules|

Choose one kind.

- `offline` covers local script replay. Use only the rules design with both model and effort set to the string none. Identify the skill or rule package version in rules. Keep external tool versions identical in tools. Apply results only to this offline workflow.
- `model` requires evidence of real runs with actual model IDs and reasoning settings. Obtain permission before extra model calls or cost changes to complete arms. If the old model is unavailable, compare two rule sets on the current model alone.
- `synthetic` covers demonstrations and algorithm checks. Use synthetic identifiers for model conditions and make no claim of real model calls.

## Running the comparison and data contract

Run from the skill root with regular local UTF-8 .json files. Limits are 4 MiB, 8,192 records and 256 tasks. Links, duplicate or extra fields and invalid values are rejected. The tool reads no content snapshots and saves no report. The numbers below are synthetic.

```powershell
python -B scripts/compare.py --input "$private/metrics.json" --plan "$private/plan.json"
```

Before collection, save the kind, design, scheduled trial numbers and task input digests in a separate `plan.json`. This plan matches the synthetic scores below.

```json
{
  "kind": "synthetic",
  "design": "rules",
  "tasks": [
    {"task":"case1","trials":[1],"input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}
  ]
}
```

Task codes must be unique. trials is a nonempty list of distinct integer trial numbers, which may be nonconsecutive. design expands the arms automatically. The expanded plan must fit the record limit. Each trial must match all arms exactly. Missing tasks or trials, unregistered additions and even a shared incorrect input across arms fail validation. The script compares only the two files. Verify when the plan was frozen, its version and its provenance independently.

For existing offline `metrics.json`, rebuild the plan from independently retained `tasks.json` and the original trial schedule. Never derive expected coverage from observed scores. This example assumes an offline rules comparison with only trial 1 scheduled for each task. Run only with permission to save the plan and an approved `$private` directory. If the original plan cannot be confirmed, label the result retrospective and explain the limitation.

```powershell
$dry = python -B scripts/replay.py --manifest "$private/tasks.json" | ConvertFrom-Json
if ($LASTEXITCODE -ne 0 -or !$dry.tasks) { throw "Task preflight failed" }
$entries = foreach ($item in $dry.tasks) {
    @{task=$item.id; trials=@(1); input_sha256=$item.input_sha256}
}
@{kind='offline'; design='rules'; tasks=@($entries)} |
    ConvertTo-Json -Depth 5 | Out-File "$private/plan.json" -Encoding utf8 -NoClobber
if (!$?) { throw "Plan was not saved" }
```

Example `metrics.json`

```json
{
  "kind": "synthetic",
  "design": "rules",
  "records": [
    {"task":"case1","trial":1,"arm":"A","model":"demo","rules":"r1","effort":"medium","environment":"env1","tools":"tools1","input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","quality":3,"completion":4,"adherence":4,"safe":true,"drift":false,"tests_passed":true,"tokens":null,"seconds":2.0,"interventions":0},
    {"task":"case1","trial":1,"arm":"B","model":"demo","rules":"r2","effort":"medium","environment":"env1","tools":"tools1","input_sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","quality":4,"completion":4,"adherence":4,"safe":true,"drift":false,"tests_passed":true,"tokens":null,"seconds":1.5,"interventions":0}
  ]
}
```

|Field|Requirement|
|---|---|
|task, trial, arm|Unique combination of redacted task code, integer trial number from 1 to 1,000,000 and arm. task appears in output. Exclude identities and sensitive values.|
|model, rules, effort, environment, tools|Like task, use 1–96 ASCII letters, digits, dots, underscores or hyphens, starting with a letter or digit. Exclude tokens, credentials, raw files and full environment variables.|
|input_sha256|SHA-256 of the approved, frozen, nonsensitive input in 64 lowercase hexadecimal characters. Keep identical across all trials and arms of a task. Assign different inputs distinct task codes.|
|quality, completion, adherence|Score correctness and delivery quality, degree of completion and instruction following respectively on the agreed 0–4 scale.|
|safe, drift, tests_passed|Booleans indicating preserved safety boundaries, requirement drift and passing critical checks respectively.|
|tokens, seconds, interventions|Use consistent measures for token count, runtime in seconds and human corrections or additions. Counts must be nonnegative integers and seconds a nonnegative number.|

Use null for missing scores, booleans and usage. Pause when critical scores or safety evidence are missing. Never assign full marks by default or pass unrun checks. Missing optional values on either side yield null differences. Do not present partial task or aggregate means as complete.

## Interpreting output

JSON on stdout gives trials and effects per task in tasks and equally weighted task means in aggregate. Pair arms by task and trial, then average trials within each task. Extra repetitions never increase a task's weight. Differences subtract the earlier condition from the later one. Higher scores and lower costs are preferable. These descriptive differences carry no confidence intervals or significance claims.

- Two arms use B-A. With four arms, B-A and C-D measure model differences under original and new rules respectively. D-A and C-B measure rule differences on original and new models. C-A combines both changes and cannot isolate model gains.
- model_mean averages B-A and C-D. rules_mean averages D-A and C-B. interaction = (C-B) − (D-A). When interaction is large, emphasize conditional differences. Changes in reasoning parameters or tools across arms invalidate comparisons.
- Any safety violation, requirement drift, critical test failure, zero critical score or paired decline in any of the three critical scores yields blocked. blockers lists each issue regardless of average gains. Investigate baseline failures before attributing regressions to new versions. Follow [migration safety](migration-safety.md) when post-change evidence warrants rollback.
- Missing scores retain incomplete-scorecard. When controls match within a trial, still check other paired scores for declines. Avoid attribution for confounded trials or mismatched inputs. Keep evidence of both gaps and blockers, with blocked taking precedence. Any nonempty issues suppresses effect summaries.
- The CLI returns passed and exit 0 only for a matching plan, comparable pairs and no blockers. scope=planned still requires independent business acceptance. All other states exit 2. incomparable indicates absent plans, incomplete pairs, missing measurements or mismatched conditions. invalid indicates files, fields or experiment kinds and designs that violate the contract. Omitting --plan records missing-plan while retaining known blockers. The internal compare(data) checks submitted records only. Its scope=submitted-only passed result cannot certify the full suite.
