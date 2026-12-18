# Work modes

## 1. model-upgrade

Use when the user plans a switch or a new model is officially released.

- Verify the actual model name, ID, aliases, provider, and API surface.
- Check reasoning and thinking parameters, tools, and context behavior.
- Verify client support for the model and its parameters.
- Identify workarounds for older models and rules that depend on a specific model.

Distinguish marketing names from API IDs and ChatGPT or Codex selections from API parameters. Check API, CLI, IDE, and cloud agent settings independently. Never infer availability from rumors or release dates. A stronger model alone cannot justify dropping user-required quality checks or safety boundaries.

## 2. tool-upgrade

Use when upgrading Codex, Claude Code, Gemini CLI, Cursor, or another agent client.

- Compare installed and target versions.
- Check file search paths, rule precedence, and context injection.
- Verify skill triggers and loading.
- Review MCP, hooks, permissions, sandbox settings, and configuration fields.
- Identify deprecations, renames, and changed defaults.

Report client and model version changes separately.

## 3. official-update

Use for substantive changes in official documentation, migration guides, skill standards, configuration references, or changelogs.

Create action items only for updates that could affect the user's current assets. Record spelling fixes, changed examples, or unrelated products only if useful.

For each finding, record the official source, page title and URL, verification date, publication or update date if available, platform, version, affected settings, specific impact on existing files, recommended action, and strength of evidence.

## 4. full-audit

Use when the user requests a comprehensive inventory of the rule system.

Respect the user's scope. If given only a project directory, exclude claims about global settings, other projects, or cloud memory.

Check rules, skills, configuration, memory, MCP, hooks, prompt templates, automation scripts, and referenced documents.

## 5. focused-fix

Use when the user identifies a rule causing excess reading or confirmation, repeated work, false skill triggers, conflicts, or reduced task quality.

Scan only relevant files and dependencies. Avoid a broad rewrite.
