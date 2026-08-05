# Engineering Rules Reference

## Units
- Metric only. All dimensions in millimeters (mm).

## Dimensions & Tolerances
- **Wall thickness:** Minimum 1.2mm for structural integrity.
- **Tolerance:** Standard clearance is 0.2mm for moving parts.
- **Hole compensation:** Add +0.15mm to internal diameters to combat shrinkage.

## Structural Features
- **Fillets:** Use on internal corners to relieve stress (min radius 1mm).
- **Chamfers:** Use on outer horizontal edges and base layers to prevent elephant's foot (45 degrees).
- **Bridges:** Maximum unsupported bridge length: 15mm.
- **Overhangs:** Keep below 45 degrees relative to vertical.

## Hardware Integration
- **Magnets:** Allow +0.1mm diameter clearance, +0.2mm depth.
- **Heat Inserts:** Hole diameter = insert outer diameter - 0.5mm.
- **Threads:** Avoid fine pitches; use coarse metric threads with 0.15mm offset.

## Printability Guidelines
- Orient parts to minimize supports.
- Ensure flat base adhesion surface.
- Avoid tiny isolated features that fail to adhere to the bed.
