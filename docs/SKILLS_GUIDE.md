# Skill Selection Guide

The project provides focused skills under `.agents/skills/`. OpenCode discovers
them through `opencode.json` when launched from this repository directory. Quit
and restart OpenCode after changing skills so a new session sees the updated set.
No additional model, MCP service, or global permission change is required by these
skill definitions; individual workflows still need their stated tools.

Load only skills relevant to the request. Shared evidence, safety, artifact, and
repair rules live in [operating rules](../.agents/AGENTS.md). For implementation
limits, consult [repository analysis](REPOSITORY_ANALYSIS.md). A workflow's written
instructions are not proof that a tool exists or a physical test has occurred.

## Existing Workflows

| Skill | Use for | Example request |
|---|---|---|
| [cad-spec-driven-design](../.agents/skills/cad-spec-driven-design/SKILL.md) | Requirements and backend selection | Specify a wall bracket around these measured mounting holes. |
| [blueprint-to-3d-model](../.agents/skills/blueprint-to-3d-model/SKILL.md) | Drawing/photo reconstruction | Rebuild this dimensioned drawing and identify ambiguous features. |
| [blender-verified-workflow](../.agents/skills/blender-verified-workflow/SKILL.md) | Safe scene editing and verified exports | Modify only this collection and verify the STL stays 80 mm wide. |
| [parametric-tdd-and-qa](../.agents/skills/parametric-tdd-and-qa/SKILL.md) | Geometry assertions and regression | Check that all variants retain four holes and a continuous floor. |
| [adaptive-print-optimization](../.agents/skills/adaptive-print-optimization/SKILL.md) | Regional modifier experiments | Compare a reinforced-hole candidate with my baseline settings. |
| [print-performance-audit](../.agents/skills/print-performance-audit/SKILL.md) | Actual slice evidence and budgets | Verify this exact project was sliced and report predicted time and mass. |
| [advisor-orchestrator-cad](../.agents/skills/advisor-orchestrator-cad/SKILL.md) | Multi-part interface coordination | Coordinate a base, lid, and latch with shared mating datums. |

## Additional Workflows

| Skill | Use for | Example request |
|---|---|---|
| [paramacraft-template-authoring](../.agents/skills/paramacraft-template-authoring/SKILL.md) | Reusable catalog templates and parameter controls | Turn this organizer into a template and test minimum/default/maximum compartments. |
| [keyboard-clicker-design](../.agents/skills/keyboard-clicker-design/SKILL.md) | MX-style switch clicker toys, Blender presets and fit coupons | Make a two-button cat clicker using my measured switch fit. |
| [blender-geometry-nodes](../.agents/skills/blender-geometry-nodes/SKILL.md) | Procedural meshes and instance-aware exports | Build a seeded rib pattern with bounded controls and verify realized output. |
| [blender-product-rendering](../.agents/skills/blender-product-rendering/SKILL.md) | Materials, lighting, composition, turntables | Create a matte-plastic product image without changing the engineering mesh. |
| [anatomy](../.agents/skills/anatomy/SKILL.md) | Detailed isometric scenes, mechanical cutaways, exploded views, web explainers | Model an exploded instrument in Blender with named parts and an orthographic render. |
| [mesh-repair-and-retopology](../.agents/skills/mesh-repair-and-retopology/SKILL.md) | Minimal repair and measured simplification | Repair this scan while preserving the bore and report dimensional drift. |
| [fdm-fit-calibration](../.agents/skills/fdm-fit-calibration/SKILL.md) | Physical coupon experiments and scoped allowances | Design a compact sliding-fit coupon and interpret my measurements. |
| [print-failure-diagnosis](../.agents/skills/print-failure-diagnosis/SKILL.md) | Observed defects and discriminating experiments | Use these photos and the actual slice to investigate lifted corners. |
| [lithophane-generation](../.agents/skills/lithophane-generation/SKILL.md) | Translucent backlit photo carving, lamps, and CMYK prints | Turn this family photo into a self-standing curved arc lithophane. |

## Practical Handoffs

For Anatomy installation paths, IDE compatibility, example prompts, and source
provenance, see [Anatomy in Blender Core](ANATOMY_SKILL.md).

- New template: specification -> template authoring -> geometry QA -> slice audit.
- Procedural printable model: Blender workflow + Geometry Nodes -> mesh QA -> slice audit.
- Presentation only: Blender workflow + product rendering; no manufacturing gate needed.
- Damaged STL: mesh repair -> feature QA -> export/slice checks when printing is requested.
- Poor fit: fit calibration -> real measurements -> revised specification -> regression.
- Failed print: diagnosis -> targeted geometry/process check -> authorized physical test.

The Geometry Nodes and beauty-render skills guide new task-specific work using
installed Blender APIs; no dedicated node-generation or beauty-render engine is
added. Calibration/diagnosis skills do not control a printer or manufacture
measurements. The existing template executor is not sandboxed. None of these
skills certifies mechanical safety or removes the runtime issues in the audit.

## Validation

From the repository root:

```bash
python3 -m unittest discover -s tests -p test_skill_workflow.py -v
```

This checks frontmatter/discovery, routing coverage, local Markdown references,
and Blender helper syntax. To include the existing real Blender integration test
on macOS:

```bash
BLENDER_BIN="/Applications/Blender.app/Contents/MacOS/Blender" python3 -m unittest discover -s tests -p test_skill_workflow.py -v
```

These checks validate skill packaging and the existing helper behavior, not all
future node graphs, renders, template variants, or physical experiment outcomes.
