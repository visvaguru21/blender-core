# ShapeLex automated QA — 15 October 2026

> Follow-up: all original nine issue groups, plus two defects discovered during retesting, are resolved. See the [current fix report](../fixes-2026-10-15/REPORT.md). The results below are the preserved baseline.

This pass tests the delivered local editor and records issues for subsequent fixes. Application source was not changed. The incremental build ran in an isolated copy; ordinary unit tests rebuilt identical published content as part of their fixtures.

**Outcome:** nine confirmed issue groups, including application defects, test-fixture maintenance and build/cache problems. The release suites are not green. All delivered default geometry and raster files passed the separate integrity audit.

## Suite results

| Check | Observed result | State | Evidence |
|---|---|---|---|
| Python regression | 220 tests; 12 failure records and one error; 425.44 seconds | FAIL | [Log](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/python-tests.log) |
| JavaScript regression | 10/11 pass; original failure expects 37 categories | FAIL | [Log](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/javascript-tests.log) |
| Existing browser suites | Fonts, extra routes/screenshots and real offline flows pass. Main suite stops at its obsolete 1,173-term expectation. | FAIL overall | [Results](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/browser-suite-results.json) |
| Diagnostic continuation | Current-count copy completes all 38 category checks before a stale surface-wording assertion. A follow-up with those expectations adapted completes clipboard, details and theme persistence. Original tests remain unchanged. | PASS within documented adaptations | [First continuation](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/browser-main-current-count.log), [Remaining flow](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/browser-main-tail.log) |
| New desktop features | All 18 locking family filters; locking detail/copy/zoom; review picture filters; reference reading; no uncaught errors | PASS | [Results](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/new-features-browser.json) |
| Mobile and responsive | 320/390 px overflow; 768/1024/1440 px pass. The four mobile routes otherwise have no selected Axe violations. | FAIL layout | [Widths](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/keyboard-and-responsive.json), [Route audit](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/mobile-audit.json) |
| Keyboard | Skip-link focus, slash search, command copy, command detail and Escape close pass | PASS | [Results](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/keyboard-and-responsive.json) |
| Delivered geometry/render integrity | 1,027 actual STLs reloaded; source/artifact identities, topology, winding, bounds, volume/area and nonempty render passes checked; zero failures | PASS | [Per-model report](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/delivered-artifact-audit.json) |
| Published files | All 1,027 downloadable STLs match source exports; 2,632 raster files match expected sizes/formats/hashes | PASS | [STLs](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/published-downloads-audit.json), [Raster audit](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/delivered-artifact-audit.json) |
| Render style and feature anchors | Existing flat-fill/outline and visible-anchor checks pass against delivered files | PASS | [Flat styles](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/flat-render-styles.json), [Style/anchor checks](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/render-style-anchors.log) |
| Incremental build | Only geometry manifest rewrites when using the legacy entry point; tested outside the live app | FAIL | [Log](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/incremental-build.log), [Copy identity](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/incremental-result.json) |
| Dependency security | npm audit reports zero known vulnerabilities | PASS for this audit | [Audit](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/dependency-audit.json) |
| Quiet full Lighthouse | Performance 94; accessibility 97; best practices 100; SEO 100. All meet the configured 90 gate. | PASS scores; warnings remain | [Full report](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/lighthouse-quiet-full.json) |

Python failure records include repeated subtests within a method; they are not a count of independent product defects. The 10 mm pinned drive matches its authored dimensions and has the correct cavity and central post: [direct check](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/tamper-drive-current-fixture.json).

## Prioritized fix queue

