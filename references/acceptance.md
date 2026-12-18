# Long-term acceptance contract

The [English edition of the original request](original-prompt.txt) preserves the historical clause locations and incorporates the clarification on optional mode checks. It is a test fixture. It grants no authority to act. Historical model names and approval phrases do not establish runtime capabilities or current consent. Change this baseline only with explicit approval.

Each row maps source lines to a document and a unique heading prefix. Integrity checks verify coverage and references. Evaluate meaning separately and bind each decision to sanitized report or test evidence.

|ID|Lines|Document|Section|Requirement|
|---|---|---|---|---|
|A01|1,5|work-modes|1. model-upgrade|After a model upgrade, check whether rules designed for the old model now slow it down or restrict it. Verify the actual runtime and its capabilities.|
|A02|9|migration-safety|Read-only by default|Start with a read-only inventory. Change nothing and do not save output without permission.|
|A03|13,17|platform-adapters|Evidence and scope|Find global and project AGENTS.md, AGENTS.override.md, CLAUDE.md, .cursorrules and equivalents. Identify precedence and client boundaries.|
|A04|19|inventory|Default inventory|Find all SKILL.md files and follow referenced documents. Record unresolved links.|
|A05|21|official-sources|OpenAI / Codex|Check hardcoded model IDs, reasoning effort, mode and service_tier.|
|A06|23|report-template|1. Overview|Include custom instructions, memories and project descriptions, even when editing is unavailable.|
|A07|25|platform-adapters|OpenAI / Codex|Inspect MCP and tool settings, prompt templates, hooks and prompts in automations.|
|A08|29|report-template|3. Rule|Report paths, loading evidence, scope, priority, applicable projects and dependencies. Separate active, legacy, unloaded and inaccessible sources. Never print credentials or sensitive data.|
|D01|33,37|audit-rubric|Diagnostic dimensions|For each rule, distinguish a genuine need from a workaround for an older model.|
|D02|41|audit-rubric|A. Outdated|Replace unconditional reading and full test runs with impact-based guidance. For example, consult database documentation for schema changes.|
|D03|45|audit-rubric|B. Excessive|Define completion criteria in place of unnecessary approval stops. Keep required confirmations.|
|D04|49|audit-rubric|C. Overly|Focus on goals and constraints. Retain essential business sequences, domain knowledge, safety steps and reproducible procedures.|
|D05|53|audit-rubric|D. Ambiguous|Specify when to activate each skill, such as adding a migration. Route from SKILL.md to details loaded on demand.|
|D06|57|audit-rubric|E. Duplicate|Check whether direct media analysis can replace frame extraction or transcription in this client before changing workflows.|
|D07|61|SKILL|Core principles|Current explicit user requirements take precedence over general skill procedures within higher instructions, permissions, safety and business constraints. Explain conflict sources and decisions. Merge duplicates only after checking scope and authorization.|
|D08|65|official-sources|OpenAI / Codex|Use current official migration guidance for model IDs, reasoning and service tiers. Check Codex, Responses API and Agents separately. Flag Pro or Ultrafast only where relevant. Avoid blanket substitutions, changes to other valid models and unauthorized cost increases.|
|D09|69|audit-rubric|H. Emotional|Replace threats and emphatic language with calm explanations without weakening requirements.|
|P01|73,77|migration-safety|Authorization boundaries|Protect credentials and retain confirmation before deletion, payment, publication or irreversible actions.|
|P02|79|audit-rubric|I. Rules|Keep required output formats, naming conventions, design standards, brand style and downstream contracts.|
|P03|81|audit-rubric|I. Rules|Keep explicit preferences for language, tone and length.|
|P04|83|audit-rubric|I. Rules|Retain past failure details and verified fixes in private records.|
|P05|85|audit-rubric|I. Rules|Preserve architecture decisions, business context and confirmed product requirements.|
|P06|87|migration-safety|Rollback|Keep safeguards against regressions, requirement drift and data loss.|
|P07|89|evaluation|Acceptance criteria|Preserve essential tests, acceptance checks and quality controls.|
|P08|93|audit-rubric|E. Duplicate|A more capable model alone never justifies removing these protections.|
|P09|97|audit-rubric|Status categories|Flag uncertainty and ask before removal. Leave uncertain rules intact.|
|E01|101,105|report-template|5. Proposed|Report first. Give a decision and reason for each file and show proposed diffs.|
|E02|109|migration-safety|Authorization boundaries|Wait for explicit execution approval. Before editing, back up originals to a timestamped _backup directory or use the agreed *.bak-6.2 suffix.|
|E03|113|migration-safety|Authorization boundaries|Supply paste-ready replacements for settings that cannot be edited directly.|
|E04|117|migration-safety|Batch implementation|Change style rules in small batches for comparison on the same tasks.|
|E05|121|evaluation|Metrics|Before changes, baseline representative historical tasks. Record quality, compliance, tokens, duration and human interventions.|
|E06|125|evaluation|Comparison conditions|Separate model migration from rule changes. Compare one category at a time with identical model, reasoning settings and task conditions.|
|E07|129|migration-safety|Rollback|Immediately revert the affected batch and record why if quality declines, requirements drift, safety fails or a critical test fails.|
|E08|133|migration-safety|Backups|Record timestamps, original paths and recovery instructions. Prefer Git, keeping secrets out of version control. Reload and verify effective settings.|
|E09|137|report-template|7. Summary|Summarize changed files, removed rule counts, before-and-after test results and pending user decisions.|
|E10|141|report-template|2. Coverage|Review every accessible source, identify gaps separately, explain each change, verify backups and pass necessary regression tests.|
