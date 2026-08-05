# Optimizer Reference

The Optimizer looks for deterministic improvements in the generated design.

## Improvement Strategies
- **Reduce Supports:** Can the overhang angle be changed with a chamfer to avoid supports entirely?
- **Reduce Material:** Can we shell/hollow out thick sections without losing structural integrity?
- **Increase Strength:** Orient the part so stress is perpendicular to layer lines. Add ribs to large flat areas.
- **Improve Symmetry:** Enforce mirror modifiers on bisected geometry to guarantee mathematical symmetry.
- **Reduce Operations:** Collapse overlapping boolean operations into a single merged cutter object.
