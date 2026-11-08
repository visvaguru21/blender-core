---
name: anatomy
description: >-
  Use for detailed isometric scenes, mechanical cutaways, exploded views, and
  interactive technical explainers. In blender-core, use its part decomposition
  and visual craft to help build native Blender models when requested, or its
  bundled SVG/WebGL kit for web illustrations. Not a CAD accuracy or printability check.
license: MIT
metadata:
  compatibility: Codex, Antigravity, OpenCode and Claude Code
---

# Anatomy for Blender Core

Adapted from [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy).
The original skill and toolkit are retained locally; the entrypoint adds native
Blender routing for this repository. See [UPSTREAM.json](UPSTREAM.json) for the
pinned revision and original file hashes, and [LICENSE](LICENSE) for attribution.

## Choose the deliverable

Read the repository's `.agents/AGENTS.md` before project work. Resolve this
skill's resources relative to its real installed directory, including when
accessed through a symlink.

- **Blender model, scene, `.blend`, mesh export, or rendered exploded view:**
  use the native workflow below. Do not substitute a website illustration.
- **Interactive website illustration, SVG, HTML, or React component:** read
  [the upstream workflow](references/upstream-skill.md), then only the relevant
  craft/API references. Paths inside that preserved document are relative to
  this skill's root, not to `references/`.
- **Both:** establish the actual geometry and component names first. Derive
  presentation states from the same parameters where practical and disclose
  any simplified web representation.

Anatomy's SVG solids and optional turning mode are illustration geometry. They
do not automatically create Blender meshes, editable CAD, STEP files, or
printable parts. Routine dimension changes, mesh repair, and fit calibration
should use the corresponding existing repo skill directly.

## Native Blender workflow

1. Establish the subject, intended output, known dimensions, and the useful
   mechanism or feature to reveal. Proceed with labeled assumptions for
   presentation-only details; resolve unknown dimensions that affect fit.
2. Use [visual craft](references/craft.md) for recognizable construction and
   [the walkthrough](references/walkthrough.md) for part decomposition when
   useful. Describe the major assemblies and their support, fasteners, joints,
   shafts, routes, and motion axes before detailing. Scale detail to the task;
   fixed part-count quotas and upstream time tiers are not native-model requirements.
3. Follow `.agents/skills/blender-verified-workflow/SKILL.md` if present:
   inspect the available Blender interface, preserve the active scene, use a
   task-owned collection and the established working `.blend`, declare units,
   and measure evaluated geometry. If the interface is unavailable, report
   that limitation rather than claiming a scene was built.
4. Build primary masses and mechanical interfaces before bevels, screws,
   knurling, cable sleeves, and engraved details. Use semantic part names and
   a parameter source. Native primitives, curves, modifiers, and Geometry
   Nodes should implement the forms; the JavaScript kit is a visual reference,
   not a Blender API. Use `blender-geometry-nodes` only when repetition or
   procedural variation benefits from it.
5. Preserve assembled transforms. For exploded views, define per-assembly
   offsets from that rest state. For moving mechanisms, establish pivots,
   parents, limits, and representative poses. Check clearances and contacts
   in actual evaluated meshes as required; a plausible animation is not a
   kinematic or collision proof.
6. Use an orthographic three-quarter view when it reveals the object well.
   Default to Z-up, about 45-degree azimuth and 30-degree elevation for an
   isometric presentation, adjusting to expose the requested feature. Use
   `blender-product-rendering` for materials, lighting, and turntables when
   relevant. SVG painter ordering and four-tone ramps are web techniques;
   Blender uses real depth and its own material/lighting system.
7. Inspect an overall view and close-ups of the requested features. For exports,
   reopen the actual output and verify scale, intended objects, and features.
   Use `parametric-tdd-and-qa` when dimensional or geometric proof is required;
   run slicing only when print preparation is requested.

Put model work under `projects/<slug>/` following the repository's isolation
contract. Keep editable sources, output files, and evidence separate from this
installed skill. Return actual file paths and what was checked.

## Web workflow and resources

The bundled `kit/`, `scripts/`, and eight example source folders retain upstream
behavior. Generated example HTML and PDFs were omitted; build them in a
task-owned copy, not in this installed skill. The framework-free builds need
no package install. React integrations use the target project's dependencies.
Browser-based upstream checks additionally require a supported Chrome/Chromium.

- Start with `examples/dial-indicator/build.mjs` for a small standalone example.
- Read [kit API](references/kit.md) for signatures and primitives,
  [motion](references/motion.md) for interaction, and
  [React](references/react.md) only for React/Next.js.
- Read [3D mode](references/3d.md) or [WebGL](references/webgl.md) only when needed.
- Use [verification](references/verify.md) for web drawing and motion checks.
  If the host provides browser-control tools, use those under the host's rules;
  upstream Chrome scripts are optional alternatives only where permitted.
- [Printable sheets](references/print.md) means PDF documentation, not 3D printing.
- Publishing is optional and requires a user request. Before using upstream
  publication helpers, inspect their behavior and default to `--no-session`
  so local conversation/session metadata is not collected for sharing.

Upstream audits check their recorded illustration shapes. Report their results
as illustration checks, not Blender mesh verification or manufacturing evidence.
Installing this skill does not install runtimes, configure an MCP bridge, grant
upload permission, or require extra services.

## Example requests

- “Use anatomy to model an exploded gear assembly in Blender, with named parts
  and an orthographic render.”
- “Use anatomy to plan the visible construction details for this existing
  Blender pump model; keep its measured interfaces.”
- “Use anatomy to build an interactive isometric cache explainer for the website.”
