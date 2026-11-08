# Anatomy in Blender Core

[Anatomy](https://github.com/wheresryan22/anatomy) is the skill linked by the
[original guide](https://midi-garment-d51.notion.site/Make-Crazy-3D-Scenes-for-Your-Website-with-Claude-6c713d90aa8f83e590a381b583db300c).
Its upstream toolkit creates isometric SVG/WebGL illustrations. This repo's
[entrypoint](../.agents/skills/anatomy/SKILL.md) also adapts its construction
detail and scene-planning techniques to native Blender work. It delegates scene
protection, dimensional checks, and exports to the existing Blender workflows.

## Scope and discovery

One canonical copy lives in `.agents/skills/anatomy/` and applies to this repo.
No global model settings, permissions, or MCP configuration are changed.

| Agent | Project location | How to request it |
|---|---|---|
| Codex | `.agents/skills/anatomy/` | `$anatomy`, or mention anatomy naturally |
| Antigravity App / CLI / IDE | `.agents/skills/anatomy/` | Mention anatomy; App/CLI also document `/anatomy` |
| Legacy Antigravity discovery | `.agent/skills/anatomy/` links to the canonical folder | Mention anatomy |
| Claude Code | `.claude/skills/anatomy/` links to the canonical folder | `/anatomy`, or mention anatomy naturally |
| OpenCode | Existing `opencode.json` includes `.agents/skills/` | Mention anatomy |

The compatibility links are local and ignored by this repo's existing whitelist
rules. The canonical bundle and this guide are eligible for version control;
nothing was staged or committed by the installation. On a fresh clone, recreate
the optional links from the repository root:

```bash
mkdir -p .agent/skills .claude/skills
ln -s ../../.agents/skills/anatomy .agent/skills/anatomy
ln -s ../../.agents/skills/anatomy .claude/skills/anatomy
```

If a destination already exists, inspect it before replacing it. These links
share the same sources rather than maintaining different copies.

Start a new conversation in the repo to pick up the installed skill. If it does
not appear, reload/restart the agent. In Antigravity IDE, inspect Customizations;
in Codex CLI/IDE, use `/skills`; in Claude Code, use the skill menu. Installation
checks prove the files and links, not that an already-running IDE refreshed its
catalog.

Discovery references checked on 2026-10-29:
[Codex skills](https://learn.chatgpt.com/docs/build-skills),
[Antigravity skills by surface](https://antigravity.google/docs/skills), and
[Claude Code skills](https://code.claude.com/docs/en/skills).

## Useful requests

- “Use anatomy to build a detailed native Blender model of a small gear assembly.
  Name the parts and make assembled and exploded orthographic renders.”
- “Use anatomy to improve the visual construction details of this Blender model.
  Keep the measured dimensions and mating surfaces.”
- “Use anatomy to make an interactive isometric mechanism explainer for the
  blender-core website.”

The first two requests produce real Blender work using the available Blender
tools. The third uses the bundled web toolkit. An SVG or a successful Anatomy
illustration audit does not establish CAD accuracy or 3D print readiness.

## Runtime and source

Native modeling requires a working Blender executable or bridge. Framework-free
web builds require Node.js 20.10+; browser checks additionally require supported
Chrome/Chromium. React examples use the target application's dependencies. This
installation adds no runtime packages or external services.

Upstream source is pinned to
`1482e8469b0a9e0d8cc18ea2740a01423d29ae80` (MIT).
The [source manifest](../.agents/skills/anatomy/UPSTREAM.json) records file hashes.
The [original instructions](../.agents/skills/anatomy/references/upstream-skill.md),
kit, scripts, references, example sources, evals, and test fixtures are retained.
Generated HTML/PDF examples and repository administration files are omitted.
The local `SKILL.md` and Codex display metadata are adapted; toolkit source stays
unchanged. To update, review a newer pinned revision and preserve these local
adaptations instead of blindly replacing the entrypoint.

Copy examples into a task-owned workspace before building them: their builders
write output next to their own source. Resolve the kit imports accordingly, or
copy the kit and helper scripts alongside the examples with their layout intact.
Do not write generated HTML or model projects inside the installed skill.

Verify packaging using:

```bash
python3 -m unittest discover -s tests -p test_skill_workflow.py -v
```

The optional real Blender smoke test in that suite is separate from installing
Anatomy. Future scenes still need their own geometry and visual checks.
