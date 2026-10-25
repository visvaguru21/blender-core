# ShapeLex production implementation — 15 October 2026

## Delivered source changes

- Added bounded, resumable parallel CAD generation and rendering, per-entry logs,
  atomic artifact promotion, source-aware worker refresh and a single completion
  command. Failures propagate; they do not overwrite previous committed evidence.
- Bound geometry evidence to transitive builder sources, parameters and package
  versions. Bound rendered images to exact STL hashes, geometry inputs and
  renderer code. Rendering-only identity changes do not invalidate CAD records.
- Implemented distinct geometry for the remaining freeform/lattice, jewelry,
  texture, joinery, power-transmission, spring and hardware examples. Corrected
  disconnected, intersecting and invalid earlier examples exposed by production
  generation. Examples are illustrative CAD, not qualified hardware designs.
- Added portable native Blender discovery (or `SHAPELEX_BLENDER`) and CI production
  stages with retained failure logs.
- Added exact-STL native Blender rendering for dense meshes. It uses the shared
  technical colors/cameras and separate float depth/normal passes, then derives
  silhouette and line-art outputs. No geometry simplification or proxy is used.
- Replaced 98 generic scale/reference sample labels with authored inputs. Added
  dimension-driven conceptual continuity, topology and projection diagrams.
- Added width-aware plate footers and resumable parallel full/card raster export.
- Corrected planar-surface annotations to omit nonexistent thickness. Added a
  persistent plate-layout report with per-entry failures and composition progress.
- Bundled the missing math-symbol font with its OFL license, pinned upstream
  revision and file hashes; updated browser/raster fallback stacks and glyph
  measurement so the angle and parallelism symbols remain portable offline.
- Added family reading references, picture-readiness filters in the review queue
  and an editorial readiness report/CSV. Imported drafts remain unapproved.

## Evidence and outstanding work

The current counts and per-entry states are generated in
[IMPLEMENTATION-INVENTORY.md](IMPLEMENTATION-INVENTORY.md) and
[IMPLEMENTATION-BACKLOG.csv](IMPLEMENTATION-BACKLOG.csv).
Production stage results are recorded in `pipeline/output/completion-report.json`;
geometry and render results are in `pipeline/output/geometry/batch-report.json`
and `render-batch-report.json`. Each model/render record contains source and
artifact hashes; failed jobs have individual logs.

Production exports require valid BREP, appropriate closed/open STL topology,
consistent winding, finite measurements, envelope agreement and bounded
BREP-to-STL volume/area difference. Render production requires matching inputs,
actual image passes and nonempty auxiliary content. These checks were executed
as part of generating deliverables. They are not a full functional regression,
expert terminology review or physical fit/print qualification.

Full geometry, UI, accessibility, offline and release regression suites remain
deferred at the user's request. The 1,153 imported draft decisions require human
review. Local delivery is the selected scope; optional remote identification,
AI styling and public hosting remain excluded.

## Actual production result

| Stage | Observed output | State | Evidence |
|---|---|---|---|
| CAD export | 1,027 current models; zero failed exports | PASS | `pipeline/output/geometry/batch-report.json`; individual `geometry.json` records |
| Model rendering | 1,027 current complete render sets | PASS | `pipeline/output/geometry/manifest.json`; individual render records |
| Plate composition | 1,316 SVG masters; annotation placement passed for 1,027 CAD entries | PASS | `public/data/plate-coverage.json`; `pipeline/output/plate-layout-report.json` |
| Display image export | 1,316 full-size plus 1,316 card WebP images | PASS | `public/data/raster-manifest.json`; per-entry raster records |
| Readiness inventory | Zero pending model generation/rendering and zero generic parameters | PASS | `public/data/review-readiness.json`; editorial CSV |

Production completion: `2026-10-15T05:24:04.513458+00:00`. The readiness report retains 1,153 pending human content decisions. Full regression testing was deferred, as requested.

Runtime: Python 3.14.5, build123d 0.11.1, cadquery-ocp-novtk 7.9.3.1.1, trimesh 5.0.0, Pillow 12.3.0, fonttools 4.63.0, Blender 5.2.2 LTS. The `cadquery-ocp` distribution name is unavailable on this host; the installed kernel package is `cadquery-ocp-novtk`.

Aggregate catalogue SHA-256: `fe86dafe27aa5570ca67cf95221e157b41b7ad0dd389d986469a124fa45816de`. Per-model and per-render input/output hashes are in their individual records. Raster source/output hashes are in the raster manifest.

## Subsequent automated QA

[Automated QA and prioritized fix queue](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/REPORT.md) was produced after this build. Its failures and limitations supersede any inference that successful production alone establishes a release pass.
