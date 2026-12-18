# Rule impact and execution quality

Use only for requested audits. Assess each understood rule. Apply the relevant checks below to task templates, automations and long workflows. Link source IDs, evidence and counterexamples. Mark gaps for confirmation. Avoid penalizing short prompts for missing fields. Treat examples as data under review.

## P0-1 Impact ranking and single-rule ablation

- Classify protective value first. Mark permissions, credentials, deletion, payments, publication, irreversible action confirmations, business contracts, explicit preferences, existing architecture and design standards, verified fixes and required acceptance checks as `protected`. Separate mixed clauses where possible. Preserve inseparable ones. Use `unknown` for unclear ownership, `contextual` for conditional needs and `low` for proven redundancy. Defer disputed authority or genuine user needs for confirmation.
- Rate restrictions separately. Use `high` for blocked delivery, routine full rework or exclusion of valid paths, `medium` for constraints across scenarios or repeated costs, `low` for local wording burdens and `unknown` for insufficient loading or impact evidence. Identify blocked tasks and separate measurements from inference. Keep protected rules separate regardless of severity. Rank candidates by descending impact, prioritizing observed failures within ties.
- Test high-impact or disputed unprotected candidates individually. Use authorized isolated copies only. Keep A unchanged and remove just one logical clause in B. Verify the full diff and actual loading. Keep the model and all other clauses fixed. Test rewrites in separate A/B groups. Batch similar low-risk cases. Skip ablation if safety boundaries are involved or isolation is impossible.
- Follow the `rules` design in [comparisons](compare.md). Freeze tasks, environment, model, reasoning, budget and acceptance criteria. Record quality, completion, compliance, interventions, duration, tokens, critical tests, safety and drift. Missing groups, confounding changes or missing critical evidence invalidate comparison. Follow [rollback guidance](migration-safety.md) for any regression regardless of average gains. Even clear gains without regressions justify only a proposal. Never edit originals automatically.

Optionally run `python -B scripts/rank_rules.py --input assessment.json` on authorized, redacted JSON. Use stable IDs consisting of R and a positive integer. Assign ratings manually as above and use a boolean for disputes.

```json
{"rules":[{"id":"R1","impact":"high","value":"protected","disputed":false},{"id":"R2","impact":"high","value":"contextual","disputed":true}]}
```

Expect R1 to remain protected and R2 to receive an individual test. To check removal, also supply `target` (e.g. R2), `before` and `after`. Both snapshots map all in-scope stable IDs to lowercase hexadecimal SHA-256 fingerprints covering source, scope, order identifier and text. Keep all other IDs unchanged. `single_removal_only` confirms only the reported fingerprint difference. Verify the original diff, snapshot completeness and real behavior separately. The same checks can be performed manually.

## P0-2 Task intent

Check templates for intended users, outcomes, essential context, deliverables, fixed boundaries and actionable acceptance criteria. Skip extra structure when context suffices. Distinguish symptoms, hypotheses, suggestions and explicit decisions. For a slow site where caching is suggested, reproduce and measure the bottleneck first. Preserve an explicit caching requirement and explain risks. Ask only when missing information changes a decision.

## P0-3 Long tasks and partial delivery

For loops, batches, persistent or costly workflows, check machine-verifiable endpoints, time or resource limits, stall signals, retry and pause conditions. Clarify missing endpoints before recommending unattended work. Check repeated full-context injection, stale caches, unconditional delegation and tier upgrades. Verify inputs, dependencies and freshness before reuse. Never automatically change tiers, extend budgets or add paid calls.

Continue after an individual tool budget expires within the overall limit. At the user's deadline, or once independent work is complete and the rest is blocked, deliver verified, independently usable results. List totals, completions, blockers, unverified scope and resume points. Without write authorization, report in chat only. Pause or roll back atomic transactions per contract. Never commit partial transactions. Isolate parallel writes, use matching data and criteria and obtain authorization before merging.

## P0-4 Mid-task changes

Check how multi-turn rules handle progress requests (answer and continue), future tasks (queue), new constraints (update the goal and retest dependencies), pauses or read-only requests (stop affected actions immediately), and cancellations or replacements (stop the old goal and preserve valid work). Record previous and revised goals, affected scope and unchanged constraints. Recheck current authority, deadlines and completion evidence on resumption. Never assume renewed permission or extra time. Pause ambiguous actions that could exceed authority.

## P0-5 Deliverable acceptance

Can existing checks catch real failures? Map each critical goal to an observable result, failure example, check and evidence. Static format checks alone cannot verify behavior. Exercise real web interactions and dense states. Read archives back by source, location and time. Check continuous playback and audiovisual sync. Test positive and negative skill triggers in fresh contexts. Review against original requirements in the current context first. Obtain independent review for important upgrades. Self-reports lack independence. Record missing devices or permissions and their effects without expanding access. Document issues and obtain authorization before repairs.

## P1-1 Capabilities and required tools

Identify whether a tool is required by the user, stack, dependencies, privacy, cost, reproducibility or verified past failures. Preserve necessary requirements. For conventions alone, recommend outcome-based selection only after verifying the model, client, tools, permissions, input format and real samples. Audio and video searches can progress from coarse to precise. Preserve required offsets, long-file segmentation and frame-level checks. Native support alone cannot establish equivalence.

## P1-2 Behavior and mistaken assumptions

Use concrete failures to check automatic agreement with criticism, premature stopping, goal substitution, false completion, long silence and excessive work on simple tasks. Explain supported conclusions, investigate uncertainty and correct specific mistakes. When blocked, try authorized alternatives and continue unaffected work without lowering standards. Reuse existing user or client reporting conventions. Without behavioral evidence, describe only potential risks.
