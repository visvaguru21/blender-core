# Quality Gates and Evidence

Gate definitions are acceptance requirements, not a claim that all bundled
scripts implement them. See `../../parametric-tdd-and-qa/SKILL.md` for the full
workflow. Use per-feature tolerances from the spec, not a universal 0.5 mm rule.

| Gate | Required check | Current tool boundary |
|---|---|---|
| G1 | Correct schema and approved critical assumptions | `validate_spec.py` checks schema/approval, not feature feasibility |
| G2 | Actual dimensions, wall/floor sections, feature presence and sizes | `inspect_mesh.py`/reporter do not establish all dimension comparisons |
| G3 | Mesh topology, winding, volume, degenerates, intended components | Watertightness alone does not detect every self-intersection |
| G4 | Profile envelope and placement, printable features, support/bed strategy, slicing when required | Envelope/footprint heuristics are not full manufacturing validation |
| G5 | Source versus generated dimensioned drawing | `compare_drawing.py` currently checks file existence rather than true fidelity |
| G6 | Nonempty, registered silhouettes from compatible cameras plus visual review | `compare_silhouette.py` accepts two empty masks; guard this independently |

All printable parts need G1-G4. Require G5/G6 for relevant drawing/reference
deliverables, not unrelated tasks. State checks as `PASS`, `FAIL`, `BLOCKED`, or
`NOT_APPLICABLE`. Simulated/absent/unimplemented required checks are `BLOCKED`.
Do not silently remove required gates to achieve completion.

Each result records artifact hash and revision, requirement, measurement method,
expected range, actual value/unit, coverage/limitations, and raw evidence path.
A render proves appearance only; a slicer estimate proves neither strength nor
physical print success. Do not accept hardcoded FEA numbers as a measurement.

After a failure, preserve evidence, identify the likely cause, change one factor,
rebuild to a new revision, and re-run affected downstream checks. Stop after three
unsuccessful targeted attempts or sooner when measurements are missing or a
decision would change user requirements. Report the blocker and useful options.
