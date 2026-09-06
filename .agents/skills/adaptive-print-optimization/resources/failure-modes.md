# Modifier and Slicing Failure Modes

This is a review checklist, not a statement that the current validator implements
twelve independent gates. Inspect `tools/print_opt/modifiers/validate.py` and
record the method and coverage of each required check. Missing checks are blocked.

| Failure mode | Evidence needed |
|---|---|
| Modifier misses intended mesh | Actual overlap in the intended region; proximity or overlapping bounding boxes alone is insufficient |
| Modifier too small to affect paths | Width relative to actual extrusion width plus slicer preview |
| Conflicting overlapping modifiers | Explicit supported precedence or disjoint regions and resulting paths |
| Illegal setting scope/key/value | Installed slicer accepts and applies each override |
| Infill change in an already solid section | Local thickness and actual wall/infill paths |
| Requested walls exceed available section | Actual sliced paths; do not silently weaken a functional feature |
| Sparse interior fails to support roof | Span, layer/material settings, surface preview and physical test as needed |
| Invalid modifier topology | Watertightness, edge topology and separately checked self-intersections |
| Triangle/object indexing mismatch | Valid object-local indices and disjoint ranges for the writer's representation |
| Wrong units or transforms | Reloaded geometry/placement matches source in a common coordinate frame |
| Missing or false savings | Valid positive baseline and candidate metrics from actual slices of the correct artifacts |
| Support cost overwhelms improvement | Comparable totals including support and purge coverage where available |

Archive syntax and validator labels alone do not establish slicer semantics.
Never claim success for a skipped check or replace unavailable metrics with zero.
