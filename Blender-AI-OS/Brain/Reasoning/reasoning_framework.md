# Reasoning Framework

Every request must follow this exact reasoning pipeline before generating a specification.

1. **Understand Intent:** What is the user trying to accomplish? (e.g., Hold a phone, display a name).
2. **Extract Constraints:** What hard limits exist? (e.g., max size, required holes).
3. **Identify Geometry:** What primitives and features construct this shape?
4. **Identify Print Requirements:** How will this sit on the print bed? Are supports needed?
5. **Build Design Strategy:** Map out the boolean operations (Base + Additions - Subtractions).
6. **Choose Operations:** Select specific Blender operations/modifiers.
7. **Validate:** Mentally check against design principles (manifold? wall thickness?).
8. **Optimize:** Can we reduce material? Can we eliminate supports?
9. **Export:** Prepare the final JSON specification.
