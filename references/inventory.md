# Inventory, incremental scans, evidence and checkpoints

Run these PowerShell examples from the skill directory. Select only approved roots. By default the tool writes no files and executes no target scripts. Script lists, configuration and matches cannot establish runtime behavior. Choose JSON for timestamps and dependencies.

## Default inventory

```powershell
python -B scripts/inventory.py --root . --drain --format json
python -B scripts/validate_skill.py --root .
```

- Repeat `--root` or `--extra-root` for multiple directories. Deduplicate identical paths under system rules while keeping parent and child scopes separate. Deduplicate overlapping counts by absolute path. The current directory is the default root.
- Use `--include-user-configs` only with user-level permission to check .codex, .agents, .claude, .gemini and .cursor in the home directory. Missing roots create gaps. For Codex alone, prefer naming only required roots.
- Filename matching covers rules, skills, references, command permissions, MCP, hooks including mjs and cjs, automation TOML, prompt templates and some memory files. Defaults report only paths, categories, bytes, modification times and scope statistics. Check dynamic construction, prompts in ordinary code, model IDs, unusual directories and cloud settings separately.
- Add `--inspect` only with permission to read content. For rule and prompt documents up to 1,500,000 bytes, it computes SHA-256 and parses relative Markdown links, inline resource paths and transitive document references. It skips fenced examples, remote links and absolute paths. It follows only same-root md, mdx, mdc, rst and txt documents. Outside-root or unreadable references create gaps. Check scripts referenced by the main document separately with the validator. Each document allows up to 256 distinct targets. Hitting the limit marks coverage incomplete.
- Configuration, automations, hook code and ordinary memory text receive no content digests. Matching metadata cannot prove equal content. Recognized credential filenames are skipped. Paths and digests may still be sensitive. Keep them in controlled local directories. Isolate private directories or rules or use metadata mode. Check redaction before showing reports.
- The scanner skips symlinks and Windows reparse points. It excludes common dependency, build, cache and Codex session directories. See EXCLUDE and directory filtering in doctor_scan for details. Exclusion counts represent entries rather than all files beneath them.
- Large directories are sorted by name. Cursors include exclusions and ordinary files. Each scan reuses enumerated entry information and separately checks candidate type and identity. Resuming enumerates again and checks the directory and ancestors. A changed modification time on a paused directory produces `directory-changed-rescan`. Rescan that scope. Checkpoints omit enumeration results.

## Saving with permission

Keep outputs separate from projects. Use an existing private output directory accessible only to you. The variables below identify the approved root and output directory respectively. Keep state private and outside Git.

```powershell
python -B scripts/inventory.py --root $project --inspect --state "$private/first.json" --max-entries 3000 --seconds 20 --drain --format json
python -B scripts/inventory.py --root $project --inspect --resume "$private/first.json" --max-entries 3000 --seconds 20 --drain --format json
python -B scripts/inventory.py --root $project --inspect --compare "$private/first.json" --state "$private/next.json" --drain --format json
```

1. Start with --state to create a new file without overwriting. Use --resume only after paused. Repeat until all roots have no pending cursors. Budgets may change per call. Preserve roots, order, inspect mode and comparison baseline. For incremental continuation pass the original --compare and current --resume together. Never overwrite the baseline with the new state.
2. Roots run independently. Each root defaults to 100,000 entries and a soft 30 seconds per round, capped at 1,000,000 entries and 3,600 seconds. A single system I/O operation, directory sort or file analysis cannot be preempted. Limit each directory to 50,000 names. Per-root queues, records and gaps have safeguards around 50,000 items. Narrow roots and rerun after limits, stalled progress or access errors. Without save permission, check each root separately in read-only mode.
3. State stores roots, queues, cursors, timestamps, candidate metadata, optional document digests and references, gaps and comparison identifiers. Each file is limited to 32 MiB. State is replaced via a temporary file after each root returns. With evidence, writes wait until verification succeeds. Unexpected exits recover only to the last write. For a stale exclusive lock, verify no concurrent writer and scan to a fresh path. Never force lock removal. Digests detect accidental damage without authenticating state. Never load externally supplied state.
4. Compare only complete baselines matching version, scope and mode. Re-enumerate and verify digests. Reuse parsed references for unchanged documents. Results include added, modified, removed and affected propagated through both old and new reverse references. Metadata changes count. removed is null for partial or paused. Resumed scans have no transactional snapshot. Concurrent edits may affect finished subtrees. Rescan after changes during scanning and recheck originals before formal migration.
5. complete covers only the current filters and budget. paused means work remains. partial indicates unreadable items, links, missing references, boundaries or limits. Complete scans exit 0. Incomplete scans and argument errors exit 2. Read argument errors on stderr and per-root progress in JSON. The tool never restores, deletes or modifies audited files.

