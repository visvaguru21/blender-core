# Zone Taxonomy and Detection Limits

The taxonomy is broader than the implemented modifier coverage. Inspect
`tools/print_opt/` from the repository root; currently fastener, neck, and bulk
interior regions are the main generated modifiers. A label or numeric criticality
score is not a measured probability or a mechanical analysis.

| Candidate zone | Evidence to inspect | Possible experiment |
|---|---|---|
| fastener | Actual bore and remaining ligament, hardware/load | Local perimeter reinforcement without changing clearance |
| neck | Cross-section bottleneck and known load path | Orientation or local section/perimeter review |
| stress_riser | Concave geometry and load-dependent stress concentration | Geometry redesign when approved |
| thin_wall | Actual section or validated thickness sampling | Protect feature; inspect variable-width wall paths |
| cantilever | Protrusion, root section, load and layer direction | Orientation/root reinforcement review |
| bearing_surface | Verified mating/contact surface | Preserve tolerance and surface settings |
| cosmetic | User-identified visible/protected surfaces | Preserve appearance while testing interior changes |
| bulk_interior | Interior region outside protected load/support paths | Controlled infill reduction experiment |
| overhang | Unsupported downward surfaces excluding bed contact | Orientation or verified support strategy |

Geometry alone cannot establish that a given percentage of the interior is
non-structural. Do not promise stronger parts or fixed speedups from zone labels.
Inspect detection coverage, modifier overlap/precedence, and final toolpaths;
measure outcomes on this specific part and report remaining uncertainty.
