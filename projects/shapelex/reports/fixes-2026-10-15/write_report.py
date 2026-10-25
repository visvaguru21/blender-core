"""Summarize completed fixes from final evidence, preserving the initial QA report."""
from pathlib import Path
import csv,hashlib,json,re
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
read=lambda p:json.loads((ROOT/p).read_text())
counts=[]
for filename in ('python-geometry.log','python-remaining.log','QA-011-regression.log'):
    log=(OUT/filename).read_text()
    assert re.search(r'\nOK\s*$',log),filename
    counts.append(int(re.findall(r'Ran (\d+) tests?',log)[-1]))
js=(OUT/'javascript-tests.log').read_text()
assert 'fail 0' in js
browsers=json.loads((OUT/'browser-suite-results.json').read_text())
assert len(browsers)==7 and all(r['exitCode']==0 for r in browsers)
audit=json.loads((OUT/'delivered-artifact-audit.json').read_text())
assert audit['modelFailures']==0 and not audit['rasterFailures'] and not audit['publishedDownloadFailures']
incremental=(OUT/'incremental-build.log').read_text()
assert 'Incremental build passed:' in incremental
lighthouse=json.loads((OUT/'lighthouse.json').read_text())
scores={name:round(lighthouse['categories'][name]['score']*100) for name in ('performance','accessibility','best-practices','seo')}
assert all(score>=90 for score in scores.values()),scores
image=json.loads((OUT/'browser/image-delivery.json').read_text())
budget=read('public/data/asset-budget.json')
inventory=read('pipeline/output/implementation-inventory.json')
fixes=[
('QA-001','P1','Missing cutaway sections','Native drawings derive section contours and anchors from the measured STL; all five affected drawings were rebuilt.','pipeline/geometry/render_blender.py','QA-001-current-sections.json; python-remaining.log'),
('QA-002','P1','Phone navigation overflow','Navigation and toolbar controls wrap; home, locking, detail and review fit all five tested widths from 320 to 1440 px.','styles.css','browser-responsive_quality.log; browser/results.json'),
('QA-003','P1','Stale and incomplete regression fixtures','Updated current catalogue contracts while retaining feature/topology/cache assertions. Every supported default now gets a fresh independent export check, including intentional open surfaces.','tests/','python-geometry.log; python-remaining.log; javascript-tests.log; browser-quality.log'),
('QA-004','P2','Missing CAD-kernel cache identity','Fingerprint both OCP distribution providers and the loaded module version; version-change negative tests pass. All models were rebuilt with the corrected identity.','pipeline/geometry/artifact_identity.py','QA-004-regression.log; geometry-rebuild.log; delivered-artifact-audit.json'),
('QA-005','P2','Manifest changes between build commands','Batch and legacy generation share one manifest contract, preserving vector reasons and ordering. The real no-change build retains all hashes and timestamps.','pipeline/geometry/geometry_manifest.py','incremental-build.log; QA-005-regression.log'),
('QA-006','P2','Missing locking aliases','Added five useful alternate names to source and locking import definitions, with exact top-result regressions. Draft approval status is preserved.','content/entries.yaml; content/locking-library.yaml; scripts/import_locking_library.py','javascript-tests.log'),
('QA-007','P2','Visible and accessible names disagree','The brand uses its native visible name, and card copy names include the visible Copy name wording.','index.html; app.js','browser-accessibility_controls.log; lighthouse.json'),
('QA-008','P2','Small favorite and copy targets','Card actions have at least 44×44 px targets with spacing and wrapping.','styles.css','browser-accessibility_controls.log; lighthouse.json'),
('QA-009','P2','Image-delivery overhead and obsolete scene budget','Tiny collages receive 160×120 derivatives. The build enforces documented CAD/vector averages, per-plate limits, font limits and a thumbnail ceiling; full images retain their resolution and quality.','scripts/export_rasters.py; scripts/asset_budget.py; app.js; service-worker.js','browser/image-delivery.json; public/data/asset-budget.json; lighthouse.json'),
('QA-010','P1','Deburr ignores authored edge-break size','Found by the expanded fresh-export test. The example now makes the specified 45-degree chamfer; independent BREP/STL volumes and setback measurements pass at 1.2 and 1.8 mm.','pipeline/geometry/machining_features.py','QA-010-regression.log; python-geometry.log; python-remaining.log'),
('QA-011','P1','Local server drops image-request bursts','Browser diagnostics reproduced connection resets and empty images. The accept queue is now 128 instead of 5. A real 32-connection test passes, its old-queue negative control exposes the failure, and all browser suites pass after restart.','scripts/serve.py','QA-011-regression.log; browser-before-server-fix/browser-quality-diagnostic.log; browser-suite-results.json'),
]
summary={'state':'PASS','resolvedIssueCount':len(fixes),'pythonTests':sum(counts),'pythonRuns':dict(zip(('geometry','remaining','server-bursts'),counts)),'javascriptTests':int(re.search(r'tests (\d+)',js).group(1)),'browserSuites':browsers,'lighthouse':scores,'deliveredModels':audit['modelsAudited'],'deliveredRasterFiles':audit['rasterFilesAudited'],'publishedDownloads':audit['publishedDownloadsAudited'],'unchangedBuildFiles':int(re.search(r'all (\d+) geometry',incremental).group(1)),'categoryImageDelivery':image,'assetBudget':budget,'humanReviewPending':inventory['importedDrafts'],'catalogueSha256':hashlib.sha256((ROOT/'public/data/catalogue.json').read_bytes()).hexdigest(),'localUrl':'http://127.0.0.1:4174/'}
(OUT/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
with (OUT/'issues.csv').open('w',newline='') as stream:
    writer=csv.writer(stream);writer.writerow(['id','priority','status','issue','resolution','source','evidence'])
    for identifier,priority,title,resolution,source,evidence in fixes:writer.writerow([identifier,priority,'PASS',title,resolution,source,evidence])
lines=['# ShapeLex fixes and regression results — 15 October 2026','',f'**Outcome: all {len(fixes)} confirmed issue groups are resolved and their final checks pass.** This closes the original nine-item queue and two additional defects found while retesting. The original audit and failed diagnostics are preserved.','', '## Fixes','', '| ID | Issue | Final result |','|---|---|---|']
for identifier,priority,title,resolution,source,evidence in fixes:lines.append(f'| {identifier} | {title} | PASS — {resolution} |')
lines+=['','## Final validation','', '| Check | Result | Evidence |','|---|---|---|',
 f'| Python | {sum(counts)} tests pass: {counts[0]} geometry, {counts[1]} other regressions, {counts[2]} server-burst checks | [Geometry](python-geometry.log), [remaining](python-remaining.log), [server](QA-011-regression.log) |',
 '| Fresh default exports | All 1,027 supported defaults rebuilt and independently reloaded, with parameter records, bounds, winding and volume/area assertions | [Geometry log](python-geometry.log) |',
 f'| JavaScript | {summary["javascriptTests"]}/{summary["javascriptTests"]} pass | [Log](javascript-tests.log) |',
 '| Browser | All 7 suites pass: fonts, main flows/all 38 categories, additional routes, offline, 20 responsive cases, accessible controls, thumbnail delivery | [Suite results](browser-suite-results.json) |',
 f'| Actual delivered files | {audit["modelsAudited"]} STLs, {audit["rasterFilesAudited"]} WebPs, {audit["publishedDownloadsAudited"]} downloads; zero failures | [Per-artifact audit](delivered-artifact-audit.json) |',
 f'| Incremental rebuild | All {summary["unchangedBuildFiles"]:,} geometry and published files retain hashes and timestamps | [Log](incremental-build.log) |',
 f'| Quiet Lighthouse | Performance {scores["performance"]}; accessibility {scores["accessibility"]}; best practices {scores["best-practices"]}; SEO {scores["seo"]} | [Full report](lighthouse.json) |',
 '', '## Image delivery and drawing inspection','',
 f'Category collages use {image["thumbnailBytes"]:,} bytes across {image["uniqueImages"]} unique thumbnails instead of {image["formerCardBytes"]:,} bytes of card images: **{image["reductionPercent"]}% less**, saving {image["savedBytes"]:,} bytes for the complete set of category collages. This is an asset comparison, not a claim that every collage image is transferred in the first viewport. [Browser measurement](browser/image-delivery.json).',
 '', 'The 480×360 card images, 1600×1200 full rasters and SVG masters retain their intended roles. All three raster sizes are checked against source hashes and cached for offline use. The scale-aware SVG ceilings and rationale are documented in [ASSET_BUDGETS.md](../../docs/ASSET_BUDGETS.md); [actual budget measurements](../../public/data/asset-budget.json) pass.',
 '', 'The rebuilt round-thread raster was visually inspected: its mesh-derived hatched cutaway and drawing text are present. Phone home and cotter-pin detail screenshots were also inspected for navigation, clipping and readability: [home](browser/home.png), [detail](browser/i-cotter-pin.png).',
 '', '## Evidence boundaries','',
 '- The first fresh geometry run discovered QA-010 while production rendering was still finishing; it also observed a transient pending-render manifest. Those diagnostics are retained in `python-geometry-before-QA010.log`. The subsequent complete 90-test geometry run passes against the completed build.',
 '- The first browser pass reproduced request resets. `browser-before-server-fix/` retains those failures; the final seven-suite run uses the restarted server with the corrected queue.',
 '- Geometry verification covers every supported default plus the existing focused parameter and feature regressions. It does not exhaustively prove every parameter combination or every term’s semantic/standards accuracy.',
 f'- {inventory["importedDrafts"]:,} imported entries still need human terminology, dimension and illustration review. No bulk approvals were made.',
 '- This is the selected local illustrative dictionary. No physical print qualification, optional cloud identification or AI styling is claimed.',
 '', '## Reproduction','',
 'Run `node --test tests/*.test.js`, `python3 -m unittest discover -s tests -p "test_*.py" -v`, and `SHAPELEX_URL=http://127.0.0.1:4174/ npm run test:browser` from the project directory. The final Python coverage was executed in three disjoint groups, as shown above. The no-change build ran in the task-owned copy `/Users/visva/blender-core/scratch/shapelex-full-test-20261015` using `python3 scripts/assert_incremental_build.py`.',
 '', f'Catalogue SHA-256: `{summary["catalogueSha256"]}`. The live site is [ShapeLex](http://127.0.0.1:4174/).',
 '', 'Machine-readable results: [summary](summary.json), [resolved issues](issues.csv). The [original QA report](../testing-2026-10-15/REPORT.md) records the baseline.']
(OUT/'REPORT.md').write_text('\n'.join(lines)+'\n')
print(json.dumps({key:summary[key] for key in ('state','resolvedIssueCount','pythonTests','javascriptTests','lighthouse','catalogueSha256')},indent=2))
