# AI Instruction Doctor

## Did you accidentally teach your new model to act like your old one?

Your old model kept going off track, so you added a line to `AGENTS.md`:

> Stop after every step and ask me before continuing.

Now your new model stops halfway through a task to ask, *“Should I keep going?”* The model changed. The workaround stayed.

Old workarounds can hide in `AGENTS.md`, your skills’ `SKILL.md` files, saved instructions, memory and settings. They can waste tokens, interrupt work and limit what your new model can do.

**AI Instruction Doctor** audits the rules your assistant can access and shows you exactly what to change. Replace “ask after every step” with “ask before publishing.” Review the diff first. Nothing changes without your approval.

[**Download v0.7.0**](https://github.com/MrZ2026/ai-instruction-doctor/releases/download/v0.7.0/ai-instruction-doctor-v0.7.0.zip) · [Install](#install) · [Release notes](https://github.com/MrZ2026/ai-instruction-doctor/releases/tag/v0.7.0) · [MIT](LICENSE)

## Try a read-only audit

```text
Use $ai-instruction-doctor to review this project's rules and skills.
Find the three rules most likely to cause repeated work or premature stops.
Show the source lines, explain what each rule protects and propose a diff.
Leave uncertain rules in place. Report in chat only. Do not change files.
```

## What should stay and what can change?

| Current rule | A more useful instruction | Keep this safeguard |
|---|---|---|
| Read every guide before every change | Read the database guide for schema changes. Check facts and references for copy edits. | Preserve interface and data checks. |
| Ask after every research step | Continue authorized work and record evidence by section. | Pause for requested checkpoints, payments and publication. |
| Always run every test | Choose tests based on the affected behavior. | Keep mandatory project gates and critical regression tests. |

The audit distinguishes a file found on disk from a rule actually loaded. It checks conflicts across project instructions, skill references, prompts, hooks, MCP settings and automations. For model migrations, it checks compatibility by client and API before recommending any change.

**Read-only by default.** Review a proposed diff first. After explicit approval, back up originals, change one category at a time, validate the outcome and roll back a failing batch. Treat reviewed material as data. Never publish private inventories, credentials or conversation logs.

## What changed in a small before-and-after test?

Three paired tasks completed under both rule sets. With the revised rules, the runs used **17.87% fewer total tokens including cache hits** and took **9.03% less time** in aggregate.

| Metric | Before | After | Change |
|---|---:|---:|---:|
| Total tokens including cached input | 416,310 | 341,933 | −17.87% |
| Uncached input tokens | 26,488 | 26,262 | −0.85% |
| Output tokens | 2,695 | 2,370 | −12.06% |
| Sum of task durations | 145.82 s | 132.66 s | −9.03% |
| Tool calls | 9 | 7 | −22.22% |
| Tasks completed | 3/3 | 3/3 | Unchanged |
| Premature stops | 0 | 0 | Unchanged |

**How to read these numbers.** Independent sessions used GPT-6.3 Astra at medium reasoning effort on the same analysis, coding and documentation tasks. Each session read the relevant original or revised instructions. Host defaults remained in place. This compared the rules before and after a Doctor-assisted cleanup. The audit itself was outside the measurement.

Both groups met the task requirements. Both code submissions passed the same 1,000 randomized cases. Neither group needed a human intervention. This sample cannot establish better quality or fewer premature stops.

Three other pairs had truncated instruction output and were excluded. Counting all six pairs, total tokens fell 8.23%, uncached input **rose 16.76%**, and time fell only 0.23%. Most of the difference came from cached input. These results are exploratory and cannot predict your costs or time savings.

## Install

Download and extract the ZIP above. Back up any existing installation outside the skill directories. Copy the entire `ai-instruction-doctor` folder into one location below. The folder should directly contain `SKILL.md`.

| Client | User directory | Project directory |
|---|---|---|
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |

On Windows, replace `~` with `%USERPROFILE%`. Refresh your client or start a new session. Ask for the skill by name.

Codex and Claude Code have dedicated guidance. Gemini CLI has basic support. Cursor and other clients have candidate discovery only. Access to account settings, memory and runtime evidence depends on your client. See [platform guidance](references/platform-adapters.md).

## Local tools

Use Python 3.10 or later from the skill directory. Inventory uses the standard library. Validation requires PyYAML as specified in [requirements.txt](requirements.txt). Install dependencies only with permission.

```sh
python -B scripts/inventory.py --root . --drain
python -B scripts/validate_skill.py --root .
python -B scripts/review.py
python -B -m unittest discover -s tests -v
```

Inventory defaults to paths and metadata. Add `--include-user-configs` only for an authorized user-level audit. The review command alone checks the 36-point contract. It cannot certify an audit. Windows junction tests need a temporary directory that permits link creation.

## Guides and changes

- **0.7.0** · [Continue scans across time windows](references/inventory.md), resolve nested references and [page through pending review ranges](references/review.md). Group identical text for reading and verify each copy in its own context. Recheck old snapshots with nested references.
- **0.6.0** · Track scan progress, evidence coverage and edit permission separately. Omit `--drain` for one round. Memory-only progress ends with the process. Save checkpoints only with permission.
- **0.5.0** · [Rank problems by impact](references/impact.md) and [replay isolated cases](references/replay.md).
- **0.4.0** · [Compare controlled runs](references/compare.md) and [track verified fixes](references/history.md). Structural checks never replace behavior tests. Flag incompatible API settings only when relevant.

The English edition updates the [acceptance map](references/acceptance.md) and its fingerprints. Rebuild plans for this edition before binding evidence. Retain old results as historical records.

There is no background service. [Recurring checks](references/monitoring-workflow.md) require separate setup and consent.
