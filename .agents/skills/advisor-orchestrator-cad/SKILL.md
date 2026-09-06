---
name: advisor-orchestrator-cad
description: Use when a complex CAD assembly or manufacturing task benefits from independent research, part builds, and review; defines interface contracts, ownership, bounded delegation, and evidence-based integration.
---

# CAD Assembly Orchestration

Follow `../../AGENTS.md`. Delegation is a way to isolate work and obtain useful
independent checks, not a substitute for evidence or a claim of extra intelligence.
For a single simple part, use one agent and a short verification loop.

## Plan the Interfaces First

1. Inspect the request, existing parts, and tool availability. Define the assembly
   purpose, BOM, critical load paths, deliverables, and acceptance criteria.
2. Freeze a shared interface table before parallel builds: part IDs, revision,
   units, origin, coordinate axes, mating surfaces, hole patterns, fasteners,
   radial/diametral clearances, motion envelope, and assembly transforms.
3. Build a dependency graph. Parallelize only independent components or read-only
   investigation. One owner edits shared specs, manifests, and the live Blender
   scene. Give workers separate output directories and file ownership.
4. Resolve high-impact uncertainty first with a dimension check, small prototype,
   fit coupon, or tool probe. Do not build every component around an unverified fit.

## Delegation Contract

Each worker receives the goal, exact inputs and revision, allowed files/output
directory, constraints, available tools, required assertions, and time/iteration
budget. Ask for a concise result containing:

- Implemented features and explicit omissions.
- Source and artifact paths, hashes, parameters, versions, and reproduction command.
- Measured dimensions, feature assertions, topology results, and raw report paths.
- Assumptions, failures, and the next useful check.

An advisor reviews material/process assumptions and mechanical risks. It must not
invent elastic strain limits, certified loads, FEA results, or agent capabilities.
If subagents are unavailable, perform the work sequentially and state that fact.

## Integration and Independent Review

Re-load the returned artifacts; do not accept worker prose as a passing test.
Verify shared datums, nominal and worst-case tolerance stacks, designed contact
versus unwanted interference, fastener/tool access, and assembly sequence. Test
motion at endpoints and intermediate positions; sampled poses do not prove
continuous collision freedom. Report the sampling coverage and its limitations.

Separate assembly coordinates from print placement. Confirm each printable part
and the complete plate arrangement, including supports and brims, fit the active
printer profile. Verify 3MF part identities and transforms after packaging.

If review disagrees with a build result, compare evidence and run a discriminating
test. Do not resolve technical disagreements by majority vote. Any interface
revision invalidates affected workers' artifacts and downstream checks.

## Stop and Handoff

Use at most three targeted repair attempts for an unresolved failure, never an
unbounded agent debate. Deliver the BOM, assembly transforms, verified artifacts,
gate evidence, unresolved risks, and separate assembly/print previews. Do not call
the assembly print-ready while a required part or slicer check is blocked.
