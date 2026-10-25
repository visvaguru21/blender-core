# ShapeLex

ShapeLex is a static, offline-ready visual dictionary of tool-neutral 3D shape
and feature names. It includes all 1,163 plan terms, earlier examples and the locking extension. Search a term,
inspect its uniform vector plate, and copy only its standard name.

## Run

From this directory, regenerate the catalogue and plates with Python 3.11+ and
the pinned project dependencies, then serve the generated `public/` folder with the included local server:

```sh
python3 -m pip install -r requirements.txt -r requirements-geometry.txt
npm ci
npm run build:complete -- --workers 4 --timeout 300
python3 scripts/serve.py --port 4173
```

Open `http://127.0.0.1:4173/`. The loopback-only server supports direct loads of category, detail, comparison, A–Z, favorites, review, and print routes. Normal catalogue use makes no external requests; the development review screen uses the local review API. The
service worker caches the app shell, catalogue and all 1,316 plates after the
first successful load, including the WebP card and category-thumbnail derivatives.

The home view includes category plate collages and recently viewed names. Use
`/`, `C`, `F`, and `Ctrl/⌘+K` for search, copy, favorite, and command search;
`Shift+Enter` in command search opens the selected detail. Card size and theme
preferences are saved in the browser. Categories and details have shareable
routes; confusion groups open the four-item comparison page, and category
pages can be printed as A4 plate sheets.

## Content workflow

- `content/entries.yaml` is the source catalogue; entries marked `draft-imported`
  still need human naming, sample-size and plate review.
- `scripts/import_plan_catalogue.py <plan.md> --write` imports missing master
  table rows as reviewable drafts and records alias conflicts in
  `content/plan-import-naming-decisions.md`, plus a row-count/hash audit in
  `content/master-catalogue-import.json`.
- `content/search-mappings.yaml` records the plan’s explicit tolerant-search
  examples and their ranked standard terms.
- `schema/entries.schema.json` is generated from the category taxonomy and is
  attached to `content/entries.yaml` in VS Code. `npm run build` validates the
  YAML against it before the cross-entry catalogue checks.
- `npm run draft -- --category edge --limit 25` prints a bounded drafting prompt
  for an existing batch. It never writes entries or approves content; every
  generated suggestion still needs a human review.
- `npm run new -- --category enclosure --name "Cable Gland"` previews a stable
  catalogue code and a marked draft entry. Add `--write` to append it; include
  `--definition` and repeat `--dimension LABEL=VALUE:UNIT` for authored values.
  New entries stay unpublished drafts until a reviewer approves their content.
- On a local server, `/review` provides a draft review queue. Approve/reject
  decisions are saved to `content/review-state.json` with a local reviewer and
  timestamp; the catalogue build merges that review metadata into its output.
  The review API is only available from the loopback-bound development server.
- `scripts/build_catalog.py` validates IDs, category codes, names and aliases,
  then emits `public/data/catalogue.json`, one SVG plate per entry and
  `public/data/plate-coverage.json` with the illustration level counts.
- `docs/IMPLEMENTATION-PLAN-V2-STATUS.md` maps the plan's numbered sections
  and appendices to current implementation evidence and outstanding work.
- All 33 curve plates use deterministic sampled SVG paths driven by every
  listed sample dimension, with control points and offset curves called out
  where applicable. These remain illustrative diagrams rather than measured
  CAD solids.
- The plates are deterministic SVG diagrams. They are labelled as illustrative
  sample dimensions and do not claim CAD-kernel or manufacturing validation.
  Imported draft plates also show “DRAFT SCHEMATIC · NOT MEASURED CAD”.
- Every plate master uses one 1600 × 1200 SVG canvas with a shared category/code
  header, viewport and sample/definition footer. The coverage report separates
  measured CAD renders from procedural schematics.

The catalogue contains 1,316 unique terms across 38 categories: all 1,163 plan
rows, 10 earlier terms and 143 new locking mechanisms. The 1,153 draft records
remain pending review of terminology and illustrations. The locking category
includes 32 related existing terms, giving 175 members in 18 mechanism families.

For current source coverage and remaining work, see
[the implementation inventory](docs/IMPLEMENTATION-INVENTORY.md) and
[per-entry backlog](docs/IMPLEMENTATION-BACKLOG.csv). Refresh these with
`npm run implementation:inventory`; this only inspects source and manifests.
It does not build geometry, run tests or approve content.

The implementation covers 1,027 CAD examples and 289 authored vector diagrams,
including 143 new locking mechanisms. Current generated model and image counts
are recorded in `docs/IMPLEMENTATION-INVENTORY.md`; these counts are computed
from matching source and artifact hashes. The 1,153 imported drafts retain their
human review requirement. The 15 October regression fixes resolve the original nine issue groups and two additional defects: 229 Python checks, 12 JavaScript checks and all seven browser suites pass. Lighthouse scores are 94/100/100/100. See [the current fix report](reports/fixes-2026-10-15/REPORT.md). Historical checks below describe earlier builds only.