| ID | Priority | Issue | Evidence / next step |
|---|---|---|---|
| QA-001 | P1 | Five native-rendered models lose required section insets | eye-bolt, parallel-pipe-thread, round-thread, thumb-screw and u-bolt have no sectionView. The dense-thread section test fails on round-thread. **Next:** Bring native anchor/section generation into parity with the CPU renderer, rebuild these images/plates and rerun section tests. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/section-coverage-audit.json) |
| QA-002 | P1 | Navigation forces horizontal scrolling on narrow screens | At 320 px and 390 px viewport widths, home is 485 px wide. Home, locking, detail and review routes overflow at 390 px; the last navigation buttons extend beyond the viewport. 768/1024/1440 px checks pass. **Next:** Correct the narrow-screen navigation layout and rerun the four mobile routes plus responsive width checks. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/mobile-audit.json) |
| QA-003 | P1 | Outdated and incomplete fixtures block the release suites | Tests still assume 37 categories, 1,173 terms, 444 renders, footer y=1066, only four open surfaces, three dimensions on planar surfaces and a 12 mm pinned-drive head. Cache fixtures lack newly required source/geometry inputs; a private schematic check asserts an obsolete stroke width. Browser text expects “open surface patch” instead of the current equivalent wording. **Next:** Update fixtures to explicit current contracts without removing geometry, accessibility, cache or feature assertions. The authored 10×10×4 mm pinned drive and its cavity/post pass a direct probe. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/python-tests.log) |
| QA-004 | P2 | Active CAD kernel version is absent from the geometry fingerprint | The host uses cadquery-ocp-novtk 7.9.3.1.1. Identity queries cadquery-ocp instead. A diagnostic changing the active kernel distribution version leaves the source fingerprint unchanged. Current delivered files still pass integrity checks. **Next:** Fingerprint the actual installed kernel distribution/module version, invalidate affected caches deliberately and add a version-change negative regression. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/kernel-identity-probe.json) |
| QA-005 | P2 | Switching the batch and legacy build commands rewrites the manifest | The isolated incremental build fails because only manifest.json changes: 289 intentional vector entries are relabelled from “Intentional vector illustration” to “No reviewed exact builder is implemented for this variant yet.” Models, published assets and raster pairs are reused. **Next:** Use a shared manifest contract/serializer for both entry points and rerun the no-change build check in the isolated copy. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/incremental-build.log) |
| QA-006 | P2 | The new locking category has no qualifying alias regression example | After adapting only the stale category total in a diagnostic test copy, the all-category search regression reaches locking and fails because no primary locking entry supplies an alias/misspelling example. Canonical lock names and all 18 family filters work. **Next:** Author useful verified alternate names for locking mechanisms and add canonical/alias search regressions for the extension. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/search-current-category-count.log) |
| QA-007 | P2 | Visible labels do not match accessible names | Lighthouse reports eight label-content-name mismatches: the brand and visible “Copy name” controls whose accessible names omit that exact visible text. Selected serious/critical WCAG 2.1 Axe gates still pass. **Next:** Align visible and accessible names, hide decorative brand glyphs from assistive naming where appropriate, and rerun voice-control/accessibility checks. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/lighthouse-quiet-full.json) |
| QA-008 | P2 | Favorite controls are too small or too closely spaced | Lighthouse reports seven small touch targets; sampled favorite buttons measure 27×23 CSS pixels. **Next:** Increase effective target size/spacing without changing visual semantics, then rerun the target-size audit on mobile. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/lighthouse-quiet-full.json) |
| QA-009 | P2 | Embedded scene payload exceeds the configured aggregate budget | The test measures 19,855,336 bytes of embedded render imagery against a 10,485,760 byte budget. The catalogue has grown from 444 to 1,027 CAD images; this needs a scale-aware budget decision. Lighthouse also identifies about 620 KiB of avoidable image transfer, including 480×360 cards displayed as tiny category-collage thumbnails. **Next:** Measure per-image and first-view budgets, optimize thumbnail delivery/compression, and adjust the aggregate gate only with a documented scaling rationale. [Evidence](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/python-tests.log) |

### Affected inset examples

`eye-bolt`, `parallel-pipe-thread`, `round-thread`, `thumb-screw`, `u-bolt`. The mesh files are intact; the missing information is in rendered anchor/section metadata and the composed drawings.

## Performance run interpretation

The initial Lighthouse run scored 77/97/96/100, with LCP 6.0 seconds and 17 connection-reset messages. A later performance-only run scored 94, and the final quiet full run scored 94/97/100/100 with LCP 2.9 seconds and no console errors. Initial results overlap the broader test period and are not a clean standalone baseline. Preserve them as an investigation note, not a confirmed repeatable 77-point application defect. The final run still reports the label and touch-target issues above.

## Validation still requiring work

- Default artifact integrity is not proof of every vocabulary feature or all parameter combinations.
- The existing all-family regeneration test stops at a misclassified planar surface. The independent audit covers all delivered default artifacts but not exhaustive new-family min/default/max behavior.
- 1,153 imported terms still require human terminology/dimension/illustration review.
- No physical printing, slicing qualification or optional AI/cloud services were tested; this is an illustrative local dictionary.

## Reproduction and identity

Run from `/Users/visva/blender-core/projects/shapelex`. Individual commands and browser suite timings are in the result JSON files. The browser base URL was `http://127.0.0.1:4174/`.

```sh
node --test tests/*.test.js
python3 -m unittest discover -s tests -p 'test_*.py' -v
SHAPELEX_URL=http://127.0.0.1:4174/ node tests/browser_quality.mjs
SHAPELEX_URL=http://127.0.0.1:4174/ node tests/browser_routes_quality.mjs
SHAPELEX_URL=http://127.0.0.1:4174/ node tests/browser_offline_quality.mjs
node tests/browser_portable_fonts.mjs
python3 reports/testing-2026-10-15/audit_delivered_artifacts.py
```

The no-change test ran in `/Users/visva/blender-core/scratch/shapelex-full-test-20261015` to protect the live app. It can be reproduced there with `python3 scripts/assert_incremental_build.py`.

Catalogue SHA-256: `fe86dafe27aa5570ca67cf95221e157b41b7ad0dd389d986469a124fa45816de`. Individual source/STL hashes are retained in the artifact audit. Runtime: Python 3.14.5, Node v26.8.1.

Issue tracker data: [issues.csv](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/issues.csv) and [summary.json](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/summary.json).
