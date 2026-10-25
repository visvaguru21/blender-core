# Preview-first print assembly framework

## Rewritten user request

Extend this repository with a framework that plans how a model should be printed
and assembled. Target a Bambu Lab P1S with a 0.4 mm nozzle and PLA. Accept STL
geometry and colored 3MF projects. Compare whole-model orientations with proposed
splits, identify cuts that can reduce support, total filament and estimated print
time, and add removable mating connectors wherever parts are separated. Preserve
the assembled shape and intended color boundaries. Support both imported color
assignments and manually defined color regions. Show the proposed cuts, joints,
part colors, print orientations and measured tradeoffs before I approve final
export. Export individually printable parts, a colored assembly reference and
assembly instructions. Use configurable, calibrated connector clearances rather
than promising a universal perfect fit. Keep the original model intact and keep
the whole-model option when splitting has no demonstrated benefit.

For manually marked colors, create separate closed solid components that can be
printed individually and assembled with removable connectors. Propose their
internal boundaries in the preview when surface markings do not uniquely define
the volume of each component.

## Confirmed decisions

| Decision | Source |
| --- | --- |
| Preview and approval before final export | User reply, 2026-10-15 |
| P1S, 0.4 mm nozzle, PLA | User reply, 2026-10-15 |
| Removable joins | User reply, 2026-10-15 |
| Colored 3MF and manually marked color regions | User reply, 2026-10-15 |
| Each manually marked color region becomes a separate solid piece | User clarification, 2026-10-15 |
| Connector dimensions and clearance | Configurable; example values are uncalibrated hypotheses |
| Retention force, load direction and seam preferences | Unspecified; no physical retention/strength claims |

## Implemented boundary

This is a new experimental local package, `blender_core.print_assembly`. It does
not revive or depend on the retained legacy optimizer and slicer pipelines. It
does not modify the live Blender scene or the existing portal/dashboard. It uses
a separate Blender process for bounded batch geometry, then independently reopens
the resulting STLs with trimesh. Original inputs are read only.

| Stage | Executed behavior |
| --- | --- |
| Import | Closed connected STL solids, explicit STL scale, bounded core/production 3MF graph and units |
| Color import | Core base materials and Bambu object/part extruder colors; nested component transforms retained |
| Planning | Six orthogonal orientations and up to six deterministic plane candidates |
| Search | Intact fallback plus a bounded number of independently built split candidates |
| Manual colors | Assign a color to each side of an explicit plane, or supply closed colored solids and explicit interfaces |
| Geometry | One arbitrary planar cut per named source; multiple independent sources/interfaces |
| Connectors | Loose dowels with sockets in both sides by default; integral pins with sockets as an option |
| Placement | Deterministic interface grid; reject placements without full engagement, wall reserve and spacing |
| Checks | Cut-volume conservation, connector Boolean volume, closed connected output meshes, assembly intersections, nominal envelope and orientation round trips |
| Fit coupon | Small pair built using the same connector parameters/backend |
| Review | Exploded views above and below, editable assembly `.blend`, geometry, transforms, source/artifact hashes and explicit evidence gates |
| Slicing | Real local Bambu CLI, resolved profiles, checked effective settings, same-color parts arranged together, all plate totals summed |
| Comparison | Split must meet configured savings and regression limits against every tested whole orientation |
| Approval | Export requires the exact current review ID; edited geometry, previews, sources or slice evidence invalidate approval |
| Export | Print-oriented STLs, colored geometry-only assembly 3MF, assembly manifest and guide |

Loose dowels allow cut faces to lie flat on the bed. An integral pin on that face
can lift the rest of the part above the bed and create supports again. Both
connector options remain physically uncalibrated until a representative coupon
is printed and tested. These are alignment joints, without a verified snap lock
or specified retention force.

## What remains unresolved

- Arbitrary surface paint, texture maps, interpolated triangle colors and Bambu
  negative-volume/modifier geometry are rejected with an explanation. They need
  evaluated volumetric segmentation; the importer never silently flattens colors.
- The first manual region representation is a plane or an already closed solid.
  A brush-selection UI, curved color seams and conversion of surface markings
  into closed solid partitions remain later extensions. Region semantics are
  confirmed as separate solid pieces; construction of their hidden boundaries
  still needs a segmentation implementation.
- A color-aware AMS baseline is required before claiming multicolor purge/time
  savings. Monochrome STL comparisons cannot establish those savings.
- Search is bounded planar search, not global optimization. Overhang area is only
  a heuristic; bridges, finish, strength, seam visibility, insertion path and
  assembly labor are not fully evaluated.
- Nominal 256 mm bounds do not account for the excluded bed region, brim, supports
  or purge footprint. Slicing and plate inspection remain necessary.
- No support-only mass is inferred from total filament. Missing support metrics
  stay unavailable. All reported times/masses are slicer estimates, not measured
  print performance. Printer operation is outside this package.

## Run locally

Use the repository environment with NumPy, trimesh and pytest, plus a local
Blender executable. Nothing is installed by these commands. macOS defaults point
to the discovered Blender and Bambu Studio applications. `prepare`, `search` and
`coupon` accept `--blender` for another executable. Output directories must be new.

Copy `examples/print_assembly_job.json` beside your model and set its source path.
The example connector dimensions are illustrative, **not a calibrated PLA fit**.