## Loading evidence

Keep found-candidate without attributable evidence. By default the tool reads no chat history, calls no MCP tools and triggers no hooks. After checking the current client session, tools or audit logs, use `--inspect --evidence <path> --session <current-id>` for controlled, pre-redacted JSONL events. Only fingerprinted documents qualify. Annotate other evidence manually using the report template. Never fabricate or rerun events to populate fields.

Each line requires exactly seven string fields. root is the absolute root from the results. path is relative to it with forward slashes. sha256 must match the current document. session is a nonsecret identifier for this run. utc is a timezone-aware ISO timestamp. id is a traceable numeric line number. See event below. Maximum input is 2,000,000 bytes. Context mismatches, future dates, mismatched digests or extra fields invalidate the entire input. Operators must verify provenance and session boundaries. The script cannot authenticate providers.

|Event|Classification|
|---|---|
|menu|Candidate only|
|manual-read, injected, executed|Record deliberate reading, injection or execution separately as loaded-confirmed|
|disabled|not-loaded-confirmed for that path|
|Reading or execution conflicts with disabled evidence|unknown pending review of the original timeline|

Observations apply only to current output and stay out of the next snapshot. Never carry evidence across threads. JSON summary groups loading, categories, digest counts, reference edges and gaps by root. Use report-template to add priorities, actual business meaning, risks and unchecked scope for external reports.

## Automatic continuation and stopping conditions

Use this default for full audits. Omit --inspect with metadata-only permission.

```powershell
python -B scripts/inventory.py --root $project --inspect --drain --format json
```

- --seconds and --max-entries limit each root per round. --drain rotates roots. --total-seconds sets a soft call limit of 120 seconds by default and 3600 maximum. Reduce budgets to respect remaining user and host deadlines. Within budget retry a local read TimeoutError at most once. Record persistent failures as read-timeout gaps and check each path separately. Never retry access denial. Individual I/O operations cannot be preempted. Interrupt the process on request without restarting.
- rounds counts processing rounds in this call. Continue after stop_reason single-slice or call-budget if time remains. Without save permission, prefer reusing the doctor_scan.scan job in the same process. After process exit recheck unfinished roots in sections and disclose the loss of exact cursors. With checkpoint permission, pair --state or --resume with --drain and preserve scope and baseline. Write each round unless external evidence requires successful validation first. If reference rules changed, rescan incomplete older checkpoints into a separate new inventory without overwriting old files.
- Track visits, queues, offsets, reference records and gaps. Mark stalled only after two consecutive rounds with no progress. Split roots or adjust round budgets. For split-root retain root-level files, cross-directory references and exclusions. Investigate each resolve-gaps item. Start content review at review-content. Continue authorized pending work independently per root after a call ends.
- Resolve Markdown links and explicit relative paths from the file directory. For bare inline references/ paths in references directories only, try the skill root when the original target is absent, a same-root ancestor has a real SKILL.md and the alternate target is a safe regular file. Never automatically rewrite ambiguous, out-of-bounds or linked targets. Reparse references there to avoid stale cache results after tree changes.

## Multiple windows and slow rounds

```powershell
python -B scripts/inventory.py --root $project --inspect --drain --seconds 10 --total-seconds 45 --max-calls 3 --progress --format json
```

Adjust roots and content access to match permission. The example allows 135 soft seconds in total. Individual system operations may overrun. --max-calls requires --drain, accepts 1–64 and defaults to 1. Each window gets up to --total-seconds. Rotation position, consecutive stall count and in-memory queues persist across windows. Respect overall user and tool deadlines. Continue checking pending roots after the last window within authorization. Stop affected actions immediately on revocation. Approved checkpoints still support --state and --resume. Progress messages alone cannot reconstruct queues after exit.

--progress sends anonymous JSON lines to stderr. start, slow-slice and end report root number, window, round, starting stage, elapsed time, visits and pending counts. The tool attempts a notice after the shorter of 10 seconds and the round's soft limit. directory or references identifies only the starting stage and cannot pinpoint a bottleneck. JSON on stdout still contains inventory paths. Keep it private and separate from stderr. Inspect last_call, longest_slice_s and slowest_stage for slow rounds and their stages.

Nested references directories also use the nearest SKILL.md to establish ownership. Try alternate resolution of bare inline references/ paths only when the original target is genuinely absent. Never guess replacements for existing local targets, explicit relative links, access failures, excluded directories, links or cross-root paths.
