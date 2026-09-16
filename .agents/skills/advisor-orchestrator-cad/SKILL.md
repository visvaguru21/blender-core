---
name: advisor-orchestrator-cad
description: >-
  Use for multi-part CAD assemblies or independent research/build streams that
  require shared interfaces and evidence-based integration. Do not orchestrate
  a simple isolated edit or assume subagents are available.
---

# CAD Assembly Orchestration

Follow repository-root `AGENTS.md`. Delegate independent work without delegating responsibility for integration evidence.

## Workflow

1. Define purpose, BOM, deliverables, load paths, and acceptance criteria.
2. Establish an interface table: part IDs/revisions, units, origins, axes, mating surfaces, hole patterns, hardware, clearance conventions, motion envelope, and transforms.
3. Resolve critical uncertain fits before dependent builds.
4. Build dependencies and assign file ownership. One owner controls shared specifications, manifests, and the live Blender scene.
5. Give each worker exact inputs/revisions, scope, allowed files, available tools, assertions, and iteration/time budget.
6. Require artifacts and measurements, not unsupported completion prose.
7. If delegation is unavailable, execute the same work sequentially and state that no subagents ran.
8. Reload returned artifacts. Verify datums, tolerance stacks, intentional contact versus interference, fastener/tool access, and assembly sequence.
9. Test motion at endpoints and intermediate poses; report sampling coverage rather than claiming continuous collision freedom.
10. Separate assembly placement from print placement. Check each part and the actual plate arrangement, then verify 3MF identities/transforms.

Resolve disagreements through evidence and a discriminating test, not majority vote. Interface changes invalidate affected artifacts and downstream checks.

## Output and Stop

Return BOM, interface table, ownership/dependency record, assembly transforms, artifact hashes, integration gates, assembly/print views when requested, and unresolved risks.

Stop after three unsuccessful targeted repairs per unresolved failure. A missing required part or slice blocks print-ready completion.

### Examples

- Input: “Build the lid and enclosure in parallel.”
  Output: Shared mating contract first, separate ownership, independently checked fit on integration.
- Input: “No subagent tools are installed.”
  Output: Sequential component work with the same interface and verification contract.