To resume all production stages without discarding current artifacts:

```sh
npm run build:complete -- --workers 4 --timeout 300
```

This generates missing/current-source CAD, renders the exact STL geometry,
composes the catalogue plates, exports full/card/thumbnail images and writes the inventory
and content-review backlog. Completed entries are reused only when source and
artifact hashes match. Each failed job is recorded with its own log; a failed
stage stops the completion command. Production integrity checks run during
export; this command does not run the test suites.

Use `--skip-generation` to resume downstream stages after a completed CAD batch.
Large meshes use the installed headless Blender renderer; smaller meshes use
the deterministic CPU renderer. Set `SHAPELEX_BLENDER` to an installed executable
when it is not on the executable search path or in the standard macOS location. Both publish measured camera anchors and
separate silhouette, depth and line-art artifacts. Generation and rendering have
bounded worker counts and per-job timeouts.

The review page can filter ready model images, reference diagrams and pending
model images. Family reference links are reading aids, not per-term standards
approval. `npm run content:readiness` exports an editorial handoff without
creating approval decisions.

The geometry pipeline exports STL, independently reloads it, measures solid
volume or open-surface area and bounds, and records input/artifact hashes.
Surface illustrations have zero thickness; sampled patches, nodal periodic
surfaces and finite subdivision meshes explicitly describe their approximation.
The renderer produces fixed-camera beauty, silhouette, depth, line-art and
projected dimension anchors, using Blender or a deterministic CPU fallback.
The plate composer requires matching evidence, checks annotations against
silhouette masks, and marks unsupported illustrations as schematic.

Browser checks covered search, a 60-term
category, comparisons, the Bezel detail, keyboard skip-link focus, catalogue
virtualization, and visible text contrast in both themes. There were no text-box
collisions or contrast failures in those checks. The Witness extensions and
feature-label leaders are not included in the line collision check. CI now runs
Playwright checks the home, gzip delivery, alias ranking and keyboard copy,
compares clean-load screenshots, and runs Axe WCAG 2.1 A/AA checks on all 37
category pages, the Bezel detail in both themes, A–Z navigation, favorites,
print, and the local review queue. The A–Z scan is bounded to its navigation and
first entry group because the page contains 1,316 names. The comparison picker
is checked for associated labels and visible terms; comparison and every added
route also get a clean-reload screenshot comparison. A Lighthouse gate requires
90 or higher for performance, accessibility, best practices and SEO. Full
cross-route pixel-drift baselines and expert content/visual sign-off remain
pending. Browser and Lighthouse packages
are pinned in `package.json` and `package-lock.json`. To run those checks locally,
run `npm ci`, `npx playwright install chromium`, and start the local server on port
4173; then run `npm run test:browser` and `npm run test:lighthouse`. The
plan's 37
category targets sum to 1,160 terms, its master list contains 1,163 rows, and
its headline says roughly 1,050. The master list is used as the import target;
the discrepancy remains recorded here. Rebuild
geometry, render, then build the catalogue to refresh the links:

```sh
python3 -m pip install -r requirements.txt -r requirements-geometry.txt
python3 pipeline/geometry/generate.py
python3 pipeline/geometry/render.py
python3 scripts/build_catalog.py
```

`render_passes.py` uses the exact stored Blender camera and measured STL mesh
to produce deterministic grayscale depth and line-art passes. These auxiliary
passes run after Blender beauty/mask rendering and can also be regenerated
without Blender when beauty, mask and camera anchors already exist.

The catalogue build also emits a deterministic gzip copy of its JSON data. The
local server negotiates that representation with browsers that accept gzip;
the browser still receives the same decoded catalogue.

Geometry artifacts and measurements are written to
`pipeline/output/geometry/`; the static build copies supported STL files into
`public/geometry/` and embeds the corresponding renders in their offline plates.

All 22 polyhedron entries have measured models, including the snub cube. Tests
check the Archimedean solids' vertex/edge/face counts, equal edge lengths,
regular face areas and common circumradius. The truncated cube and
rhombicuboctahedron use their uniform constructions; truncation retains full
coordinate precision so planar pentagons and hexagons remain single faces.
The trapezohedron is the polar dual of a regular pentagonal antiprism and has
ten congruent kite faces. The geodesic dome clips the measured sphere at its
equator and has exactly half its volume. Its illustrative Edge value refers to
the shorter uncut sphere strut; the equator splits some other struts.

All 28 section entries also have measured models. The 24 newly dimensioned
examples include channels and lips, hollow rectangular/circular/elliptical
stock, solid bars, a rail, trapezoidal corrugation, a sigma section, slotted
strut channel, and T-slot/V-slot extrusion examples. These are illustrative
profiles, not commercial stock sizes. Tests reload every new STL, compare
volume with independent cross-section formulas, probe openings and slots,
and exercise changed lengths and infeasible coupled dimensions.
Section plates use a principal orthographic view so their cross-sections are
visible, with X/Y dimension callouts; stock length stays in the sample footer.
Other models use a true isometric camera with equal projection of all three
axes (45-degree azimuth and 35.264-degree elevation).

