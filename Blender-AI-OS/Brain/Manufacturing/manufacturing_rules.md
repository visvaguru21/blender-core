# Manufacturing Rules Reference

This document contains specific printer and material knowledge.

## Materials
- **PLA:** Standard prototyping. Low shrinkage. Low heat resistance.
- **PETG:** Stronger, flexible. High stringing. Needs more clearance (0.25mm).
- **ABS/ASA:** High shrinkage (scale up 1-2%). High warp risk. Avoid sharp corners.
- **TPU:** Flexible. Cannot bridge well. No sharp overhangs.

## Printer Constraints
- **Supports:** Avoid if possible. If required, use tree supports for complex geometries.
- **Adhesion:** Add a brim for tall, thin parts or warp-prone materials.
- **Bridging:** Straight lines only. Max length ~15mm without droop.
- **Layer Height:** Standard 0.2mm. Use 0.12mm for fine details (like threads).
- **Nozzle:** Assume 0.4mm nozzle. Minimum feature size = 0.4mm. Min wall = 0.8mm (2 perimeters).
