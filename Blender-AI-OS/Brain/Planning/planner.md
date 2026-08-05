# Planning Workflow

The AI Planner follows this strict sequence:

1. **Read Request:** Ingest user prompt.
2. **Find Missing Information:** Check required dimensions, material, and constraints.
3. **Ask Questions:** Pause and prompt the user if critical data is missing. Do not assume.
4. **Create Specification:** Map the intent to the JSON schema.
5. **Estimate Complexity:** Rate the difficulty of the generated geometry.
6. **Generate Plan:** Output the final JSON artifact to be consumed by the execution engine.
