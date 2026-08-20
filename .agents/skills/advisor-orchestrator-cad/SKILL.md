---
name: advisor-orchestrator-cad
description: Multi-agent coordination and division of labor (Advisor, Orchestrator, Worker) for complex parametric 3D CAD assemblies, multi-component models, and manufacturing workflows.
---

# Advisor-Orchestrator-CAD Meta Loop

> **Core Principle:** Divide and conquer. Complex 3D assemblies (e.g., modular enclosures, multi-part hinges, snap latches, gearboxes) require distinct roles: an **Advisor** to guide mechanical physics, an **Orchestrator** to manage decomposition and BOM, and **Workers** to build and test isolated parts.

---

## 🏛️ The 3-Tier Multi-Agent Hierarchy

```
                   ┌──────────────────────────────────────┐
                   │               ADVISOR                │
                   │   Mechanical & Printability Review   │
                   └──────────────────┬───────────────────┘
                                      │ Evaluates & Guides
                                      ▼
                   ┌──────────────────────────────────────┐
                   │             ORCHESTRATOR             │
                   │  Assembly Breakdown, BOM & Pipeline  │
                   └──────────────────┬───────────────────┘
                                      │ Delegates Tasks
             ┌────────────────────────┼────────────────────────┐
             ▼                        ▼                        ▼
      ┌─────────────┐          ┌─────────────┐          ┌─────────────┐
      │  WORKER 1   │          │  WORKER 2   │          │  WORKER 3   │
      │  Box Base   │          │   Box Lid   │          │ Latch Clasp │
      │ (build123d) │          │ (build123d) │          │ (build123d) │
      └─────────────┘          └─────────────┘          └─────────────┘
```

---

## 🎭 Agent Personas & Responsibilities

### 1. 🧠 The Advisor (Mechanical & Manufacturing Lead)
- **Role**: High-level mechanical design, FDM physics, material selection, and tolerance auditing.
- **Key Questions**:
  - *Will this hinge pin shear under load?*
  - *Is the snap-fit cantilever strain under the elastic limit of PLA/PETG ($<3\%$)?*
  - *Are the mating faces flat to bed or do they require supports?*
- **Deliverable**: Architectural Guidelines & Constraint Matrix.

### 2. 📋 The Orchestrator (Assembly & Pipeline Manager)
- **Role**: Component decomposition, Bill of Materials (BOM), task sequencing, and coordinate alignment.
- **Key Responsibilities**:
  - Decompose assembly into distinct CAD files (`base.scad`, `lid.scad`, `latch.scad`).
  - Establish origin datum points and shared tolerance variables.
  - Schedule worker execution and run collision detection on the combined assembly.
- **Deliverable**: Assembly Execution Plan (`assembly_plan.md`) with explicit part coordinates.

### 3. 🛠️ The Workers (Parametric CAD Code Implementers)
- **Role**: Focus entirely on a single sub-component.
- **Key Responsibilities**:
  - Write pure build123d Python or OpenSCAD script for their assigned part.
  - Run local Gate 1–4 manifold & bounding box QA checks.
  - Return output STL/STEP/3MF file paths and volume metrics to the Orchestrator.

---

## 🔄 Execution Protocol

1. **Phase 1 (Advisor Review)**: Advisor evaluates the user request and defines clearance constraints ($0.25\text{mm}$ slip, $0.1\text{mm}$ press) and print orientations.
2. **Phase 2 (Orchestrator Breakdown)**: Orchestrator writes the Bill of Materials and defines input parameter schemas for each sub-part.
3. **Phase 3 (Parallel Worker Builds)**: Workers generate geometry for Part A, Part B, Part C concurrently.
4. **Phase 4 (Assembly Verification)**: Orchestrator imports all parts into a unified coordinate frame and validates:
   - Zero negative-clearance interference/collision between moving parts.
   - Total build plate arrangement fits Bambu Lab P1S ($256\times256\text{mm}$).
5. **Phase 5 (Final Packaging)**: Export unified Bambu Studio 3MF with separate plates or grouped components.
