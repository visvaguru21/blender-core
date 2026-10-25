# Implementation batch — 12 October 2026

## Scope and evidence state

The user requested implementation first, with testing deferred, and prioritized
critical work over cosmetic tasks. This batch adds **144 source implementations**:
28 hardware, 22 handles, 22 patterns, 22 surfaces, 22 mechanical joints, and 28
fits/retention features. There are now **588 registered geometry implementations**.
Registration means code is connected to the generator; it does not prove the
model builds, matches the term, or passes export/render checks.

Existing generated assets remain at 444 records. The new 144 examples and the
corrected existing examples have not been regenerated or published. Python and
JavaScript syntax checks were performed; functional and geometric tests were not.

## Critical source changes

- Security drive recess has six lobes and a central post. Cross recesses taper.
- Split washers have a complete radial gap and end rise. Wave washers have a
  continuous wavy band. Belleville washers span the actual bore and outer rim.
- Castle-nut slots extend through to the bore.
- Fit examples compute minimum and maximum diametral clearance from authored
  hole/shaft limits. Negative clearance means interference. Transition fits
  must include both signs; interference examples are displayed exploded.
- Hinges and mating features use explicit radial, axial or per-side clearances.
  These are sample dimensions, not material-specific recommended tolerances.
- Separate assembly solids undergo actual BREP intersection checks during export.
  Intended continuous material must be fused. Touching faces are permitted;
  positive overlap over 0.000001 mm³ is rejected. No motion or strength claim follows.
- Invalid, duplicate, nonfinite or unsupported-unit dimensions are rejected.
  Stadium straight length and end radius must agree with its length and width.
- Failed geometry checks leave prior entry files untouched. Successful staged
  files are promoted with geometry.json last; readers still require matching
  hashes. An interrupted promotion fails closed. Completed entries can be
  recovered on the next batch without trusting an obsolete aggregate manifest.
- Rendering rejects obsolete geometry source before work begins. Completed CPU
  renders have recoverable records; content checks happen before writing images.
- CPU and Blender share model-space anchors for the original four examples.
  Their dimension labels now come from anchor distances rather than constants.
- The detail view exposes illustration notes, approximation descriptions,
  assembly positions and fit limits when generated records provide them.

## Surface construction assumptions

All added surface examples have zero thickness. Smooth patches are fitted to
sampled analytic or authored equations with a 0.001 mm fitting tolerance. This
setting is not independent evidence of maximum deviation from the equation.
Gyroid and Schwarz-P illustrations use marching tetrahedra on nodal level sets,
explicitly labelled approximations rather than solved minimal surfaces.
The catenoid is sampled from its analytic minimal-surface equation. The
subdivision example uses finite Catmull–Clark refinement, not the limit surface.
The faceted example deliberately keeps planar triangles.

## Deferred generation and verification

Run the complete generation/render/publication sequence only when the user
starts that phase. It must then check source signatures, component counts and
intersections, key feature presence, dimension relationships, exported mesh
integrity, surface approximation error, role colors, annotation placement and
browser behavior. Update older fixed-count assertions to current inventory;
do not loosen semantic checks to make bulk generation pass.

Known expectations for the corrected washer constructions were revised in
source, but have not been executed. Every new assembly still needs an independent
feature and interference review. All 1,010 imported drafts remain unapproved.

## Work still requiring substantial implementation

At the end of this historical batch, the inventory listed **439 geometry
candidates** without registered implementations. The follow-up source work is
recorded below.

## Follow-up source implementation — 13 October 2026

All 1,027 CAD entries now have registered generators. The additional families
include enclosure, architecture, machining, furniture, joinery, power
transmission, sheet metal, springs, edge/corner treatments, deformation,
welding, 3D-printing, construction operations, molding/casting, freeform/lattice,
jewelry and texture examples. The 289 vector entries have term-specific render
sources or locking schematics. Registration is source coverage, not geometric
verification.

The latest inventory reports 583 registered entries without generated geometry
records and 444 existing records whose source signatures are stale. Parameter
sets were added for 127 fit, handle, hinge, pattern, surface and fastener
examples. The remaining 98 generic “Illustration scale” or “Reference span”
labels are in conceptual vector categories and need content review. Imported
terminology, vector content and locking schematics also require review. No
generation or test pass was run in this follow-up, per the user's instruction
to defer testing.
