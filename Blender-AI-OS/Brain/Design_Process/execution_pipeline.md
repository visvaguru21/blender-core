# Execution Pipeline

Every project moves deterministically through these stages.

1. **Idea:** User provides text prompt.
2. **Specification:** AI Planner generates strict JSON (no Python).
3. **Geometry Generation:** Engine parses JSON and calls primitive tools (`create_cube`, etc.).
4. **Modifiers Application:** Engine applies non-destructive modifiers (Bevel, Array, Booleans).
5. **Validation:** Checks are run (Manifold, Thickness, Overhangs).
6. **Optimization:** Engine optionally adjusts for printability based on validation output.
7. **Export:** STL/OBJ generated.
8. **Documentation:** Markdown summary of the build process and parameters is saved.
