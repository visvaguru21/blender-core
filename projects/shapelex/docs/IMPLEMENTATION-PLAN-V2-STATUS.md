# ShapeLex implementation plan v2 status

This is an evidence-based status audit of
`/Users/visva/Downloads/3d-shape-vocabulary-library-IMPLEMENTATION-PLAN-v2.md`.
“Adapted” means the requirement is met by the local static web editor using a
different implementation than the plan's example stack. “Partial” means
implementation or evidence remains outstanding. The imported catalogue rows
remain drafts until a qualified person reviews their content.

## Requirement audit

| Plan section | Status | Current evidence and remaining work |
|---|---|---|
| 1. Requirement | Implemented | Static, tool-neutral visual catalogue; one plate and copy action per term. Draft content is clearly labelled. |
| 2. Changes from v1 | Implemented | One canonical name, hidden tool aliases, no prompt builder, offline web editor. |
| 3. Defaults | Implemented | Millimetre samples, local-first static app; user selected the local web editor. |
| 4. Product definition | Implementation and regression complete; review pending | Search, copy, uniform plates and the local application are implemented and pass the current automated checks. Imported content approval remains pending. |
| 5. Naming policy | Partial | Naming rules and conflict decisions exist; the full imported vocabulary has not had expert terminology review or a complete standards bibliography. |
| 6. Architecture | Adapted | Static catalogue, local review API and deterministic build under `scripts/` and `pipeline/`; optional cloud identification is omitted. |
| 7. Technology stack | Adapted | Uses browser JavaScript and Python rather than the proposed React/TypeScript and pnpm stack; equivalent local workflows are present. |
| 8. Repository structure | Adapted | Plan's content, web, geometry, render, tests and public assets exist in this project with a flatter layout. |
| 9. Content schema | Adapted | `schema/entries.schema.json` is generated from the taxonomy, validates the canonical YAML at build time, and is mapped to the source in `.vscode/settings.json`. The existing Python validator keeps cross-entry checks for code prefixes, naming conflicts and symmetric confusion links; the proposed Zod package is replaced by JSON Schema. |
| 10. Taxonomy | Implemented | All 37 original categories are present; the new locking extension adds category 38. |
| 11. Master catalogue | Partial | All 1,163 plan rows plus 10 existing terms are represented; 143 new locks bring the total to 1,316. There are 1,153 drafts awaiting review. |
| 12. Confusion groups | Implemented | Authored confusion data is integrated and tested for symmetric references and comparison routes. |
| 13. Catalogue plate | Implemented and built | All 1,316 entries have a common plate source. The production build contains 1,027 measured CAD renders and 289 authored vector diagrams, with all 1,316 full/card/thumbnail raster sets. Actual counts are in IMPLEMENTATION-INVENTORY.md. |
| 14. Geometry-locked image pipeline | Implemented | All 1,027 registered CAD examples now have current generated records. Source/parameter/package identities and exact artifact hashes bind exports to evidence. Bounded batch jobs publish exact-STL CPU or native Blender render passes; the current image counts are in the inventory. |
| 15. Dimension and label overlay | Implemented | Measured envelope projections, selected named anchors, collision checks and overlay tests are in the plate builder. |
| 16. Frontend | Implemented | Local search, category/detail, A–Z, compare, favorites, review, print, keyboard copy and theme routes are implemented. |
| 17. Search | Implemented and tested | Current catalogue/category contracts pass; five locking alternate names have top-result regressions. Canonical/legacy searches and UI copy pass in the browser. |
| 18. Authoring at scale | Partial | Plan rows import as audited drafts, `npm run draft -- --category edge` prepares a bounded batch prompt, and local review is available. Human review of imported content remains; the local editor does not call an LLM. |
| 19. Optional backend | Intentionally omitted | No remote “describe it” or image-identification service; the local review API is loopback-only. |
| 20. Implementation phases | Implementation and regression complete; review pending | Local app, authoring, geometry, rendering, plate composition, raster delivery and resumable commands are implemented. Imported content review remains. |
| 21. Workflows | Implemented | Copy/search, adding a term, local review, comparison and category print flows exist. |
| 22. Testing and quality gates | PASS for executed automated gates | All 229 Python checks, 12 JavaScript checks and seven browser suites pass. Every supported default gets a fresh export check; all delivered models, images and downloads pass integrity checks. All 11 discovered issue groups are resolved in [the fix report](/Users/visva/blender-core/projects/shapelex/reports/fixes-2026-10-15/REPORT.md). |
| 23. Security | Implemented | Local review server is loopback-bound; validation, escaping and security regressions are included. |
| 24. Performance, accessibility, offline | PASS for executed gates | Quiet Lighthouse scores are 94/100/100/100. All 20 responsive route/width checks, accessible controls and offline checks pass. Category collages use 83% fewer image bytes; the local server handles request bursts without dropped images. |
| 25. Deployment and asset storage | Implemented for selected local option | Static assets, local serving and CI workflow exist. Public hosting and shared cloud storage are optional. |
| 26. Risks and mitigations | Partial | Draft labels and measured-versus-schematic reporting prevent unsupported CAD claims. Terminology and illustration review remains open. |
| 27. Appendix A examples | Implemented | Bezel, counterbore, fillet and stadium sample fixtures match their plan dimensions. |
| 28. Appendix B geometry/render | Implemented | Real production generation completed for all 1,027 CAD examples with no failed exports. Export integrity checks cover BREP validity, topology, bounds and volume/area agreement. Rendering publishes actual beauty, silhouette, depth, line-art and camera-anchor artifacts. |
| 29. Appendix C plate composer | Adapted | Python SVG composition and raster export replace the proposed TypeScript composer; dimensions and collision checks are tested. |
| 30. Appendix D AI style pass | Intentionally omitted | AI styling is optional; no AI-rendered image is allowed to imply geometric evidence. |
| 31. Appendix E frontend skeletons | Implemented | Equivalent copy, shortcut, search and route behavior is in `app.js` and `search.js`. |
| 32. Appendix F drafting prompt | Adapted | `scripts/draft_batch.py` prepares a category or ID batch prompt from the local schema and trusted IDs. It prints to stdout and never writes or approves generated YAML. |
| 33. Appendix G commands | Adapted | `package.json` scripts and README document build, serve, geometry and test workflows using npm/Python. |
| 34. Appendix H naming sources | Partial: editorial work remains | Naming decisions and a category-linked reference library are available in content/reference-library.yaml and the review UI. A complete per-term authoritative terminology audit still requires review. |

