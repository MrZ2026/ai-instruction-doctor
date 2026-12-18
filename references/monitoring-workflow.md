# Monitoring official specifications

## Key boundary

The skill runs only when the agent is invoked. Continuous monitoring requires a separate scheduled task, CI workflow or background agent.

## Monitoring scope

Prioritize new models and migration guides, official prompting and context guidance, instruction file behavior (AGENTS.md, CLAUDE.md, GEMINI.md), Agent Skills standards, metadata and loading, Memory, MCP, Hooks, permissions, sandbox behavior, model IDs, reasoning settings, service tiers and deprecated configuration.

## Recommended workflow

1. Read the official source registry.
2. Check official changelogs, release notes, documentation indexes, repository changes or page text.
3. Compare the current page with the last saved baseline.
4. Filter out cosmetic, navigation and spelling changes with no material effect.
5. Label material changes by platform, version, affected configuration and related rules.
6. Audit affected rules only.
7. Report impact and propose a diff.
8. Wait for user authorization before editing.

## Monitoring report fields

- Check date, official source and link, event or document update time.
- Before and after, applicable platform, product and version.
- Impact on current assets and evidence strength.
- Recommendation to keep, shorten, rewrite or consider removal.
- Any required user action.

## Automation recommendations

Consider a separate weekly or biweekly task for official OpenAI, Anthropic and Google updates at the user's chosen frequency. By default, send notifications only for material changes.

Before scheduling, confirm sources, frequency, notification channel and permission to create local branches or report files.

Monitoring permission grants no authority to edit rules. Default to reports only and leave user configuration unchanged.
