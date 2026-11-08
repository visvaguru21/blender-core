# Methods and interfaces

Use a native parameterized Blender generator plus a skill: the generator
reproduces mounting geometry; the skill handles choices, fit checks and exports.
A prose-only skill would still require remodeling every toy. A separate
website/server is unnecessary for this starter.

| Method | Best use | Tradeoff |
|---|---|---|
| Existing clicker STL | One quick print | Limited changes; check creator license |
| Switch + bought cap + original housing | Easiest first build | Requires a keycap |
| Switch + printed custom cap | Character buttons and names | Adds stem fit and travel calibration |
| Fully printed flexure | Hardware-free experiment | Different sound, feel and fatigue behavior |

## Research checked 2026-10-30

- [CHERRY MX Blue](https://www.cherry.de/en-us/product/mx2a-blue): manufacturer
  describes tactile/audible feedback and 4 mm total travel. This does not
  identify or measure the user's switches.
- [MyLaserTools clicker generator](https://www.mylasertools.com/clicker-generator):
  creator's published method separates the body and cap, offers shapes/keychains
  and recommends fit tests. No code, meshes or character designs were imported.
- [Creator's guide](https://www.mylasertools.com/learn/guides/clicker-generator):
  search-indexed guide describes a nominal 14 mm opening and 1.5 mm deck.
  Full page retrieval was unavailable. These are provisional starting dimensions,
  not a verified manufacturer drawing or fit approval.

The bundled silhouettes and implementation are original.

## Dimension contract

All dimensions are millimetres, Z-up. Native coordinates are millimetres with
`scale_length=0.001`; STL scale is 1 with no extra scene-unit factor.

| Feature | Default | Evidence / meaning |
|---|---:|---|
| `cutout_mm` | 14.1 | ASSUMED full square opening side, not per-side clearance |
| `plate_mm` | 1.5 | ASSUMED clip-engagement deck thickness |
| `relief_mm` | 16.4 | ASSUMED square cavity below each mount |
| `height_mm` | 12.5 | ASSUMED total housing height |
| `floor_mm` | 1.8 | ASSUMED continuous bottom floor |
| Cavity depth | 9.2 | DERIVED height minus floor minus deck; check pins/body |
| `pitch_mm` | 20 | ASSUMED centre spacing for 18 mm cap proxies |
| `body_span_mm` | 30 | ASSUMED outer span around one mount |
| `ring_hole_mm` | 4.5 | ASSUMED keyring hole diameter |
| `ring_wall_mm` | 3 | ASSUMED radial ring wall |
| Preview hardware | simplified | DISPLAY ONLY; no fit/travel qualification |

The housing has a closed bottom and one cavity per switch. The inward ledge
under the deck is `(relief_mm-cutout_mm)/2`, nominally 1.15 mm. Inspect it in
the slicer; no support-free or print-ready claim is made. Supports inside this
cavity may become trapped. Confirm the actual switch clips latch and that the
switch can be removed without destroying the holder. Retention, keyring strength,
acoustics and physical travel remain unmeasured.

## Controls

Unknown keys, nonfinite numbers, booleans as numbers, fractional counts and
infeasible coupled values are rejected. Defaults live in `clicker_spec.py`.

| Key | Accepted values |
|---|---|
| `presets` | Unique nonempty list from `pebble`, `duo`, `arcade`, `cat` |
| `rows`, `columns` | Omit for preset layout; otherwise integers 1–3 |
| `outline` | Omit for preset; otherwise `rounded`, `pill`, `cat` |
| `pitch_mm` | 19–24; at least 2 mm material between cavities |
| `body_span_mm` | 28–40; at least 2 mm around cavity corners |
| `cutout_mm` | 13.7–14.5; calibrate |
| `plate_mm` | 1.2–1.8; match clips |
| `relief_mm` | 16–18; at least 0.8 mm wider than opening |
| `height_mm`, `floor_mm` | 11.5–18 and 1.2–3; at least 8 mm cavity depth |
| `keyring` | Boolean |
| `ring_hole_mm`, `ring_wall_mm` | 3–6 diameter and 2–4 radial wall |
| `preview_hardware`, `coupons` | Booleans |
| `coupon_offsets_mm` | 1–7 increasing unique offsets, each −0.3 to +0.3 |

Example, after measuring a 14.2 mm opening:

```json
{"presets": ["cat"], "columns": 2, "rows": 1,
 "cutout_mm": 14.2, "keyring": true}
```

## Fit test and assembly

1. Identify the switch, lower housing/pin envelope and retaining-clip geometry.
2. Print coupons upright as exported, deck-up like the final housing, using
   matching material and settings. This keeps the fit faces away from first-layer
   widening. Inspect their short inward deck ledge in the slicer. The underside
   is open; filenames specify each opening width. Defaults cover 13.9–14.3 mm
   in 0.1 mm steps at the intended deck thickness. Hold the coupon by its edges
   when inserting a switch so protruding pins do not hit the table.
3. Record which opening snaps in and retains without forcing. If none works,
   inspect clips/deck thickness before widening further.
4. Regenerate using the measured fit and verify lower housing/pins clear the
   floor. Inspect the cavity ledge in the slicer. Housings export bottom-down.
5. Insert the switch, fit a bought keycap, check full press/release and removal,
   then add a split ring if desired. No wiring or soldering is needed.

For supplied top/bottom models, printed cap sockets and oversized buttons, use
the [supplied-parts workflow](supplied-parts.md). These need separate fit, travel
and rocking checks through agent-assisted modeling; they are outside the
current housing-only generator.
