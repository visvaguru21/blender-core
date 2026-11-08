---
name: keyboard-clicker-design
description: >-
  Use for fidget clickers, keychain toys, and reusable holders built around
  mechanical keyboard switches, including adapting supplied top and bottom
  models with a switch seat and moving stem socket. Includes native Blender
  housing presets and plate-fit coupons. Not for electronic keyboards or
  claiming physical fit without a measured trial.
---

# Keyboard Clicker Design

Create the toy around a reusable switch interface; change the exterior separately.
Read the repository's `.agents/AGENTS.md` and `docs/SCOPE.md`. Use native Blender;
do not register legacy ParamaCraft templates or start its server. Resolve bundled
paths relative to this skill's actual directory.

## Choose a method

- **User supplies top and bottom models:** use the
  [supplied-parts workflow](references/supplied-parts.md). Preserve their exterior
  design and add local mechanical interfaces. Do not replace supplied shapes
  with starter presets. This mode is agent-assisted Blender modeling; the
  preset generator is not an arbitrary-model import or automatic-fit engine.
- **First toy:** printed housing + bought switch + bought MX keycap. The switch
  supplies the spring and click; no power, PCB or solder is needed.
- **Character toy:** retain that interface and decorate the housing. Keep the
  cap's full swept travel and switch-removal access clear.
- **Printed custom cap:** use the supplied-parts workflow for a calibrated stem
  socket and travel checks. Bundled preset caps remain display proxies, not
  printable or dimensionally qualified keycaps.
- **Fully printed mechanism:** a different flexure/spring design, with different
  feel, noise and lifetime; not an equivalent MX Blue replacement.

Read [methods and interfaces](references/methods-and-fit.md) for parameters,
assumptions, sources, assembly and fit testing.

## Hardware and calibration

When continuing a project, read its existing hardware reference and calibration
results before asking again. Keep device metadata separate from generator JSON.
Ask for the brand/model or product link if still unknown. Blue stem color is not a
mounting standard. Confirm full-height MX-style versus low-profile, optical or
proprietary hardware, including the lower housing, pins and retaining clips.

Defaults are prototype assumptions. While identity is pending, build previews
and coupons but leave physical fit BLOCKED. Do not force a switch or trim pins.
Test coupons using the final material, orientation and layer settings. Record
the measured winner in `cutout_mm` and `plate_mm`. A larger opening cannot fix
incorrect plate thickness, blocked clips or insufficient pin clearance.

## Native template

- `scripts/clicker_spec.py`: defaults, four presets and strict JSON validation.
- `scripts/build_clicker.py`: Blender housing/coupon generation and STL export.
- `scripts/verify_exports.py`: independently reopens STL exports and measures
  topology, openings, relief cavities and floors. Does not slice.

Prefer an available live Blender bridge for requested scene work. Protect the
active project first. Import the builder and call
`build_scene(spec, output_dir, save_blend=False, render=False)` in a task-owned
scene with millimetre coordinates. It never clears existing objects and fails
if owned collections already exist. Follow `blender-verified-workflow` for
existing units, recovery and explicit project switches.

For an isolated example or unavailable bridge:

```bash
"<blender>" --background --python-exit-code 1 \
  --python "<skill>/scripts/build_clicker.py" -- \
  --output-dir "<repo>/projects/keyboard-clickers/output" --render
```

Optional `--spec <absolute-json-path>` overrides controls. The default generates
four starter housings and five plate coupons, one `.blend`, housing-only STL
files and a parameter/hash manifest. Existing outputs are rejected.

```bash
"<repo>/.venv/bin/python" "<skill>/scripts/verify_exports.py" \
  "<output-dir>/manifest.json" --output "<project>/reports/geometry.json"
```

Keep generated projects under `projects/<slug>/`, respecting existing ignore
rules. Do not install dependencies or change app configuration for this workflow.
This is an agent-operated template; it adds no portal tab or slider panel.

## Handoff

Deliver the editable scene, parameter manifest, housing/coupon STLs, preview and
measured export report. Distinguish geometry checks from provisional switch fit
and slicer preparation. Explain the cavity ledge printing limitation.
For supplied parts, deliver the adapted top and bottom separately, interface
parameters and assembled/pressed/section views; identify any untested fit.

Example request:

> Use $keyboard-clicker-design to make a two-button cat clicker with a keyring
> loop. Use my measured switch-fit settings and show the Blender preview.

> Fit my supplied top and bottom around the switch already recorded in this
> project. Keep the outside design and add the mount and stem socket inside.
