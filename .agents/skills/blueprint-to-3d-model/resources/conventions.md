# Units, Transforms, and Artifacts

Canonical CAD dimensions are millimetres and Z-up. Record the datum and front
direction explicitly; default print datum is base-center with the bottom at Z=0.
Assembly datums and print placement are different transforms. Keep both.

For Blender with millimetre-sized coordinates, `scale_length=0.001` means one
coordinate unit represents one millimetre. A 20 mm edge is 20 units, not 0.020.
Alternatively use metre coordinates with `scale_length=1`, then convert STL
coordinates by 1000. Changing scene units does not rescale vertices. Do not apply
both scene-unit and manual export scaling. Verify a known-size export round trip.

STL is unitless. Record its intended millimetre interpretation. OBJ units are not
reliable without provenance. glTF uses metres/Y-up; its importer/exporter normally
handles conversion, so do not blindly rotate/scale twice. Verify imported 3MF
units and assembly/build transforms rather than flattening raw vertices.

Preserve editable object transforms and modifier stacks in the source scene.
Evaluate/apply on an export copy, accounting for parent/world transforms and
negative determinants. Check winding and volume after mirrored exports. A source
object's nonidentity transform is not by itself a corrupt mesh.

Use task-owned collections, semantic part/feature names, fixed procedural seeds,
explicit parameters, and rerunnable trusted scripts. Store task files under
`artifacts/<task-id>/<revision>/` or `scratch/`; keep reusable tools in source.
Do not overwrite user originals. Save unique checkpoints before mutation.

The task `manifest.json` should record:

- Task/spec revision and requested completion level.
- Source files, hashes, licenses/provenance actually verified, and assumptions.
- Tool versions, executable paths, build commands, parameters, and random seeds.
- Coordinate units, axes, origin, applied export/placement transforms.
- Actual deliverable paths, sizes, hashes, and format-specific limitations.
- Gate measurements/evidence paths bound to each artifact hash.
- Slicer profiles, commands, output evidence, and estimate/measurement category.

Do not list nonexistent optional exports as delivered. Hashes bind reports to
files, not to correctness. After geometry changes, invalidate earlier evidence
and generate a fresh report for the new revision.
