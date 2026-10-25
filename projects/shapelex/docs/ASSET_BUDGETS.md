# Catalogue delivery budgets

The original fixed 10 MiB scene limit described an earlier, smaller catalogue. The complete library has 1,316 entries, including 1,027 measured CAD plates. SVG scene data includes the actual measured render and drawing annotations. Embedded portable font subsets are accounted for separately.

The build now enforces these limits before publishing:

| Asset | Mean scene ceiling | Individual ceiling |
|---|---:|---:|
| Measured CAD SVG | 24 KiB | 96 KiB |
| Conceptual/vector SVG | 8 KiB | 24 KiB |
| Complete SVG including fonts | — | 512 KiB |
| All portable font subsets | — | 80 MiB total |
| Category thumbnail WebP | — | 12 KiB |

At the current catalogue size, the class averages allow 26.3 MiB of scene data. The measured baseline was 19.0 MiB, including approximately 70 KiB for the most detailed lattice plate. The individual ceilings catch unusually large entries; the average ceilings catch widespread growth. Increasing the entry count does not relax individual limits. Full SVG renders retain WebP quality 90.

Category collages use 160 × 120 WebP derivatives at quality 80 instead of downloading 480 × 360 card images for 35 × 28 display slots. The card grid retains 480 × 360 images, and full downloadable rasters remain 1600 × 1200. All three derivatives are tied to source hashes, checked for dimensions and integrity, and available offline. `public/data/asset-budget.json` records the SVG measurements from each build. Lighthouse remains an independent browser performance gate.
