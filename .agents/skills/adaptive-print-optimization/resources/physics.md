# Physical Reasoning for Candidate Experiments

These are hypotheses to evaluate, not universal rankings or measured guarantees.
Printed properties depend on geometry, material, moisture, temperature, toolpath,
orientation, bonding, and calibration. Do not assume a fixed inter-layer strength
ratio or isotropic behavior from an infill pattern name.

| Lever | Why investigate it | Tradeoff to verify |
|---|---|---|
| Orientation | Changes load alignment, layer interfaces, support needs | Fit, support removal, surface quality, bed contact |
| Perimeters | Can improve continuity around loaded contours | Available local thickness, material/time, stress concentrations |
| Top/bottom shells | Influence surface closure and local stiffness | Unsupported spans, pillowing, excess solid-layer time |
| Infill pattern/density | Affects internal support and some load paths | No universal optimum or density ceiling; test relevant loads |
| Layer height | Changes layer count and surface sampling | Time is not linearly proportional; flow/cooling/travel can dominate |
| Speed/acceleration | Can reduce time where machine limits permit | Flow limits, ringing, cooling, dimensional quality |

For a thin section, `2 * wall_loops * line_width >= thickness` is a rough warning
that opposing shells may consume the interior, not an exact slicer model. Inspect
actual paths. Very thin features may need geometry redesign; variable-width
extrusion capability and useful modifier width must be verified for the slicer.

Sparse/lightning infill may help cosmetic models but is not generally appropriate
for mechanically loaded interiors. Four top shells or a fixed infill percentage
cannot guarantee roof quality for arbitrary spans. Preserve hole clearance and
functional surfaces when placing reinforcement modifiers. Use physical tests for
fit and load claims; use controlled slices for time/material comparisons.
