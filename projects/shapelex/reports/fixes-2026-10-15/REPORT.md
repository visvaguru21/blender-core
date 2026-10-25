# ShapeLex fixes and regression results — 15 October 2026

**Outcome: all 11 confirmed issue groups are resolved and their final checks pass.** This closes the original nine-item queue and two additional defects found while retesting. The original audit and failed diagnostics are preserved.

## Fixes

| ID | Issue | Final result |
|---|---|---|
| QA-001 | Missing cutaway sections | PASS — Native drawings derive section contours and anchors from the measured STL; all five affected drawings were rebuilt. |
| QA-002 | Phone navigation overflow | PASS — Navigation and toolbar controls wrap; home, locking, detail and review fit all five tested widths from 320 to 1440 px. |
| QA-003 | Stale and incomplete regression fixtures | PASS — Updated current catalogue contracts while retaining feature/topology/cache assertions. Every supported default now gets a fresh independent export check, including intentional open surfaces. |
| QA-004 | Missing CAD-kernel cache identity | PASS — Fingerprint both OCP distribution providers and the loaded module version; version-change negative tests pass. All models were rebuilt with the corrected identity. |
| QA-005 | Manifest changes between build commands | PASS — Batch and legacy generation share one manifest contract, preserving vector reasons and ordering. The real no-change build retains all hashes and timestamps. |
| QA-006 | Missing locking aliases | PASS — Added five useful alternate names to source and locking import definitions, with exact top-result regressions. Draft approval status is preserved. |
| QA-007 | Visible and accessible names disagree | PASS — The brand uses its native visible name, and card copy names include the visible Copy name wording. |
| QA-008 | Small favorite and copy targets | PASS — Card actions have at least 44×44 px targets with spacing and wrapping. |
| QA-009 | Image-delivery overhead and obsolete scene budget | PASS — Tiny collages receive 160×120 derivatives. The build enforces documented CAD/vector averages, per-plate limits, font limits and a thumbnail ceiling; full images retain their resolution and quality. |
| QA-010 | Deburr ignores authored edge-break size | PASS — Found by the expanded fresh-export test. The example now makes the specified 45-degree chamfer; independent BREP/STL volumes and setback measurements pass at 1.2 and 1.8 mm. |
| QA-011 | Local server drops image-request bursts | PASS — Browser diagnostics reproduced connection resets and empty images. The accept queue is now 128 instead of 5. A real 32-connection test passes, its old-queue negative control exposes the failure, and all browser suites pass after restart. |

## Final validation

| Check | Result | Evidence |
|---|---|---|
| Python | 229 tests pass: 90 geometry, 137 other regressions, 2 server-burst checks | [Geometry](python-geometry.log), [remaining](python-remaining.log), [server](QA-011-regression.log) |
| Fresh default exports | All 1,027 supported defaults rebuilt and independently reloaded, with parameter records, bounds, winding and volume/area assertions | [Geometry log](python-geometry.log) |
| JavaScript | 12/12 pass | [Log](javascript-tests.log) |
| Browser | All 7 suites pass: fonts, main flows/all 38 categories, additional routes, offline, 20 responsive cases, accessible controls, thumbnail delivery | [Suite results](browser-suite-results.json) |
| Actual delivered files | 1027 STLs, 3948 WebPs, 1027 downloads; zero failures | [Per-artifact audit](delivered-artifact-audit.json) |
| Incremental rebuild | All 16,711 geometry and published files retain hashes and timestamps | [Log](incremental-build.log) |
| Quiet Lighthouse | Performance 94; accessibility 100; best practices 100; SEO 100 | [Full report](lighthouse.json) |

## Image delivery and drawing inspection

Category collages use 222,562 bytes across 151 unique thumbnails instead of 1,276,326 bytes of card images: **83% less**, saving 1,053,764 bytes for the complete set of category collages. This is an asset comparison, not a claim that every collage image is transferred in the first viewport. [Browser measurement](browser/image-delivery.json).

The 480×360 card images, 1600×1200 full rasters and SVG masters retain their intended roles. All three raster sizes are checked against source hashes and cached for offline use. The scale-aware SVG ceilings and rationale are documented in [ASSET_BUDGETS.md](../../docs/ASSET_BUDGETS.md); [actual budget measurements](../../public/data/asset-budget.json) pass.

The rebuilt round-thread raster was visually inspected: its mesh-derived hatched cutaway and drawing text are present. Phone home and cotter-pin detail screenshots were also inspected for navigation, clipping and readability: [home](browser/home.png), [detail](browser/i-cotter-pin.png).

## Evidence boundaries

- The first fresh geometry run discovered QA-010 while production rendering was still finishing; it also observed a transient pending-render manifest. Those diagnostics are retained in `python-geometry-before-QA010.log`. The subsequent complete 90-test geometry run passes against the completed build.
- The first browser pass reproduced request resets. `browser-before-server-fix/` retains those failures; the final seven-suite run uses the restarted server with the corrected queue.
- Geometry verification covers every supported default plus the existing focused parameter and feature regressions. It does not exhaustively prove every parameter combination or every term’s semantic/standards accuracy.
- 1,153 imported entries still need human terminology, dimension and illustration review. No bulk approvals were made.
- This is the selected local illustrative dictionary. No physical print qualification, optional cloud identification or AI styling is claimed.

## Reproduction

Run `node --test tests/*.test.js`, `python3 -m unittest discover -s tests -p "test_*.py" -v`, and `SHAPELEX_URL=http://127.0.0.1:4174/ npm run test:browser` from the project directory. The final Python coverage was executed in three disjoint groups, as shown above. The no-change build ran in the task-owned copy `/Users/visva/blender-core/scratch/shapelex-full-test-20261015` using `python3 scripts/assert_incremental_build.py`.

Catalogue SHA-256: `cab94becf6d8cbf3fa3858d2cdec4f83a6b59488cb78282a6b310f3f33010d8f`. The live site is [ShapeLex](http://127.0.0.1:4174/).

Machine-readable results: [summary](summary.json), [resolved issues](issues.csv). The [original QA report](../testing-2026-10-15/REPORT.md) records the baseline.
