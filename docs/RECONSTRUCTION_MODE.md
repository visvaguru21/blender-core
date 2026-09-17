# Opt-In BREP Reconstruction Mode

## Scope and Compatibility Boundary

This document records the decision to introduce an **opt-in, BREP-first CAD reconstruction workflow** to `blender_core`. 

**CRITICAL POLICY:** 
The default product scope remains **Blender-first scene creation and modification through Blender MCP**. The new reconstruction workflow does *not* replace the existing scene-generation behavior. It is an explicitly opted-in engineering reconstruction mode where `build123d` serves as the authoritative geometry engine, while Blender is used purely for derived mesh import, cameras, diagnostics, materials, and rendering.

## Architectural Responsibilities

- **build123d / OpenCASCADE:** Authoritative solid geometry.
- **Saved Specification:** Authoritative parameters and construction intent.
- **STEP/BREP Export:** Geometry snapshot, not construction history.
- **Blender/bpy:** Derived mesh import, rendering, diagnostic views.
- **Blender MCP:** Orchestration and access to Blender rendering capabilities.

## Supported Geometry Family (MVP)

The initial implementation is restricted to a very specific geometry family to ensure robust testing before expanding scope:

**Supported:**
- Single-body, open-top, thin-walled containers.
- Defined base.
- Compatible loft sections.
- Controlled taper.
- Limited set of rounded transitions (simple fillets/chamfers).

**Explicitly Unsupported in MVP:**
- Multiple compartments.
- Handles and arbitrary side openings.
- Snap fits, ribs, and bosses.
- Multi-part assemblies.
- Arbitrary undercuts.
- Unrestricted freeform surface networks.
- Automatic topology changes (LLM must not silently change topology).

## Acceptance Criteria and Budgets

- **Acceptance:** A candidate is accepted only if it passes all preflight parameter checks (e.g. wall thickness bounds) and post-build solid validity checks, and improves image-space metrics without failing hard constraints.
- **Budgets:** Iteration budgets must be strictly enforced. The orchestrator must terminate with `not_converged` if the numerical fitter or LLM exceeds the allowed iteration budget without finding a valid, improved solution.
- **Ambiguity:** Identical exterior views with unknown hidden interiors must be explicitly reported as `underdetermined`, not forced into a false certainty.

## Execution Environments

The CAD compiler and Blender rendering must run in separate, isolated processes to prevent dependency conflicts.
- CAD Engine: `build123d` (Pinned version)
- Validation Engine: Pydantic
- Diagnostic Renderer: Blender (Pinned to 5.2.1 LTS)
