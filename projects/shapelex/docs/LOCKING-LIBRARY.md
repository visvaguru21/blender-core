# Locking mechanism library

Implemented 175 catalogue members in 18 mechanism families: 143 new records and 32 existing records with additional category membership. The full catalogue now has 1,316 unique entries in 38 categories.

## Scope

This is a broad, expandable engineering vocabulary library. It does not claim to enumerate every proprietary lock design. New records are conceptual diagrams, not parameterised CAD or manufacturing drawings. No arbitrary fit dimensions, load capacities, security ratings or physical release performance are asserted.

Existing snap fits, bayonet mounts, retaining rings, fasteners and jewellery clasps retain their canonical IDs and primary categories. Locking category membership does not duplicate them in the complete catalogue.

## Families

| Family | New entries | Existing entries | Total |
|---|---:|---:|---:|
| Snap fits | 12 | 7 | 19 |
| Twist & bayonet locks | 9 | 1 | 10 |
| Draw & toggle latches | 8 | 1 | 9 |
| Cam & compression latches | 7 | 1 | 8 |
| Rotary & push latches | 12 | 0 | 12 |
| Bolts & locking pins | 14 | 2 | 16 |
| Clips & retaining rings | 6 | 6 | 12 |
| Ratchets & one-way locks | 6 | 0 | 6 |
| Friction, wedge & clamp locks | 10 | 0 | 10 |
| Thread locking & captive fasteners | 8 | 8 | 16 |
| Buckles, straps & tether locks | 8 | 0 | 8 |
| Quick-release coupling locks | 5 | 0 | 5 |
| Catches & detents | 6 | 3 | 9 |
| Keyed & combination locks | 12 | 0 | 12 |
| Electronic & magnetic locks | 6 | 0 | 6 |
| Position & motion locks | 6 | 1 | 7 |
| Clasps & small closures | 6 | 2 | 8 |
| Seals & permanent locks | 2 | 0 | 2 |

## Implemented behaviour

- Family selector on `/c/locking`; primary and additional category membership both work in browse and print views.
- Entry details show holding principle, release action, distinguishing feature, related mechanisms and family reference links.
- Search mappings cover snap locks, twist locks, quarter turns, quick releases, push locks, cabinet locks and key locks.
- Reciprocal comparisons distinguish snap/bayonet, cam latch/cam clamp, magnetic/electromagnetic, ball-lock/detent pins and captive/prevailing-torque fasteners.
- Explicit SVG recipes render each new mechanism family and variant. Unknown recipes stop publication. All new records carry draft and schematic labels.
- Schema validates group IDs, additional categories, recipes and required mechanism metadata. Content and plate fingerprints include the new semantic fields.
- Import is repeatable with stable codes. Alias collisions resolve to the new canonical term.
- Offline cache identity follows the catalogue and frontend revision; online catalogue loading refreshes its cached snapshot.

## Publication and evidence

`npm run import:locks` updates canonical content and schema. `npm run publish:locks` stages the new plates and WebP card images before publishing the catalogue. Existing CAD assets remain tied to their earlier published content; the pending CAD source batch requires the normal complete build. The strict full-build source identity guard remains in place.

Build-time checks accepted the schema, unique names/codes, reciprocal references, supported SVG recipes, footer text budgets and raster outputs. These checks are not a completed test campaign. Browser, offline, CAD and physical mechanism tests remain deferred at the user’s request; all new content awaits review.

Publication provenance: `public/data/locking-extension.json`. Source coverage: `docs/IMPLEMENTATION-INVENTORY.md`.

## Source files

- `content/locking-library.yaml`: authored definitions, release actions, diagram recipes and family reading aids.
- `scripts/import_locking_library.py`: canonical import and category/search relationships.
- `scripts/locking_diagrams.py`: conceptual mechanism SVG geometry.
- `scripts/publish_locking_extension.py`: scoped local publication.
- `app.js`, `index.html`, `styles.css`: family browsing and mechanism details.

## Family references

Linked references describe selected mechanism families. A reference attached to a family does not verify every term in that family. Records remain drafts.

- Snap fits: [ultrasimweb.basf.com](https://ultrasimweb.basf.com/snapfit/blog/introduction/)
- Twist & bayonet locks: [us.dirak.com](https://us.dirak.com/sample-case/quarter-turns/)
- Draw & toggle latches: [southco.com](https://southco.com/latches/draw-latches)
- Cam & compression latches: [southco.com](https://southco.com/en_us_int/latches/cam-latches/adjustable-grip-cam-latches/01-flush-cup-cam-latches)
- Rotary & push latches: [southco.com](https://southco.com/en_us_int/latches/rotary-latch-systems)
- Bolts & locking pins: [www.jwwinco.com](https://www.jwwinco.com/en-us/products/product-families)
- Clips & retaining rings: [www.rotorclip.com](https://www.rotorclip.com/retaining-rings/)
- Ratchets & one-way locks: [www.stieberclutch.com](https://www.stieberclutch.com/technical/function-principle)
- Friction, wedge & clamp locks: [www.destaco.com](https://www.destaco.com/clamping/manual-clamping/hold-down-clamps/hold-down-clamps-202)
- Thread locking & captive fasteners: [www.nord-lock.com](https://www.nord-lock.com/nord-lock/technology/)
- Buckles, straps & tether locks: [na.itwnexus.com](https://na.itwnexus.com/products/categories/plastic-buckles/side-release-buckles), [na.itwnexus.com](https://na.itwnexus.com/content/ladderloc-0)
- Quick-release coupling locks: [dixonvalve.com](https://dixonvalve.com/en/news-and-events/news/look-dixonr-cam-and-groove-couplings)
- Catches & detents: [shop.southco.com](https://shop.southco.com/en_us/latches/push-to-close-latches)
- Keyed & combination locks: [www.assaabloy.com](https://www.assaabloy.com/us/en/solutions/products/cylinders-locks-and-keys), [www.abloy.com](https://www.abloy.com/gb/en/product-solutions/mechanisms)
- Electronic & magnetic locks: [www.assaabloy.com](https://www.assaabloy.com/uk/en/solutions/products/digital-access-solutions/electronic-access-and-locking/electromagnetic-locks/electromagnetic-locks)
- Position & motion locks: [www.voith.com](https://www.voith.com/corp-en/products-services/connection-components-couplings/hirth-serrations/our-product-portfolio.html)

A visible publication check exposed low diagram captions touching the shared footer and incorrectly placed pins on two slot diagrams. The drawings were corrected and republished. This was a focused delivery check; comprehensive testing remains deferred.
