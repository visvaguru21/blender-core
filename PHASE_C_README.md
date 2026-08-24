# Phase C – 6-Stage CAD Lifecycle (Implementation Summary)

This document summarizes the Phase C implementation for the blender-core project. It covers the 6-stage CAD lifecycle, shared spec schema, validators, NL router, and wizard.

## Overview

Phase C implements a structured CAD workflow:

**DEFINE → SPEC → PLAN → BUILD → VERIFY → REVIEW → SHIP**

Backed by:
- Shared `PartSpec` JSON schema
- Spec validator (`blender_core.spec`)
- NL router (`blender_core.nl_router`)
- Minimal spec wizard (`blender_core.wizard`)
- Unified CLI (`scripts/cad.py`)

## Key Components

### 1. Shared Spec Schema

**File:** `src/blender_core/spec/part_spec.schema.json`

JSON Schema for parametric parts, used by:
- Blueprint skill
- Paramacraft templates
- CAD CLI

Key fields:
- `id`, `backend` (openscad/build123d/blender/fusion)
- `template_id` (optional catalog reference)
- `dimensions` (key numeric dimensions in mm)
- `features` (holes, bosses, slots, etc.)
- `clearances` (FDM screw/press/sliding fit)
- `printer` (model, nozzle, bed size)
- `notes`

### 2. Spec Validator

**Files:**
- `src/blender_core/spec/validate.py`
- `src/blender_core/spec/__init__.py`

Functions:
- `validate_spec(spec: dict) -> (ok, errors)`
- `validate_spec_file(path: str) -> (ok, errors)`
- `load_schema() -> dict`

Uses `jsonschema` (Draft-07) plus semantic checks on clearances and printer constraints.

### 3. NL Router (O9)

**File:** `src/blender_core/nl_router.py`

Maps natural language requests to:
- Intent: `design`, `optimize`, `qa`, `blueprint`, `quote`
- Backend: `openscad`, `build123d`, `blender`, `fusion`
- Skills: `paramacraft`, `print_opt`, `model_qa`, `blueprint_skill`

Usage example:
```python
from blender_core.nl_router import route_request
result = route_request("Design a parametric cable clip for Ender 3")
```

### 4. Minimal Wizard (O3)

**File:** `src/blender_core/wizard.py`

Interactive CLI wizard that asks:
- Part ID and backend
- Key dimensions (L/W/H)
- Printer constraints (model, nozzle, bed)
- Clearances (screw, press-fit, sliding)
- Optional template ID and notes

Outputs a `PartSpec` dict ready for validation.

### 5. CAD Lifecycle CLI

**File:** `scripts/cad.py`

Unified CLI enforcing the 6-stage workflow:

```bash
cad new <name>                 # DEFINE
cad wizard [--save spec.json]  # O3: interactive spec
cad route "text"               # O9: NL routing
cad spec <name> [--spec-json]  # SPEC: validate/save spec
cad plan <name> [--profile]    # PLAN: print-opt planning
cad build <name> [...]         # BUILD: paramacraft build
cad test <name>                # VERIFY: QA tests
cad review <name> [--print-opt]# REVIEW: metrics
cad ship <name>                # SHIP: mark done
```

## Usage Flow

### Example: Design a Cable Clip

1. **Define task**
   ```bash
   python scripts/cad.py new cable-clip-001
   ```

2. **Generate spec (optional wizard)**
   ```bash
   python scripts/cad.py wizard --save specs/cable-clip-001.json
   ```

3. **Validate spec**
   ```bash
   python scripts/cad.py spec cable-clip-001 --spec-json specs/cable-clip-001.json
   ```

4. **Plan optimization**
   ```bash
   python scripts/cad.py plan cable-clip-001 --profile functional-structural
   ```

5. **Build model**
   ```bash
   python scripts/cad.py build cable-clip-001 --template cable_clip --print-opt
   ```

6. **Run QA**
   ```bash
   python scripts/cad.py test cable-clip-001
   ```

7. **Review metrics**
   ```bash
   python scripts/cad.py review cable-clip-001 --print-opt
   ```

8. **Ship**
   ```bash
   python scripts/cad.py ship cable-clip-001
   ```

## Files Added/Modified

- `src/blender_core/spec/part_spec.schema.json` (new)
- `src/blender_core/spec/validate.py` (new)
- `src/blender_core/spec/__init__.py` (new)
- `src/blender_core/nl_router.py` (new)
- `src/blender_core/wizard.py` (new)
- `scripts/cad.py` (updated)

## Next Steps

- Integrate NL router into a chat/voice front-end
- Expand wizard with template selection and feature editors
- Connect `cad plan` to actual print-opt analyze/plan pipeline
- Add blueprint skill integration for DXF/PDF drawings
