# Geometry Features Dictionary

## Boss
- **Purpose:** A raised protrusion often used to mount screws or locate parts.
- **Parameters:** Outer diameter, inner hole diameter, height.
- **Manufacturing Notes:** Ensure wall thickness is at least 1.6mm around the hole.

## Chamfer
- **Purpose:** Remove sharp edges, improve printability of overhangs.
- **Parameters:** Angle (usually 45deg), distance.
- **Manufacturing Notes:** Use 45deg chamfers on bottom edges to prevent elephant's foot.

## Fillet
- **Purpose:** Round corners to reduce stress concentrations.
- **Parameters:** Radius.
- **Manufacturing Notes:** Hard to print horizontally without supports; use on vertical edges or internal corners.

## Snap Fit
- **Purpose:** Join two parts without hardware.
- **Parameters:** Hook length, thickness, undercut depth.
- **Manufacturing Notes:** Print flat on the bed to maximize layer adhesion strength.

## Thread
- **Purpose:** Screw fastening.
- **Parameters:** Pitch, major/minor diameter.
- **Manufacturing Notes:** Print vertically. Offset threads by 0.15mm for tolerance.
