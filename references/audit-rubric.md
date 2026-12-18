# Rule audit rubric

## Status categories

| Status | Meaning | Action |
| --- | --- | --- |
| Keep | Actual need, business constraint, safety boundary or valid practice | Leave unchanged |
| Simplify | Valid but repetitive, verbose or redundant context | Propose a shorter diff |
| Rewrite | Valid goal with inaccurate wording, conditions or trigger scope | Propose a revised diff |
| Removal candidate | Evidence shows the rule is ineffective, duplicated or safely replaced | Recommend only and await authorization |
| Needs confirmation | Unclear meaning, intent, ownership or impact | Ask the user |
| Unable to inspect | Missing access or essential evidence | Describe the gap |

## Diagnostic dimensions

### A. Outdated mandatory steps

Flag repeated bulk reading, unrelated full test runs after every edit and legacy model habits imposed on all tasks. Recommend removal only after verifying and testing a working alternative.

### B. Excessive pauses

Check for confirmation on every low-risk action, review stops after tiny steps and risk reporting misinterpreted as a prohibition. Preserve confirmation for deletion, payment, external publication, permission changes and irreversible operations.

### C. Overly detailed procedures

Identify ordinary steps the model can decide independently. Prefer goals, constraints and completion criteria. Preserve business workflows, safety steps, specialist checks, compliance and reproducibility requirements.

### D. Ambiguous skill activation

Flag broad descriptions such as "handle database work", oversized tutorials in the main file and unclear triggers, inputs, outputs or exclusions. Use short, testable triggers and move details to references.

### E. Duplicate capabilities

Check for manual workarounds that bypass native client features. Verify API features separately in the CLI or IDE and distinguish model capabilities from runtime support. Removal proposals require evidence from the actual environment and task tests.

### F. Conflicts and duplication

Check for contradictory files, repeated rules with unclear ownership, unverified project overrides of user rules and confusion over the precedence of current user instructions, system constraints, safety permissions and general skill workflows.

### G. Stale configuration

Check deprecated model IDs, parameters, service tiers or tool names, settings mixed across APIs, CLIs, IDEs or Agent SDKs and unverified default changes. Obtain user authorization before changing pricing tiers, providers, billing or permissions.

### H. Emotional or absolute language

Flag unnecessary capitalization, repeated warnings and threats. Preserve genuine safety prohibitions and hard constraints. Convert absolute wording into actionable, verifiable boundaries without discarding the intent.

### I. Rules to preserve

Keep explicit language, tone, length and work preferences, safety and permission requirements, architecture, business context, naming, output formats, downstream contracts, verified fixes, quality gates, regression tests and data loss safeguards.

## Evidence strength

- Strong — Explicit official guidance verified in the current version and environment.
- Moderate — Applicable official guidance without local testing.
- Weak — Community experience, inference or incomplete logs.
- None — No citable evidence.

Mark removal proposals with weak or absent evidence as needing confirmation. Never apply them directly.

## Duplicates, dependencies and incremental assessment

- Reconcile authorized roots using verifiable file identities. Preserve path aliases and project ownership. On Windows, verify volume, file identity and case behavior before merging. Lowercased or redacted display paths alone are insufficient. Distinguish identical text, the same physical file and the same loading entry.
- Compare same-name skills by main text, metadata, relative path sets, scripts and subdocuments, then by entry points, invocation names, versions, update sources and disabled status. Even for identical packages, verify affected clients and projects before removal.
- Distinguish local references, remote material, example paths, dynamic references and shared package membership. Check existence and authorized root boundaries. Skip unresolved links. Trace affected callers against reference direction and bound cycles with visited sets and budgets.
- Classify additions, deletions or unchanged items only across comparable scopes, exclusions, permissions, criteria and coverage. Mark missing subtrees, skipped items, read failures and incomplete snapshots unknown. Never infer deletion from these gaps. Report a first inventory when history is absent.
- Review upstream entries after changes to subdocuments, scripts or metadata. Retest affected behavior after model, client, permission, tool or loading-order changes even with identical file hashes. Scripts identify candidates. Assess necessity manually against actual tasks.
