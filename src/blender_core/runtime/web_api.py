"""Developer Web API logic and repository introspection services for blender-core."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from typing import Any, Dict, List, Optional

from .capabilities import CapabilityRegistry
from .benchmarks import DEFAULT_BENCHMARKS, run_benchmark, run_all_benchmarks
from .security import resolve_in_scope

# Global in-memory async benchmark jobs registry
BENCHMARK_JOBS: Dict[str, Dict[str, Any]] = {}
BENCHMARK_LOCK = threading.Lock()

# Cached test count to prevent running pytest on every overview poll
_TEST_COUNT_CACHE: Dict[str, Any] = {"count": None, "timestamp": 0.0}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_test_collection_count(repo_root: Path) -> Optional[int]:
    """Dynamically get the live pytest collection count with a 30s cache."""
    now = time.time()
    if now - _TEST_COUNT_CACHE["timestamp"] < 30.0:
        return _TEST_COUNT_CACHE["count"]

    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        output = (proc.stdout or "") + "\n" + (proc.stderr or "")
        match = re.search(r"(\d+)\s+tests?\s+collected", output)
        if match:
            count = int(match.group(1))
            _TEST_COUNT_CACHE["count"] = count
            _TEST_COUNT_CACHE["timestamp"] = now
            return count
    except Exception:
        pass

    _TEST_COUNT_CACHE["count"] = None
    _TEST_COUNT_CACHE["timestamp"] = now
    return None


def get_repo_overview(repo_root: Path) -> Dict[str, Any]:
    """Return live repository overview, scope status, and architecture metrics."""
    repo_root = Path(repo_root).resolve()
    
    # Git info
    git_rev = "unknown"
    git_branch = "main"
    try:
        rev_proc = subprocess.run(
            ["git", "-C", str(repo_root), "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, timeout=5, check=False
        )
        if rev_proc.returncode == 0:
            git_rev = rev_proc.stdout.strip()
        branch_proc = subprocess.run(
            ["git", "-C", str(repo_root), "branch", "--show-current"],
            capture_output=True, text=True, timeout=5, check=False
        )
        if branch_proc.returncode == 0 and branch_proc.stdout.strip():
            git_branch = branch_proc.stdout.strip()
    except Exception:
        pass

    # Dynamic counts
    test_count = get_test_collection_count(repo_root)
    registry = CapabilityRegistry.discover(repo_root)
    skills_count = len(registry.all())
    benchmarks_count = len(DEFAULT_BENCHMARKS)

    return {
        "name": "blender-core",
        "version": "0.1.0",
        "active_scope": "Blender-first scene creation and modification through Blender MCP (docs/SCOPE.md)",
        "scope_exception": "scripts/web_ui.py and frontend/ are authorized development tooling to host the developer architecture dashboard, live system doctor, benchmark runner, and repository capability explorer. The legacy FDM optimizer is embedded for historical reference and Playwright compatibility.",
        "git_revision": git_rev,
        "git_branch": git_branch,
        "test_collection_count": test_count,
        "test_collection_status": "AVAILABLE" if test_count is not None else "UNAVAILABLE",
        "skills_count": skills_count,
        "benchmarks_count": benchmarks_count,
        "cad_backends": ["blender", "openscad", "build123d", "fusion"],
        "architecture_stages": ["DEFINE", "SPEC", "PLAN", "BUILD", "VERIFY", "REVIEW", "SHIP"],
        "gates": [
            {
                "id": "G1",
                "name": "PartSpec Schema Validation",
                "evaluator": "blender_core.spec.validate_spec",
                "type": "schema_gate",
                "description": "Validates parametric part specifications against jsonschema and clearances",
            },
            {
                "id": "G2",
                "name": "Dimensional Tolerance",
                "evaluator": "evaluators.DimensionalEvaluator",
                "type": "evaluator_class",
                "description": "Measures bounding box and feature clearances against required tolerance",
            },
            {
                "id": "G3",
                "name": "Watertight Topology",
                "evaluator": "evaluators.TopologyEvaluator",
                "type": "evaluator_class",
                "description": "Validates mesh watertightness, manifold integrity, and surface validity",
            },
            {
                "id": "G4",
                "name": "Manufacturing Readiness",
                "evaluator": "evaluators.ManufacturingEvaluator",
                "type": "evaluator_class",
                "description": "Audits build volume fit and slicer readiness",
            },
        ],
    }


def get_repo_features(repo_root: Path) -> List[Dict[str, Any]]:
    """Dynamically assemble features by querying CapabilityRegistry and core subsystems."""
    repo_root = Path(repo_root).resolve()
    features: List[Dict[str, Any]] = []

    # 1. Registered Skills from CapabilityRegistry
    registry = CapabilityRegistry.discover(repo_root)
    for skill in registry.all():
        raw_status = skill.status.value if hasattr(skill.status, "value") else str(skill.status)
        if raw_status == "active":
            status = "IMPLEMENTED"
            scope = "IN_SCOPE"
        elif raw_status == "experimental":
            status = "WORK_IN_PROGRESS"
            scope = "IN_SCOPE"
        elif raw_status == "reference-only":
            status = "REFERENCE_ONLY"
            scope = "OUT_OF_SCOPE"
        else:
            status = "UNKNOWN"
            scope = "IN_SCOPE"

        roles = [r.value if hasattr(r, "value") else str(r) for r in skill.lifecycle_roles]
        risk = skill.risk_level.value if hasattr(skill.risk_level, "value") else str(skill.risk_level)

        # Extract skill description from SKILL.md if present
        desc = f"Workflow skill for {skill.skill_id} ({', '.join(skill.intents)})"
        skill_md = repo_root / ".agents" / "skills" / skill.skill_id / "SKILL.md"
        if skill_md.is_file():
            try:
                content = skill_md.read_text(encoding="utf-8")
                if content.startswith("---\n"):
                    _, raw_fm, _ = content.split("---", 2)
                    for line in raw_fm.splitlines():
                        if line.startswith("description:"):
                            desc = line.split("description:", 1)[1].strip().strip('"\'')
                            break
            except Exception:
                pass

        features.append({
            "id": f"skill_{skill.skill_id}",
            "name": skill.skill_id,
            "category": "Agent Skill",
            "status": status,
            "scope": scope,
            "code_path": f".agents/skills/{skill.skill_id}/SKILL.md",
            "test_path": "tests/test_skill_workflow.py",
            "description": desc,
            "lifecycle_roles": roles,
            "risk_level": risk,
            "required_tools": skill.required_tools,
            "recovery_strategies": skill.recovery_strategies,
        })

    # 2. Core Runtime Subsystems
    core_subsystems = [
        {
            "id": "subsystem_lifecycle",
            "name": "6-Stage Task Lifecycle",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/lifecycle.py",
            "test_path": "tests/test_task_runtime.py",
            "description": "Enforces lifecycle transitions: DEFINE -> PLAN -> BUILD -> VERIFY -> REVIEW -> SHIP with gate requirements.",
            "lifecycle_roles": ["DEFINE", "PLAN", "BUILD", "VERIFY", "REVIEW", "SHIP"],
            "risk_level": "medium",
            "required_tools": [],
            "recovery_strategies": ["bounded-repair-attempts", "changed-action-fingerprint"],
        },
        {
            "id": "subsystem_store",
            "name": "Task State & Append-Only Event Store",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/store.py",
            "test_path": "tests/test_task_runtime.py",
            "description": "Maintains authoritative state.json, append-only events.jsonl, and SHA-256 artifact manifests.",
            "lifecycle_roles": ["DEFINE", "PLAN", "BUILD", "VERIFY", "REVIEW", "SHIP"],
            "risk_level": "low",
            "required_tools": [],
            "recovery_strategies": ["rebuild-state-from-events"],
        },
        {
            "id": "subsystem_gate_g1",
            "name": "PartSpec Schema Gate (G1)",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/spec/validate.py",
            "test_path": "tests/test_extended_adapters.py",
            "description": "Validates parametric part specifications against JSON Schema (Draft-07) and printer/clearance constraints.",
            "lifecycle_roles": ["DEFINE", "PLAN"],
            "risk_level": "low",
            "required_tools": [],
            "recovery_strategies": ["schema-error-reporting"],
        },
        {
            "id": "subsystem_evaluator_g2",
            "name": "DimensionalEvaluator (G2)",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/evaluators.py",
            "test_path": "tests/test_evaluators.py",
            "description": "Measures bounding box and feature clearances against specified tolerances using Trimesh.",
            "lifecycle_roles": ["VERIFY", "REVIEW"],
            "risk_level": "medium",
            "required_tools": [],
            "recovery_strategies": ["feature-measurement", "tolerance-check"],
        },
        {
            "id": "subsystem_evaluator_g3",
            "name": "TopologyEvaluator (G3)",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/evaluators.py",
            "test_path": "tests/test_evaluators.py",
            "description": "Evaluates mesh watertightness, manifold integrity, volume, and surface validity.",
            "lifecycle_roles": ["VERIFY", "REVIEW"],
            "risk_level": "medium",
            "required_tools": [],
            "recovery_strategies": ["mesh-repair", "retopology"],
        },
        {
            "id": "subsystem_evaluator_g4",
            "name": "ManufacturingEvaluator (G4)",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/evaluators.py",
            "test_path": "tests/test_evaluators.py",
            "description": "Checks build volume fit and slicer tool readiness (resolves to BLOCKED when Bambu Studio is missing).",
            "lifecycle_roles": ["VERIFY", "SHIP"],
            "risk_level": "medium",
            "required_tools": ["bambu_studio"],
            "recovery_strategies": ["reorient-part", "scale-adjustment"],
        },
        {
            "id": "subsystem_security",
            "name": "CommandPolicy Sandboxing",
            "category": "Runtime & QA",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/security.py",
            "test_path": "tests/test_runtime_hardening.py",
            "description": "Enforces executable allowlists, path traversal rejection (resolve_in_scope), and timeout limits.",
            "lifecycle_roles": ["BUILD", "VERIFY"],
            "risk_level": "low",
            "required_tools": [],
            "recovery_strategies": ["command-rejection", "safe-path-containment"],
        },
        {
            "id": "subsystem_benchmarks",
            "name": "10 Automated Regression Benchmarks",
            "category": "Benchmarks",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "src/blender_core/runtime/benchmarks.py",
            "test_path": "tests/test_benchmark_execution.py",
            "description": "Executes 10 named scenarios (enclosure, booleans, malformed-specification, tolerances, manifoldness).",
            "lifecycle_roles": ["VERIFY", "REVIEW"],
            "risk_level": "low",
            "required_tools": [],
            "recovery_strategies": ["benchmark-diagnostic-report"],
        },
        {
            "id": "subsystem_smart_remesh",
            "name": "Smart Remesh Dual Pipeline",
            "category": "Blender Core",
            "status": "IMPLEMENTED",
            "scope": "IN_SCOPE",
            "code_path": "scripts/blender/smart_remesh_ops.py",
            "test_path": "tests/test_smart_remesh.py",
            "description": "Dual remeshing pipelines in Blender 5.2: LoopDrop for hard-surface quad cleanup and Instant Meshes for organic retopology.",
            "lifecycle_roles": ["BUILD", "VERIFY"],
            "risk_level": "medium",
            "required_tools": ["blender"],
            "recovery_strategies": ["loopdrop-remesh", "organic-instant-meshes"],
        },
    ]
    features.extend(core_subsystems)

    # 3. Retained Legacy & Historical Modules
    legacy_modules = [
        {
            "id": "legacy_codegen",
            "name": "Phase D Multi-Backend CAD Codegen",
            "category": "CAD Codegen",
            "status": "REFERENCE_ONLY",
            "scope": "OUT_OF_SCOPE",
            "code_path": "src/blender_core/codegen/",
            "test_path": "tests/test_codegen.py",
            "description": "Converts PartSpec IR into OpenSCAD, build123d, Blender bpy, and Fusion 360 source code.",
            "lifecycle_roles": ["BUILD"],
            "risk_level": "high",
            "required_tools": ["openscad"],
            "recovery_strategies": ["code-template-fallback"],
        },
        {
            "id": "legacy_paramacraft",
            "name": "ParamaCraft Template Studio",
            "category": "CAD Codegen",
            "status": "REFERENCE_ONLY",
            "scope": "OUT_OF_SCOPE",
            "code_path": "src/blender_core/paramacraft/",
            "test_path": "tests/test_paramacraft.py",
            "description": "Catalog of 21 parametric OpenSCAD and build123d templates with web server and customizer.",
            "lifecycle_roles": ["BUILD"],
            "risk_level": "high",
            "required_tools": ["openscad"],
            "recovery_strategies": ["template-parameter-tuning"],
        },
        {
            "id": "legacy_nl_router",
            "name": "Natural Language CAD Intent Router",
            "category": "CAD Codegen",
            "status": "REFERENCE_ONLY",
            "scope": "OUT_OF_SCOPE",
            "code_path": "src/blender_core/nl_router.py",
            "test_path": "tests/test_openscad_ai_bridge.py",
            "description": "Maps natural language prompts to backend, templates, and skills.",
            "lifecycle_roles": ["DEFINE", "PLAN"],
            "risk_level": "medium",
            "required_tools": [],
            "recovery_strategies": ["prompt-clarification"],
        },
        {
            "id": "legacy_optimizer_rules",
            "name": "Explainable Slicer Rules Optimizer",
            "category": "Print Optimization",
            "status": "REFERENCE_ONLY",
            "scope": "OUT_OF_SCOPE",
            "code_path": "optimizer/rules.py",
            "test_path": "tests/test_optimizer_rules.py",
            "description": "Rule-based print parameter overrides based on intent, material, and printer profile.",
            "lifecycle_roles": ["PLAN", "MEASURE"],
            "risk_level": "high",
            "required_tools": [],
            "recovery_strategies": ["conservative-preset-fallback"],
        },
        {
            "id": "legacy_orientation_advisor",
            "name": "Build Orientation Advisor",
            "category": "Print Optimization",
            "status": "REFERENCE_ONLY",
            "scope": "OUT_OF_SCOPE",
            "code_path": "optimizer/orientation_advisor.py",
            "test_path": "tests/test_optimizer_api.py",
            "description": "Multi-objective build rotation advisor evaluating overhang area, Z-height, and bed contact.",
            "lifecycle_roles": ["PLAN"],
            "risk_level": "high",
            "required_tools": [],
            "recovery_strategies": ["stable-bed-face-selection"],
        },
    ]
    features.extend(legacy_modules)

    return features


def get_repo_doctor(repo_root: Path) -> Dict[str, Any]:
    """Execute live system doctor diagnostics matching scripts/doctor.py."""
    repo_root = Path(repo_root).resolve()
    checks: Dict[str, Any] = {
        "python_packages": {},
        "binaries": {},
        "bambu_studio": {},
        "smart_remesh": {},
        "directories": {},
        "ports": {},
        "overall_status": "OK",
    }
    all_ok = True

    # 1. Python packages
    critical_pkgs = ["trimesh", "numpy", "build123d", "jsonschema"]
    optional_pkgs = ["pydantic", "fastapi"]
    for pkg in critical_pkgs + optional_pkgs:
        available = False
        version = None
        try:
            import importlib.metadata
            version = importlib.metadata.version(pkg)
            available = True
        except Exception:
            try:
                mod = __import__(pkg)
                available = True
                version = getattr(mod, "__version__", "installed")
            except ImportError:
                if pkg in critical_pkgs:
                    all_ok = False
        checks["python_packages"][pkg] = {
            "available": available,
            "version": version,
            "critical": pkg in critical_pkgs,
        }

    # 2. Binaries
    bin_candidates = {
        "openscad": ["openscad", "/opt/homebrew/bin/openscad", "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD"],
        "blender": ["blender", "/opt/homebrew/bin/blender", "/Applications/Blender.app/Contents/MacOS/Blender"],
    }
    for name, cands in bin_candidates.items():
        found_path = None
        for c in cands:
            if os.path.isabs(c):
                if os.path.isfile(c) and os.access(c, os.X_OK):
                    found_path = c
                    break
            else:
                p = shutil.which(c)
                if p:
                    found_path = p
                    break
        version = None
        if found_path:
            try:
                res = subprocess.run([found_path, "--version"], capture_output=True, text=True, timeout=5)
                out = (res.stdout or res.stderr).strip().splitlines()
                if out:
                    version = out[0]
            except Exception:
                pass
        checks["binaries"][name] = {
            "available": bool(found_path),
            "path": found_path,
            "version": version,
        }

    # 3. Bambu Studio app & machine profile
    bambu_app = "/Applications/BambuStudio.app"
    machine_profile = "/Applications/BambuStudio.app/Contents/Resources/profiles/BBL/machine/Bambu Lab P1S 0.4 nozzle.json"
    bambu_cli = "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio"
    cli_responsive = False
    if os.path.exists(bambu_cli):
        try:
            subprocess.run([bambu_cli, "--help"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            cli_responsive = True
        except Exception:
            pass
    checks["bambu_studio"] = {
        "app_installed": os.path.exists(bambu_app),
        "profile_available": os.path.exists(machine_profile),
        "cli_responsive": cli_responsive,
        "profile_path": machine_profile if os.path.exists(machine_profile) else None,
    }

    # 4. Smart Remesh extension
    home = Path.home()
    ext_path = None
    im_ready = False
    if sys.platform == "darwin":
        blender_sup = home / "Library" / "Application Support" / "Blender"
        if blender_sup.is_dir():
            found = list(blender_sup.glob("*/extensions/*/smart_remesh"))
            if found:
                ext_path = str(found[0])
                im_bin = found[0] / "bin" / "Instant Meshes"
                im_ready = im_bin.is_file() and os.access(im_bin, os.X_OK)

    checks["smart_remesh"] = {
        "extension_installed": bool(ext_path),
        "extension_path": ext_path,
        "instant_meshes_ready": im_ready,
    }

    # 5. Directories writable
    for dirname in ["artifacts", "scratch"]:
        dirpath = repo_root / dirname
        writable = False
        try:
            dirpath.mkdir(parents=True, exist_ok=True)
            test_file = dirpath / ".doctor_test"
            test_file.write_text("ok", encoding="utf-8")
            test_file.unlink()
            writable = True
        except Exception:
            all_ok = False
        checks["directories"][dirname] = {
            "path": str(dirpath),
            "writable": writable,
        }

    # 6. Ports check
    for port in [8080, 8765, 8766]:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        in_use = False
        try:
            res = sock.connect_ex(("127.0.0.1", port))
            in_use = (res == 0)
        finally:
            sock.close()
        checks["ports"][str(port)] = {
            "in_use": in_use,
            "status": "In use" if in_use else "Available",
        }

    checks["overall_status"] = "OK" if all_ok else "DEGRADED"
    return checks


def get_repo_skills(repo_root: Path) -> List[Dict[str, Any]]:
    """Return serializable metadata for all 13 skills from CapabilityRegistry."""
    repo_root = Path(repo_root).resolve()
    registry = CapabilityRegistry.discover(repo_root)
    skills = []
    for skill in registry.all():
        data = skill.to_dict()
        skills.append(data)
    return skills


def get_repo_benchmarks() -> List[Dict[str, Any]]:
    """Return the 10 benchmark definitions with malformed-specification."""
    return [b.to_dict() for b in DEFAULT_BENCHMARKS]


def _execute_benchmark_worker(job_id: str, benchmark_id: str, repo_root: Path):
    """Background thread worker that executes benchmark(s) without blocking HTTP thread."""
    start_time = time.perf_counter()
    with BENCHMARK_LOCK:
        BENCHMARK_JOBS[job_id]["status"] = "RUNNING"
        BENCHMARK_JOBS[job_id]["started_at"] = _utc_now()

    try:
        scratch_dir = repo_root / "scratch" / "benchmarks" / job_id
        scratch_dir.mkdir(parents=True, exist_ok=True)

        if benchmark_id == "all":
            result = run_all_benchmarks(repo_root, scratch_root=scratch_dir)
        else:
            result = run_benchmark(benchmark_id, repo_root, scratch_root=scratch_dir)

        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        with BENCHMARK_LOCK:
            BENCHMARK_JOBS[job_id]["status"] = "COMPLETED"
            BENCHMARK_JOBS[job_id]["duration_ms"] = duration_ms
            BENCHMARK_JOBS[job_id]["result"] = result
            BENCHMARK_JOBS[job_id]["completed_at"] = _utc_now()
    except Exception as exc:
        duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
        with BENCHMARK_LOCK:
            BENCHMARK_JOBS[job_id]["status"] = "FAILED"
            BENCHMARK_JOBS[job_id]["duration_ms"] = duration_ms
            BENCHMARK_JOBS[job_id]["error"] = str(exc)
            BENCHMARK_JOBS[job_id]["completed_at"] = _utc_now()


def dispatch_benchmark_job(benchmark_id: str, repo_root: Path) -> Dict[str, Any]:
    """Start an asynchronous benchmark job and return immediately with 202 Accepted payload."""
    repo_root = Path(repo_root).resolve()
    valid_ids = [b.benchmark_id for b in DEFAULT_BENCHMARKS] + ["all"]
    if benchmark_id not in valid_ids:
        raise ValueError(f"Unknown benchmark id: {benchmark_id}. Valid options: {valid_ids}")

    job_id = f"bench_{uuid.uuid4().hex[:8]}"
    job_record = {
        "job_id": job_id,
        "benchmark_id": benchmark_id,
        "status": "QUEUED",
        "created_at": _utc_now(),
        "started_at": None,
        "completed_at": None,
        "duration_ms": None,
        "result": None,
        "error": None,
    }

    with BENCHMARK_LOCK:
        BENCHMARK_JOBS[job_id] = job_record

    worker = threading.Thread(
        target=_execute_benchmark_worker,
        args=(job_id, benchmark_id, repo_root),
        daemon=True,
    )
    worker.start()

    return {"job_id": job_id, "status": "QUEUED", "benchmark_id": benchmark_id}


def get_benchmark_job(job_id: str) -> Optional[Dict[str, Any]]:
    """Retrieve the status and results of a dispatched benchmark job."""
    with BENCHMARK_LOCK:
        return BENCHMARK_JOBS.get(job_id)


def list_benchmark_jobs() -> List[Dict[str, Any]]:
    """Return all benchmark jobs ordered newest first."""
    with BENCHMARK_LOCK:
        jobs = list(BENCHMARK_JOBS.values())
    jobs.sort(key=lambda j: j.get("created_at", ""), reverse=True)
    return jobs


def get_repo_tools_blender(repo_root: Path) -> Dict[str, Any]:
    """Report checked-in MCP tools plus a real Blender bridge handshake."""
    repo_root = Path(repo_root).resolve()

    # The checked-in MCP server is the portable source of truth.  Parse it rather
    # than importing the optional MCP dependency or a workstation-specific cache.
    import ast
    from blender_core.mcp.bridge_protocol import (
        BRIDGE_HOST,
        BRIDGE_PORT,
        BRIDGE_PROTOCOL,
        BridgeClient,
        BridgeError,
    )

    mcp_source = repo_root / "src" / "blender_core" / "mcp" / "blender_server.py"
    mcp_tools = []
    if mcp_source.is_file():
        try:
            tree = ast.parse(mcp_source.read_text(encoding="utf-8"), filename=str(mcp_source))
            for node in tree.body:
                if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                is_tool = any(
                    isinstance(decorator, ast.Call)
                    and isinstance(decorator.func, ast.Attribute)
                    and isinstance(decorator.func.value, ast.Name)
                    and decorator.func.value.id == "mcp"
                    and decorator.func.attr == "tool"
                    for decorator in node.decorator_list
                )
                if not is_tool:
                    continue
                mcp_tools.append({
                    "tool_name": node.name,
                    "description": ast.get_docstring(node) or "",
                    "source_path": str(mcp_source.relative_to(repo_root)),
                    "parameters": [argument.arg for argument in node.args.args],
                })
        except (OSError, SyntaxError):
            mcp_tools = []

    bridge_status = {
        "host": BRIDGE_HOST,
        "port": BRIDGE_PORT,
        "protocol": BRIDGE_PROTOCOL,
        "available": False,
    }
    bridge = BridgeClient(connect_timeout=0.25, request_timeout=0.5)
    try:
        bridge_status["available"] = bridge.call("ping") == "pong"
    except BridgeError as error:
        bridge_status["error"] = str(error)
    finally:
        bridge.close()

    # Authoritative source for Blender automation scripts:
    scripts_dir = repo_root / "scripts" / "blender"
    blender_scripts = []
    if scripts_dir.is_dir():
        for py_file in sorted(scripts_dir.glob("*.py")):
            doc = ""
            try:
                content = py_file.read_text(encoding="utf-8")
                # Extract first docstring if available
                match = re.search(r'"""(.*?)"""', content, re.DOTALL)
                if match:
                    doc = match.group(1).strip()
            except Exception:
                pass
            blender_scripts.append({
                "script_name": py_file.name,
                "path": str(py_file.relative_to(repo_root)),
                "size_bytes": py_file.stat().st_size,
                "docstring": doc,
            })

    return {
        "mcp_tools_count": len(mcp_tools),
        "mcp_tools": mcp_tools,
        "mcp_schemas_source": str(mcp_source.relative_to(repo_root)),
        "bridge": bridge_status,
        "blender_scripts_count": len(blender_scripts),
        "blender_scripts": blender_scripts,
        "scripts_source": str(scripts_dir.relative_to(repo_root)),
    }


def get_repo_artifacts(repo_root: Path) -> List[Dict[str, Any]]:
    """Scan artifacts/ for recent tasks, state.json, and gate results."""
    repo_root = Path(repo_root).resolve()
    artifacts_dir = repo_root / "artifacts"
    if not artifacts_dir.is_dir():
        return []

    tasks = []
    for task_path in sorted(artifacts_dir.iterdir(), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True):
        if not task_path.is_dir() or task_path.name.startswith("."):
            continue

        state_file = task_path / "state.json"
        state_data = {}
        if state_file.is_file():
            try:
                state_data = json.loads(state_file.read_text(encoding="utf-8"))
            except Exception:
                pass

        file_count = sum(1 for _ in task_path.rglob("*") if _.is_file())
        tasks.append({
            "task_id": task_path.name,
            "path": str(task_path.relative_to(repo_root)),
            "file_count": file_count,
            "has_state": state_file.is_file(),
            "status": state_data.get("lifecycle_phase", "INITIALIZED"),
            "gates": state_data.get("gates", {}),
            "updated_at": datetime.fromtimestamp(task_path.stat().st_mtime, timezone.utc).isoformat(),
        })

    return tasks[:30]


def get_lithophane_filaments() -> List[Dict[str, Any]]:
    """List all registered empirical filament profiles."""
    from ..lithophane import list_filament_profiles
    return [p.to_dict() for p in list_filament_profiles()]


def get_lithophane_presets() -> List[Dict[str, Any]]:
    """Pre-configured standard manufacturing presets."""
    return [
        {
            "id": "flat_framed_100",
            "name": "Flat Framed Standard (100x100mm)",
            "shape": "flat",
            "width_mm": 100.0,
            "height_mm": 100.0,
            "min_thickness_mm": 0.8,
            "max_thickness_mm": 3.0,
            "mount_type": "frame_border",
            "border_width_mm": 3.0,
        },
        {
            "id": "curved_arc_120",
            "name": "Self-Standing Curved Arc (120°)",
            "shape": "curved_arc",
            "width_mm": 120.0,
            "height_mm": 90.0,
            "radius_mm": 60.0,
            "arc_angle_deg": 120.0,
            "min_thickness_mm": 0.8,
            "max_thickness_mm": 3.0,
            "mount_type": "frame_border",
            "border_width_mm": 3.0,
        },
        {
            "id": "cylinder_tealight",
            "name": "360° Cylinder Tea-Light Lantern",
            "shape": "cylinder",
            "width_mm": 150.0,
            "height_mm": 80.0,
            "radius_mm": 40.0,
            "min_thickness_mm": 0.8,
            "max_thickness_mm": 2.8,
            "mount_type": "frame_border",
            "border_width_mm": 2.5,
        },
        {
            "id": "instax_stand_rebate",
            "name": "Photo Stand Rebate Plate (Instax Mini)",
            "shape": "flat",
            "width_mm": 65.0,
            "height_mm": 90.0,
            "min_thickness_mm": 0.8,
            "max_thickness_mm": 2.8,
            "mount_type": "dual_rail_rebate",
            "border_width_mm": 2.5,
        },
    ]


def generate_lithophane_job(
    image_data: Union[bytes, str, Path],
    spec_dict: Dict[str, Any],
    repo_root: Path,
) -> Dict[str, Any]:
    """Execute lithophane generation job from REST API."""
    import base64
    import uuid
    from ..lithophane import (
        ColorMode,
        LithophaneSpec,
        build_3mf_package,
        decompose_cmykw_layers,
        export_binary_stl,
        generate_lithophane_mesh,
        get_filament_profile,
        process_image_to_thickness,
    )

    repo_root = Path(repo_root).resolve()
    task_id = f"litho_{uuid.uuid4().hex[:8]}"
    outdir = repo_root / "artifacts" / task_id / "rev1"
    outdir.mkdir(parents=True, exist_ok=True)

    if not image_data:
        from PIL import Image
        img = Image.new("RGB", (300, 300), (240, 240, 240))
        img_path = outdir / "source_image.png"
        img.save(img_path)
    elif isinstance(image_data, str) and (image_data.startswith("data:image") or ";base64," in image_data):
        header, b64_str = image_data.split(";base64,", 1)
        raw_bytes = base64.b64decode(b64_str)
        img_path = outdir / "source_image.png"
        img_path.write_bytes(raw_bytes)
    elif isinstance(image_data, (bytes, bytearray)):
        img_path = outdir / "source_image.png"
        img_path.write_bytes(image_data)
    elif isinstance(image_data, (str, Path)) and Path(image_data).is_file():
        img_path = Path(image_data)
    else:
        from PIL import Image
        img = Image.new("RGB", (300, 300), (240, 240, 240))
        img_path = outdir / "source_image.png"
        img.save(img_path)

    spec = LithophaneSpec.from_dict(spec_dict)
    filament = get_filament_profile(spec.filament_id)

    thickness_grid, rgb_grid = process_image_to_thickness(img_path, spec, filament)

    if spec.color_mode == ColorMode.CMYKW_SUBTRACTIVE:
        layers = decompose_cmykw_layers(rgb_grid, spec)
        mesh_volumes = {}
        for layer_name, layer_thick in layers.items():
            sub_spec = LithophaneSpec.from_dict(spec.to_dict())
            sub_spec.add_mouse_ears = (layer_name == "white")
            v, f = generate_lithophane_mesh(layer_thick, sub_spec)
            mesh_volumes[layer_name] = (v, f)

        p_3mf = outdir / "lithophane_cmykw_ams.3mf"
        filament_mapping = {"white": 1, "cyan": 2, "magenta": 3, "yellow": 4}
        build_3mf_package(mesh_volumes, p_3mf, filament_mapping=filament_mapping, layer_height=spec.layer_height_mm)
        threemf_rel = str(p_3mf.relative_to(repo_root))

        p_stl = outdir / "lithophane_white_substrate.stl"
        export_binary_stl(mesh_volumes["white"][0], mesh_volumes["white"][1], p_stl)
        stl_rel = str(p_stl.relative_to(repo_root))

        vert_count = sum(len(v) for v, _ in mesh_volumes.values())
        face_count = sum(len(f) for _, f in mesh_volumes.values())
    else:
        verts, faces = generate_lithophane_mesh(thickness_grid, spec)
        vert_count = len(verts)
        face_count = len(faces)

        p_stl = outdir / "lithophane_model.stl"
        export_binary_stl(verts, faces, p_stl)
        stl_rel = str(p_stl.relative_to(repo_root))

        p_3mf = outdir / "lithophane_bambu.3mf"
        build_3mf_package({"lithophane": (verts, faces)}, p_3mf, layer_height=spec.layer_height_mm)
        threemf_rel = str(p_3mf.relative_to(repo_root))

    state = {
        "task_id": task_id,
        "spec": spec.to_dict(),
        "filament": filament.to_dict(),
        "vertex_count": vert_count,
        "face_count": face_count,
        "stl_path": stl_rel,
        "threemf_path": threemf_rel,
    }
    (outdir / "state.json").write_text(json.dumps(state, indent=2))
    return state
