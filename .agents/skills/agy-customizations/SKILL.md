---
name: agy-customizations
description: >-
  Use to explain or author Antigravity rules, skills, plugins, hooks, and MCP
  configuration, including discovery and precedence questions. Verify the active
  surface/version; do not assume configuration installs tools or runs services.
---

# Antigravity Customization System Guide

## Summary and Scope

Choose the smallest customization mechanism that matches the user's goal. Use `antigravity-guide` for general surface navigation; use this skill for customization structure and behavior.

## Select the Mechanism

| Type | Documented candidate location | Intended role | Reference |
|---|---|---|---|
| Rules | `GEMINI.md`, `AGENTS.md` | Contextual coding/project guidance | `docs/rules.md` |
| Skills | `skills/<name>/SKILL.md` | On-demand procedures | `docs/skills.md` |
| Plugins | `plugins/<name>/plugin.json` | Bundled customizations | `docs/plugins.md` |
| Hooks | `hooks.json` | Lifecycle-triggered commands | `docs/hooks.md` |
| MCP servers | `mcp_config.json` | External tool integration | `docs/mcp_servers.md` |

These paths describe the supplied guide's contract, not a verified installation.

## Discovery and Precedence

Inspect the active product surface/version and relevant local reference before making a definitive claim.

The supplied guide describes:

- Workspace discovery under `.agents/`, `.agent/`, `_agents/`, or `_agent/`.
- Hierarchical rules in `GEMINI.md`, `AGENTS.md`, and `.agents/rules/*.md`.
- Global configuration under `~/.gemini/config/`.
- Explicit registrations through `skills.json` and `plugins.json`.
- Priority: workspace discovery, workspace declarations, global discovery, built-ins, then global declarations.
- Progressive loading of skill names/descriptions, with bodies loaded on demand.
- `model_decision` versus `always_on` rule behavior and resolved-path deduplication.

Verify these details against the installed version and `docs/json_configs.md`; do not generalize one surface's behavior to another. Distinguish duplicate-name resolution from instruction precedence. Do not promise how conflicting rules merge unless documented.

## Authoring and Troubleshooting

1. Identify the intended behavior, scope, trigger, and non-trigger.
2. Read the matching reference and existing project conventions.
3. Preserve supported schemas and explain execution or network side effects.
4. For skills, put routing cues in the short description and procedures in the body.
5. For hooks/MCP, verify actual command schemas, trust boundaries, consent, and availability; configuration text does not establish a running integration.
6. Test a positive trigger, a negative trigger, and relevant name/path conflicts.
7. If references or runtime inspection are unavailable, provide clearly labeled guidance or a proposed configuration, not claimed installation success.

## Output

Return selected mechanism and rationale, exact configuration text when requested, confirmed location/scope/precedence, validation steps, and unresolved version-specific details.

### Examples

- Input: “I want this testing procedure loaded only when relevant.”
  Output: Skill recommendation with semantic description, concise body, and positive/negative trigger tests.
- Input: “My global rule seems ignored.”
  Output: Surface/version and resolved-file investigation; no guessed precedence fix.