```sh
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly --help

# Resolve installed P1S/PLA profiles; enables supports for controlled comparison.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly profiles \
  --out scratch/p1s-pla-profiles.json

# Inspect the resolved process, material, bed and support settings first.
# Search starts from one uncut STL and proposes cuts automatically.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly search job.json \
  --profiles scratch/p1s-pla-profiles.json --max-candidates 3 \
  --out artifacts/my-assembly/search

# Or build exactly the cuts/interfaces specified in the job.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly prepare job.json \
  --out artifacts/my-assembly/review

# Same geometry backend, representative connector pair for physical testing.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly coupon job.json \
  --out artifacts/my-assembly/coupon

# A later slice evaluation changes the approval ID because its evidence changed.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly slice \
  artifacts/my-assembly/review/review.json --profiles scratch/p1s-pla-profiles.json

# Run only after reviewing the images, cuts, connectors, gates and limitations.
PYTHONPATH=src .venv/bin/python -m blender_core.print_assembly export \
  artifacts/my-assembly/review/review.json --approve CURRENT_REVIEW_ID \
  --out artifacts/my-assembly/approved
```

`search` writes `search.json` with all feasible previews, rejected candidates and
the selected review path. Without profiles it lists geometry candidates and
retains the intact option pending slice evidence. With profiles, it recommends
splitting only when the actual estimates meet the configured criteria. Default
criteria require at least 5% improvement in time or total filament, with no
regression in the other. An unsuccessful search preserves the intact option.

The supported profile file is an object with `machine`, `process` and `filament`
full JSON profiles. Unresolved inheritance is rejected. The profile resolver
reads installed profile inheritance and include fragments; review its result
before using it for an actual model. Machine, nozzle and material must match the
job. Supports must be enabled when evaluating support-reduction candidates.

## Manual cut/color contract

Each manually marked color region represents a separate closed solid component.
The segmentation stage must preserve the assembled outer shape and the marked
surface boundary, create non-overlapping component volumes, and provide a
removable mating interface for every separated component. Check the resulting
components independently for closed topology, feasible connectors and print
orientation. Present uncertain internal partitions for review before export.
These are acceptance requirements for the remaining segmentation stage; the
current implementation satisfies them only for the supported planar cuts and
already closed source solids.

An arbitrary plane has `origin_mm` and a nonzero `normal` in assembled coordinates.
The negative side satisfies `dot(point - origin, normal) <= 0`. With integral
pins, the negative part carries the pins and the positive part receives sockets.
With loose dowels, both parts receive sockets and each dowel is an additional
printable part. Two or more spaced pins prevent unconstrained rotation, but do
not establish any particular holding force.

`radial_clearance_mm` is the socket-radius-minus-pin-radius allowance. Diametral
clearance is twice that value. `root_mm` is lower-side embed/engagement;
`engagement_mm` is upper-side engagement. `axial_clearance_mm` adds socket depth.
`min_wall_mm` reserves material around and beyond each socket using a full-solid
containment test. None of these checks measures physical fit or layer strength.

For imported 3MF, each instantiated mesh is named `<source-id>_001`, `_002`, etc.
Use `inspect-3mf` to list them before defining joints. Specify explicit interfaces
using `negative`, `positive`, `origin_mm` and `normal`. Multi-part export is
blocked until every part is connected to the assembly by a generated joint.
The generic exported assembly 3MF retains colors and assembly coordinates; it is
not a configured Bambu print project. STLs retain print orientation; the manifest
records the inverse transform needed to return each part to assembly position.

## Acceptance and verification

```sh
.venv/bin/python -m pytest tests/test_print_assembly.py -q
```

The suite executes real Blender geometry when Blender is available and otherwise
marks those tests skipped. It checks actual pin-tip/socket-floor rings, dimensions,
STL topology, colored assembly round trips, nested 3MF transforms, invalid meshes,
thin interfaces, missing metrics, simulated metrics, stale artifacts and exact
approval. Unit comparison fixtures are explicitly test data; they are not slice
evidence for a real job.

The implementation was also exercised with local Bambu Studio 02.08.02.61 and
Blender 5.2.2 LTS. Task-owned evidence is under
`artifacts/print-assembly-framework/verification/`. These fixtures do not qualify
an unseen user model or establish physical fit.

The final verification run passed 46 tests and 26 subtests across the new suite
and adjacent modeling/skill checks. One existing opt-in Blender smoke test was
skipped; the new tests themselves executed real Blender and Bambu Studio.

| Fixture | Actual slicer decision |
| --- | --- |
| Support-free 40 × 30 × 24 mm block | Keep intact; tested splits did not meet the savings/regression limits |
| 96 mm three-axis cross with loose dowels | Recommend the tested split, pending approval |

For the cross, the best time among six whole orientations was 5,021 seconds;
the lowest whole-model filament estimate was 25.41 g. The split parts and two
dowels, arranged in one same-color job, were 2,786 seconds and 20.88 g. These
are approximately 44.5% less estimated time and 17.8% less total filament versus
the respective best whole-model values. This does not measure support-only mass,
assembly labor or physical print performance. All seven slice jobs passed the
effective-setting and model-count checks. Evidence, profiles, source geometry,
code fingerprints and the pending review are in
`artifacts/print-assembly-framework/verification/final_support_review/` and
`artifacts/print-assembly-framework/verification/verification_summary.json`.
