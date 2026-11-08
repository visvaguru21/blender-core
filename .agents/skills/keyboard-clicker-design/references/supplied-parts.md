# Adapt supplied top and bottom parts

Use when the user supplies their own two models and wants a mechanical switch
between them. The ordinary clicker arrangement is a fixed bottom holding the
switch housing and a moving top attached to the switch stem. If the models show
two fixed enclosure halves instead, establish which button actually moves.
Do not rigidly join the moving top to the bottom or fuse either to a switch proxy.

This is a workflow for agent-assisted native Blender edits. The bundled starter
generator does not import arbitrary meshes or generate a calibrated cap socket.
Instructions alone do not establish that an unseen model can fit the hardware.

## Inputs and preservation

- Accept supplied `.blend`, STL or OBJ models using discovered import tools;
  verify other formats before promising support. STL/OBJ dimensions need an
  explicit unit or one known overall dimension. Photos require reconstruction
  and cannot establish hidden mating geometry by themselves.
- Locate the project's hardware reference/calibration first. For the existing
  `projects/keyboard-clickers` example it is `config/hardware-profile.json`.
  The Zytiqt listing identifies a candidate family, not a measured stem socket,
  mounting deck or below-deck envelope. Do not substitute CHERRY travel data as
  a measurement of that switch.
- Inspect object ownership, geometry, transforms and units under the verified
  Blender workflow. Preserve originals and exterior dimensions. Put imports,
  adapters, cutters and hardware proxies in separately named collections.
- Infer the press point and travel direction from the provided design where
  clear; ask only when the choice materially changes appearance or mechanism.
  Local switch coordinates can follow any chosen axis; they need not follow the
  original model's world Z. Record alignment transforms instead of rescaling
  hardware to fit decorative meshes.

## Reusable interface contract

Keep the functional controls independent from exterior styling:

| Interface | Record and parameterize |
|---|---|
| Placement | Switch centre, mounting plane, press axis, top rest position |
| Bottom seat | Opening X/Y, deck thickness, clip relief, body/pin cavity depth |
| Top socket | Cross dimensions, insertion depth, surrounding boss wall, lead-in |
| Motion | Required stroke, top/bottom gap at rest and full press, skirt clearance |
| Attachment | Integral underside boss, or a separately retained adapter insert |
| Evidence | Hardware source, units, assumed/measured status, fit-test result |

Select actual values from measurements or relevant calibration. Do not treat an
overall product size as a plate cutout, cross socket, or below-deck dimension.
The starter's `clicker_spec.py` does not accept this extended contract: save it
in the task's own configuration rather than injecting unsupported keys.

## Adapt the parts

1. Establish the press axis and interface envelope within both supplied models.
   Check that the switch, pins and retaining clips can fit at the intended scale.
2. In the bottom, add a local internal seat/boss or removable carrier. Cut the
   opening and clip relief, retaining enough surrounding material and pin space.
   Keep switch insertion and later removal possible. Do not replace the user's
   entire bottom with the preset housing.
3. Under the top, add a local boss with a female cross socket aligned to the
   actual stem, or a separately retained socket insert if it better preserves
   the design. Start with a socket-fit coupon before risking the full top.
   Neither the display cap nor a cross-shaped display stem is calibrated tooling.
4. Use reversible local modifications. If the part is too thin, hollow, narrow
   or badly oriented, prefer a local rib, bridge or adapter. If a visible change
   is needed, explain the specific conflict before materially altering the
   exterior. Do not silently enlarge the whole design or weaken functional walls.
5. Check motion through the required stroke: socket engagement, remaining pin
   clearance, skirt/ear/decorative contact, floor clearance and top/bottom gap.
   Sample intermediate positions as well as endpoints; use a swept collision
   check where the geometry calls for it. An animation alone is not a proof.
6. For broad or off-centre tops, check rocking and binding. Add guidance or
   revise switch placement when needed. A single switch does not guarantee
   reliable return of an arbitrarily heavy top; retain physical-return testing.

Each new source model still needs this inspection. Reusing the interface profile
saves repeated fit work, but cannot establish arbitrary-model compatibility.

## Evidence and delivery

Export the adapted top and bottom separately at verified millimetre scale.
Keep the switch proxy out of both printable exports. Independently reopen them
and check connected components, socket/seat sections, wall samples and motion
clearances. Recheck original exterior dimensions or protected surfaces against
the source; document intentional changes.

Show assembled rest and pressed views plus a section/exploded view revealing
both interfaces. A physical switch needs separate confirmation of retention,
cap grip, full return and removal after printing. Do not claim those results
from nominal dimensions, a proxy or successful Boolean operations.

When models have not yet been supplied, explain this arrangement and request
the two actual files plus intended overall size (or one known dimension).
Updating this workflow is not completion of a geometry adaptation.