See [the current implementation batch](IMPLEMENTATION-BATCH-2026-10-15.md) for
the original implementation changes and assumptions. Current regression evidence is linked below.

## Current implementation phase

Required local source paths are implemented for all 1,316 entries. Automated QA
has now run and the discovered issues are fixed; results and limitations are recorded in the current fix report. Production generation has
completed for all 1,027 registered CAD examples with no failed entries. The
remaining 289 entries are intentional conceptual vector illustrations, including
143 new locking mechanisms.

Current image, plate and raster production results are recorded in
[IMPLEMENTATION-INVENTORY.md](IMPLEMENTATION-INVENTORY.md),
[IMPLEMENTATION-BACKLOG.csv](IMPLEMENTATION-BACKLOG.csv) and
`pipeline/output/completion-report.json`. These reports use actual source and
artifact identities rather than registration counts alone.

- The 98 generic sample-dimension labels have been replaced with authored
  parameters. Conceptual diagrams remain clearly distinguished from measured CAD.
- Generation and rendering use bounded resumable workers, per-entry logs,
  atomic evidence commits and source-aware cache reuse.
- Dense models render their exact STL using native Blender; other models use
  the deterministic CPU renderer. No simplified proxy is substituted.
- Automated geometry, UI, offline, accessibility and release checks have now
  executed and pass. Eleven discovered issue groups are resolved, including the five missing native-renderer section insets, the authored Deburr edge break and local image-request bursts.
- The 1,153 imported drafts retain their human review requirement. Family
  reference links and a readiness backlog support that review; no bulk approval
  was performed.
- Local delivery is the selected option. Public hosting, cloud storage, remote
  identification and AI styling remain optional and excluded.

Automated regression success does not close the human-review requirement or prove all parameter combinations and vocabulary semantics. Historical results elsewhere in this document refer to older builds only.

## Latest QA

[Current fixes and passing regression results](/Users/visva/blender-core/projects/shapelex/reports/fixes-2026-10-15/REPORT.md). The [original audit](/Users/visva/blender-core/projects/shapelex/reports/testing-2026-10-15/REPORT.md) is preserved as baseline evidence.
