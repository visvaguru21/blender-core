# Toolchain and CLI Integration

Use `../../print-performance-audit/SKILL.md` for the authoritative workflow.
Discover binary paths, installed versions, `--help`, compatible machine/process/
filament profiles, supported flags, and actual output schema before slicing.
The macOS executable candidate is
`/Applications/BambuStudio.app/Contents/MacOS/BambuStudio`.

Skill scripts live under
`.agents/skills/adaptive-print-optimization/scripts/` relative to the repository root:

| Script | Role | Verify separately |
|---|---|---|
| `doctor.py` | Dependency and binary checks | Correct runtime/version and profile availability |
| `analyze.py` | Geometry and intent heuristics | Feature correctness and sampling coverage |
| `plan.py` | Zone/setting proposal | User constraints and actual implemented zones |
| `build_3mf.py` | Candidate modifier/archive construction | Units, transforms, metadata and slicer interpretation |
| `verify_slice.py` | Baseline/candidate slicing wrapper | Correct input identity, fresh artifacts, valid metrics |
| `optimize.py` | `run_optimization` orchestration | Actual slicing/budget results, not pipeline PASS alone |

Do not assume a particular result JSON field, output G-code name, machine profile,
or loaded setting without inspecting the command and raw output. Keep logs and
artifact hashes. Missing data and simulated fallback are blocked verification,
not zero time, zero material, or successful optimization.
