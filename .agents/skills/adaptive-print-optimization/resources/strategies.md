# Candidate Strategy Selection

Profile names describe intent, not verified strength or precision. Check actual
settings emitted by `tools/print_opt/strategy/synthesize.py`; not every conceptual
zone is generated or supported. Validate keys and value ranges with the installed
slicer rather than assuming a permanent whitelist.

| Intent | Protect | Candidate variable |
|---|---|---|
| functional-structural | Load paths, layer alignment, ligaments, fastener interfaces | Local walls/infill after mechanical review |
| functional-precision | Mating dimensions, surface finish, distortion behavior | Calibrated surface speed or orientation |
| decorative-display | Visible contours, roof support, surface finish | Interior density/pattern before sacrificing protected surfaces |
| decorative-draft | Minimum viable geometry and stable printing | Layer height and detail resolution within nozzle limits |
| mixed | Explicit functional and cosmetic region boundaries | Separate scoped experiments with precedence checks |

Begin from a verified baseline appropriate to the actual material and printer.
Change one factor per comparison where practical. Hardcoded wall counts, infill
percentages, and high surface speeds are candidates only; they may be unsuitable
for this geometry. Never disable required supports or reduce a thin wall merely
because the profile says "draft". Validate slice/toolpath effects and quality
constraints before accepting time or filament savings. Record negative results.
