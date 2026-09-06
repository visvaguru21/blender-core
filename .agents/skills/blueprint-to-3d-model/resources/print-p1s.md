# P1S Manufacturing Assumptions

Default machine: Bambu Lab P1S with a 0.4 mm nozzle and nominal
256 x 256 x 256 mm build volume. Verify the actual installed profile and material.
A smaller design envelope may be a useful project margin, but 240 or 250 mm is
not a universal machine limit. Evaluate exclusions, purge/support/brim footprint,
placement, and full assembly packing in the target slicer.

Line width differs from nozzle diameter. For example, three nominal 0.42 mm lines
sum to 1.26 mm, not 1.20 mm, and real wall filling depends on slicer behavior.
Set minimum walls/features from geometry, process calibration, and functional
loads. A fixed two- or four-perimeter rule cannot certify strength.

Clearances need a named convention: radial, diametral, or per side. Positive gaps
are clearance, not guaranteed press fits. Use hardware specifications and fit
coupons for critical mating features, especially threads, hinges, and bearings.

Treat 45 degrees from vertical as a conservative overhang design starting point,
not a universal support/no-support boundary. Define the angle convention and
exclude bed-contact faces from unsupported-overhang analysis. Bridge length,
cooling, material, layer height, orientation, and speed matter. Inspect sliced
islands, reachable support removal, first-layer contact, and tall-part stability.

For mechanical parts, examine load paths relative to layer interfaces, material
temperature/creep behavior, fastener loads, and local ligaments. Do not infer
strength from infill percentage or geometric heuristic scores. Do not change
functional geometry, split parts, or remove supports solely to meet a time budget
without reviewing the resulting tradeoff.

Use `../../print-performance-audit/SKILL.md` for actual profile loading, slice
verification, and estimate labeling. Physical printing/calibration remains a
separate verification step from mesh validity and successful slicing.
