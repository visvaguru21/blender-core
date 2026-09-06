# Reconstruction Evidence and Privacy

| Category | Meaning | Record |
|---|---|---|
| OBSERVED | Explicit measurement or drawing dimension | Source location, unit, precision |
| INFERRED | Derived from evidence and an explicit geometric relationship | Inputs, formula, error/uncertainty and applicable view |
| ASSUMED | Proposed value without adequate measurement | Impact, alternatives, actual approval for manufacturing |

Do not assign numerical certainty without a calibration basis. Distinguish
occluded geometry from observed features. Symmetry is an assumption unless
supported by evidence. A nominal hardware name does not establish a printed fit.

A dimensionless photo cannot establish absolute size. Request a critical measured
dimension or offer a clearly labeled conceptual scale when appropriate. A coin
or ruler is useful only if its size is known and perspective/depth differences
are accounted for. Use multiple views or orthographic drawings where possible.

Resolve silhouette/proportion first, then functional interfaces and hidden
geometry, then fine detail. Register reference and render using compatible camera
projection. Require nonempty masks before IoU, and do not use silhouette overlap
to certify wall thickness, depth, material strength, or missing backside features.

## External Reconstruction

The bundled `scripts/ai_reconstruct.py` is an experimental remote adapter. Its
TripoSR option does not establish local TripoSR execution, and failures can return
`SIMULATED` without geometry. Inspect the actual endpoint and output, rather than
assuming model choice, license, availability, or successful reconstruction.

Before sending images externally, identify the service and obtain approval for
private/proprietary assets. Record source rights, service/model/version, current
license/terms source, upload consent, parameters/seed where supported, and returned
artifact hash. Never hardcode commercial permission based only on a model name.

Generated meshes are untrusted approximate references. Inspect files/scripts,
verify real nonempty geometry and units, and run topology/feature checks. Hidden
surfaces are not recovered ground truth. For precision or STEP, explicitly
rebuild constrained BREP from verified measurements. The repository's primitive
detector is heuristic and cannot promise general mesh-to-parametric conversion.
