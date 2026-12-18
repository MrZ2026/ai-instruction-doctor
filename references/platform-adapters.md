# Platform adapters and candidate files

Use this list for discovery. **Confirm actual loading against the current product version, official documentation, runtime state, and available logs.** File discovery alone cannot establish loading.

## Evidence and scope

For each root, record project boundaries, directory hierarchy, sources, permissions, coverage, and exclusions. Separate filename discovery, content inspection, and runtime verification following `./inventory.md`. Associate each observation with its target, time, and version.

| Evidence | Supports | Still needs verification |
|---|---|---|
| File, configuration, cache, documented default | Entry existence or intended configuration | Current session reads and execution |
| Menu or registered tool | Discoverability in the current interface | Body injection, automatic triggers, connectivity |
| Injection or confirmed read in this run | Body entered context, distinguishing manual reads from automatic loading | Compliance |
| Attributable call event, response, or test | Specific invocation or result | Other sessions, projects, and sustained availability |

For precedence claims, identify same-level conflicts, override sources, the exact working directory, and evidence of current selection. Official rules explain loading order but cannot prove a particular read. A disabled switch establishes only its own configuration scope. Missing events cannot prove an item failed to load.

## OpenAI / Codex

Start with these candidates and confirm paths against current documentation.

- `AGENTS.md` and `AGENTS.override.md`. Treat an override as effective only when the current version's documentation or loading evidence confirms its role.
- `SKILL.md`, referenced documents, project `.agents/skills/`, and user `~/.agents/skills/`
- Project and user Codex settings, MCP, hooks, automation prompts, and system prompts in scripts

Confirm the Codex version and interface (CLI, IDE, desktop, cloud, or other), AGENTS files actually read and their directory levels, skill discovery paths and triggers, configuration sources, and precedence. Identify whether the client, environment variables, files, or server controls model IDs and reasoning parameters.

Inspect the actual Codex home and project for settings, `rules/*.rules`, `prompts/`, `automations/*/automation.toml`, plugin event manifests and handlers, and skill `agents/openai.yaml` files. Distinguish store caches, enabled plugins, visible tools, trigger evidence, and billing receipts. Record each task's schedule, enabled state, working directory, and latest verifiable run. Identical text can belong to different schedules.

Treat Responses API Pro and Ultrafast as conditional advisories. Skip them when the API or settings are absent. Discuss impact and options only for modes actually configured on an in-scope request when official compatibility evidence identifies a risk for the current target. Audits require no change, removal, or switch to these settings. They do not block acceptance by themselves. Never change costs or service tiers automatically. Report actual request failures and continue other authorized work.

Before switching models, locate request construction and persistence. Distinguish Codex user defaults and thread settings, individual Responses requests, saved Agents objects, and existing sessions. Check supported reasoning settings, modes, and service tiers. Verify omission versus explicit clearing, required simultaneous updates, affected sessions, and costs against official sources. Avoid bulk string replacements in third-party services, examples, historical documents, and test data.

## Anthropic / Claude Code

Check `CLAUDE.md`, `.claude/rules/`, `SKILL.md` files under `.claude/skills/`, user instructions and settings under `~/.claude/`, accessible Auto Memory files when enabled, `.claude/settings.json`, `.claude/settings.local.json`, MCP, hooks, subagents, and related prompts.

Verify Claude Code version and interface, loaded context files including CLAUDE.md, memory status and loaded content, precedence across managed, user, project, and local settings, and actual skill and hook availability.

Distinguish Claude model capabilities from Claude Code client features. Use `/doctor` for basic installation and configuration diagnostics. Review rule semantics independently.

## Google / Gemini CLI (basic support)

Check `GEMINI.md`, `~/.gemini/GEMINI.md`, context files in project, parent, and child directories, context settings in `settings.json`, `@file.md` imports, skills, MCP, and extension settings according to current documentation.

Verify CLI version, effective context hierarchy, custom `context.fileName`, available status information such as `/memory show`, and the existence and successful reading of imports.

## Cursor (discovery only)

Look for `.cursor/rules/`, legacy files such as `.cursorrules`, project and user settings, MCP configuration, and related prompts.

Check file formats, scope, precedence, and deprecation against current Cursor documentation before treating legacy files as active.

## Other agents

1. Identify the product, version, interface, and provider.
2. Check official documentation for instruction files, skills, memory, configuration, MCP, and hooks.
3. Mark discovered files as candidates.
4. Without official loading evidence, use `unknown` and avoid claiming support.

## Discovery limits

- Scan the project root and explicitly specified directories.
- Include user directories only when explicitly in scope. Never silently traverse the entire home directory.
- Skip irrelevant directories such as `.git`, dependency caches, and build outputs.
- Never read or print keys, tokens, or private credentials.
- Keep file presence separate from loading evidence.
- Flag symlinks, denied access, encrypted files, and unavailable cloud content.