The complete standalone-solid category has measured models, including the
triaxial ellipsoid, capped analytic hyperboloid, asymmetric ovoid and pointed
onion dome. The latter two are explicit illustrative constructions. Volume
checks use independent formulas and adaptive BREP integration; this avoids the
default kernel mass integration's error on transformed ellipsoid surfaces.

Geometry records identify source parameters, generator code and CAD library
versions. Render records identify the source STL and hash all five evidence
files. Changed or modified evidence is rejected by the catalogue build.
Unchanged geometry, renders and static assets retain both bytes and timestamps;
`npm run test:incremental` checks this through a complete repeat build.

The local review queue supports category batches. Decisions are bound to the
entry text, dimensions and actual plate bytes. A changed source or image needs
a fresh decision; stale browser submissions receive an explanatory conflict.
The service worker never caches review API requests. Approval records a human
decision and does not silently turn imported drafts into published entries.

The build exports a 1600×1200 full WebP, a 480×360 card WebP and a 160×120 category thumbnail for every SVG master.
Cards use the 480-pixel derivative; category collages use the 160-pixel thumbnail; details, printing and human review retain the
vector master. Raster exports use pinned resvg/Pillow versions and bundled
Inter, JetBrains Mono and a technical-symbol fallback, with OFL licences and
source hashes under `pipeline/compose/fonts/`. Host fonts are disabled.
SVG masters embed only the deterministic WOFF faces and glyphs each plate uses,
with renamed internal families and retained OFL metadata. Downloaded plates
preserve their typography without installed fonts or network requests.
Engineering-symbol annotation widths use the same bundled fallback fonts. A
verified local cache reuses subsets between builds. Scene budgets scale with CAD/vector entry counts and enforce individual limits, as documented in [ASSET_BUDGETS.md](docs/ASSET_BUDGETS.md). Font data is separately capped at 80 MiB and each complete plate at 512 KiB. `node tests/browser_portable_fonts.mjs` checks
actual browser metrics and identical standalone/image rendering offline. The
renderer losslessly decodes embedded CAD WebPs to PNG before rendering; tests
verify the actual geometry pixels survive in every measured model's full plate.
`npm run build:rasters` regenerates only changed derivative sets. The incremental build
gate also checks these image hashes and timestamps.

The ShapeLex GitHub Actions workflow runs the catalogue build, search tests,
Python content, review-server and measured-geometry tests, browser tests, Axe,
and Lighthouse when its files change. The full visual pixel-drift baseline and
manual expert review remain separate quality gates.

### Registered section insets

The plan example plates use an R3 rounded bezel housing with a shallow R2 display recess, a 60 × 40 × 12 mm counterbore coupon with the complete M6 depth callout, an R6 filleted 60 × 40 × 20 mm block, and a stadium with its true R8 radius callout. The fillet corner inset is a measured top view. Measured hole, recess, edge and corner plates include hatched principal-plane sections cut from the same final STL as the main view. The inset records its plane coordinate and source mesh hash; hidden cavities and far-side spotfaces retain their actual walls and voids. The main dimensions avoid the inset. Measured 2D shapes and section profiles use a top orthographic view with pale-orange fill and in-plane dimensions. Other schematic plates remain illustrative.

Generic external and internal threads, a left-hand thread and a threaded rod now use actual rotating V profiles, with independent pitch, handedness, crest/root and exported-volume checks. Their illustrative truncations do not designate an ISO thread or calibrated fit. Specialized standards and several fastener blanks still need complete thread details.

The final 18 planar entries now have bounded CAD profiles: oval, ovoid, rounded triangle, five- and six-point stars, heart, teardrop, keyhole, superellipse, squircle, trefoil, quatrefoil, lobed and scalloped outlines, a 2D gear, arbelos, salinon and rounded polygon. Together with the earlier circular, curved and polygonal regions, all 60 of 60 planar entries have measured geometry. Smooth freeform outlines use deterministic samples with a declared chord-error bound below 0.01 mm; exported meshes are independently checked for closed winding. Flat shapes and structural sections share a 40 mm reference frame; larger authored regions expand the frame to avoid clipping.

## Locking mechanism library

Open `/c/locking` for 175 mechanisms organised by holding and release principle.
Filter the 18 families, search descriptions such as “twist lock” or “snap lock”,
and open details for release actions, distinguishing features and related terms.
The 143 new plates are conceptual SVG/WebP references, not dimensioned CAD.

- Authoring source: `content/locking-library.yaml`.
- Import: `npm run import:locks` (idempotent; canonical codes stay stable).
- Local publication: `npm run publish:locks` after importing.
- Scope and family coverage: `docs/LOCKING-LIBRARY.md`.

Scoped publication retains the previous CAD snapshot and stages only the locking
extension. It does not publish the pending geometry implementation batch or
replace the strict full-build checks. The full build and regression checks have now passed; human content review remains pending.
