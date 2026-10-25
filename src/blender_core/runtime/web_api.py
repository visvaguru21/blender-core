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
from typing import Any, Callable, Dict, List, Optional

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
    """Return selectable, calibration, gated, and legacy versioned presets."""
    from ..lithophane import get_preset_catalog
    return get_preset_catalog(include_legacy=True)


def generate_lithophane_job(
    image_data: Union[bytes, str, Path],
    spec_dict: Dict[str, Any],
    repo_root: Path,
    *,
    run_blender: bool = False,
    task_id: Optional[str] = None,
    on_stage: Optional[Callable[[str], None]] = None,
    allow_experimental_shapes: bool = False,
) -> Dict[str, Any]:
    """Execute a validated monochrome panel job and audit the published STL."""
    import base64
    import binascii
    from hashlib import sha256
    from dataclasses import replace
    import io
    import numpy as np
    import uuid
    import re
    from ..lithophane import (
        ColorMode,
        LithophaneSpec,
        MountType,
        ShapeType,
        audit_3mf,
        audit_mesh,
        audit_stl,
        build_3mf_package,
        export_binary_stl,
        generate_lithophane_mesh,
        get_filament_profile,
        process_image_to_thickness,
    )
    from PIL import Image, UnidentifiedImageError

    repo_root = Path(repo_root).resolve()
    def stage(name: str) -> None:
        if on_stage is not None:
            on_stage(name)
    if not image_data:
        raise ValueError("A source photograph is required; no placeholder model was generated")
    spec = LithophaneSpec.from_dict(spec_dict)
    if spec.lamp_adapter_id is not None and not run_blender:
        raise ValueError("The lamp adapter requires Blender assembly validation; enable run_blender or --blender")
    experimental_shape = spec.shape not in (ShapeType.FLAT, ShapeType.CURVED_ARC)
    if experimental_shape and not allow_experimental_shapes:
        raise ValueError(
            f"Shape '{spec.shape.value}' is gated until its seam/opening geometry passes release checks"
        )
    if experimental_shape and run_blender:
        raise ValueError("Experimental shapes require the mesh-only path until Blender validation is implemented")
    if spec.color_mode != ColorMode.MONOCHROME:
        raise ValueError("Color mode is gated until non-overlapping material bodies pass QA")
    if spec.mount_type not in (MountType.NONE, MountType.FRAME_BORDER):
        raise ValueError(f"Mount '{spec.mount_type.value}' is not geometry-verified")
    if spec.buttress.enabled or spec.add_mouse_ears:
        raise ValueError(
            "Modeled fins and mouse ears are gated until joined-component checks pass; "
            "use a slicer brim or separate verified stand"
        )

    if isinstance(image_data, str):
        if not image_data.startswith("data:image/") or ";base64," not in image_data:
            raise ValueError("REST image input must be an image data URL")
        _, encoded = image_data.split(";base64,", 1)
        try:
            raw_bytes = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Image data URL contains invalid base64 data") from exc
    elif isinstance(image_data, (bytes, bytearray)):
        raw_bytes = bytes(image_data)
    else:
        raise TypeError("Image input must be encoded image bytes or a data URL")

    if not raw_bytes:
        raise ValueError("The uploaded image is empty")
    if len(raw_bytes) > 24 * 1024 * 1024:
        raise ValueError("Decoded image exceeds the 24 MiB lithophane input limit")

    try:
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            source_format = (probe.format or "").upper()
            source_size = probe.size
            if source_format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError(f"Unsupported image format '{source_format or 'unknown'}'")
            if source_size[0] <= 0 or source_size[1] <= 0:
                raise ValueError("Image dimensions must be positive")
            if source_size[0] * source_size[1] > 40_000_000:
                raise ValueError("Decoded image exceeds the 40 megapixel safety limit")
            probe.verify()
    except UnidentifiedImageError as exc:
        raise ValueError("Uploaded data is not a recognized image") from exc

    suffix = {"PNG": ".png", "JPEG": ".jpg", "WEBP": ".webp"}[source_format]
    if task_id is None:
        task_id = f"litho_{uuid.uuid4().hex[:8]}"
    elif re.fullmatch(r"litho_[0-9a-f]{8,32}", task_id) is None:
        raise ValueError("Invalid lithophane task ID")
    task_dir = repo_root / "artifacts" / task_id
    outdir = task_dir / "rev1"
    outdir.mkdir(parents=True, exist_ok=False)
    img_path = outdir / f"source_image{suffix}"
    img_path.write_bytes(raw_bytes)

    stage("processing_image")
    filament = get_filament_profile(spec.filament_id, strict=True)
    thickness_grid, rgb_grid, image_meta, processed_lum = process_image_to_thickness(
        img_path, spec, filament, return_metadata=True, return_luminance=True,
    )
    image_meta["source_sha256"] = sha256(raw_bytes).hexdigest()
    image_meta["normalized_rgb_sha256"] = sha256(rgb_grid.tobytes()).hexdigest()
    image_meta["thickness_field_sha256"] = sha256(thickness_grid.tobytes()).hexdigest()
    normalized_path = outdir / "normalized_image.png"
    Image.fromarray((np.clip(rgb_grid, 0.0, 1.0) * 255.0).round().astype("uint8"), mode="RGB").save(normalized_path)
    # A fixed-exposure approximation from the exact export thickness field.
    # Absolute transmission is provisional until this filament/process/light
    # combination has been measured; no per-image auto-leveling is applied.
    preview_path = outdir / "backlit_thickness_preview.png"
    if spec.calibration_profile:
        from ..lithophane.calibration import calibrated_transmission
        transmission = calibrated_transmission(thickness_grid, spec.calibration_profile)
    else:
        transmission = np.exp(-filament.extinction_coeff_mu * thickness_grid)
    Image.fromarray(np.rint(255.0 * transmission).astype("uint8"), mode="L").save(preview_path)
    gray_path = outdir / "normalized_grayscale.png"
    Image.fromarray(np.rint(np.clip(processed_lum, 0, 1) * 255).astype("uint8"), mode="L").save(gray_path)
    fraction = np.clip((thickness_grid - spec.min_thickness_mm) /
                       (spec.max_thickness_mm - spec.min_thickness_mm), 0, 1)
    heatmap_rgb = np.stack((fraction, 1.0 - np.abs(2 * fraction - 1.0), 1.0 - fraction), axis=-1)
    heatmap_path = outdir / "thickness_heatmap.png"
    Image.fromarray(np.rint(255 * heatmap_rgb).astype("uint8"), mode="RGB").save(heatmap_path)
    # Neutral directional relief shading visualizes local slopes only. It is
    # independent of the optical model and does not represent a slicer render.
    dz, dx = np.gradient(thickness_grid.astype(np.float64), spec.pitch_mm, spec.pitch_mm)
    relief_normal = np.stack((-dx, -dz, np.ones_like(dx)), axis=-1)
    relief_normal /= np.linalg.norm(relief_normal, axis=-1, keepdims=True)
    light_direction = np.array([-0.4, -0.5, 1.0], dtype=np.float64)
    light_direction /= np.linalg.norm(light_direction)
    neutral_shading = np.clip(0.25 + 0.75 * np.maximum(0, relief_normal @ light_direction), 0, 1)
    shaded_path = outdir / "neutral_relief_shading.png"
    Image.fromarray(np.rint(255 * neutral_shading).astype("uint8"), mode="L").save(shaded_path)

    # The pure mesh generator produces the photo panel; the Blender worker
    # assembles an explicitly requested adapter before any export is published.
    panel_spec = replace(spec, lamp_adapter_id=None) if spec.lamp_adapter_id else spec
    stage("generating_mesh")
    adaptive_report = None
    if spec.adaptive_max_thickness_error_mm is not None:
        if spec.shape not in (ShapeType.FLAT, ShapeType.CURVED_ARC):
            raise ValueError("Adaptive sampling currently supports only flat and curved-arc panels")
        from ..lithophane.mesh_engine import apply_frame_border, generate_flat_mesh, generate_curved_arc_mesh
        from ..lithophane.adaptive import sample_conforming_grid
        framed = apply_frame_border(thickness_grid, panel_spec)
        sampled, row_ids, col_ids, adaptive_report = sample_conforming_grid(
            framed, spec.adaptive_max_thickness_error_mm,
            preserve_columns=spec.shape == ShapeType.CURVED_ARC,
        )
        total_width = spec.width_mm + (2 * spec.border_width_mm if spec.mount_type == MountType.FRAME_BORDER else 0)
        total_height = spec.height_mm + (2 * spec.border_width_mm if spec.mount_type == MountType.FRAME_BORDER else 0)
        x_fraction = (framed.shape[1] - 1 - col_ids[::-1]) / (framed.shape[1] - 1)
        x_coords = total_width * x_fraction
        z_coords = total_height * (1 - row_ids / (framed.shape[0] - 1))
        if spec.shape == ShapeType.FLAT:
            verts, faces = generate_flat_mesh(sampled, panel_spec, mesh_x_mm=x_coords,
                                              mesh_z_mm=z_coords, preframed=True)
        else:
            theta = (x_fraction - 0.5) * np.deg2rad(spec.arc_angle_deg)
            verts, faces = generate_curved_arc_mesh(sampled, panel_spec, mesh_theta_rad=theta,
                                                    mesh_z_mm=z_coords, preframed=True)
    else:
        verts, faces = generate_lithophane_mesh(thickness_grid, panel_spec)
    expected_width = None
    if spec.shape in (ShapeType.FLAT, ShapeType.CIRCULAR_FLAT):
        expected_width = spec.width_mm + (
            2.0 * spec.border_width_mm if spec.mount_type == MountType.FRAME_BORDER else 0.0
        )
    expected_height = None if spec.shape == ShapeType.GLOBE else spec.height_mm + (
        2.0 * spec.border_width_mm if spec.mount_type == MountType.FRAME_BORDER else 0.0
    )
    memory_qa = audit_mesh(
        verts,
        faces,
        expected_width_mm=expected_width,
        expected_height_mm=expected_height,
    )
    if memory_qa["status"] != "PASS":
        failed_state = {
            "task_id": task_id,
            "status": "FAILED",
            "spec": spec.to_dict(),
            "image": image_meta,
            "qa": {"generated_mesh": memory_qa},
        }
        state_text = json.dumps(failed_state, indent=2)
        (outdir / "state.json").write_text(state_text, encoding="utf-8")
        (task_dir / "state.json").write_text(state_text, encoding="utf-8")
        raise ValueError("Generated mesh failed geometry QA: " + "; ".join(memory_qa["errors"]))
    from ..lithophane.print_handoff import evaluate_print_fit, slicing_guidance

    blender_report = None
    blender_mesh_qa = None
    adapter_report = None
    if run_blender:
        stage("validating_blender")
        blender_bin = os.environ.get("BLENDER_BIN", "/opt/homebrew/bin/blender")
        worker_script = repo_root / "scripts" / "blender_lithophane_validate.py"
        if not Path(blender_bin).is_file():
            raise ValueError(f"Required Blender executable is unavailable: {blender_bin}")
        if not worker_script.is_file():
            raise ValueError(f"Blender lithophane worker is unavailable: {worker_script}")

        mesh_input = outdir / "input_mesh.npz"
        spec_input = outdir / "resolved_spec.json"
        np.savez_compressed(mesh_input, vertices=verts, faces=faces)
        spec_input.write_text(json.dumps(spec.to_dict(), indent=2), encoding="utf-8")
        command = [
            blender_bin,
            "--background",
            "--python-exit-code", "1",
            "--python", str(worker_script),
            "--",
            "--repo-root", str(repo_root),
            "--mesh", str(mesh_input),
            "--spec", str(spec_input),
            "--output-dir", str(outdir),
        ]
        try:
            completed = subprocess.run(
                command,
                cwd=str(repo_root),
                capture_output=True,
                text=True,
                timeout=300 if spec.lamp_adapter_id else 120,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            limit = 300 if spec.lamp_adapter_id else 120
            raise ValueError(f"Blender evaluated-mesh validation exceeded {limit} seconds") from exc
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout or "unknown Blender failure").strip()
            raise ValueError(f"Blender evaluated-mesh validation failed: {detail[-1000:]}")

        blender_report = json.loads((outdir / "blender_geometry_audit.json").read_text(encoding="utf-8"))
        evaluated_data = np.load(outdir / "blender_evaluated_mesh.npz")
        verts = evaluated_data["vertices"]
        faces = evaluated_data["faces"]
        blender_mesh_qa = audit_mesh(
            verts,
            faces,
            expected_width_mm=expected_width,
            expected_height_mm=expected_height,
        )
        if blender_report.get("status") != "PASS" or blender_mesh_qa["status"] != "PASS":
            raise ValueError("Blender evaluated mesh failed geometry QA")
        if spec.lamp_adapter_id is not None:
            adapter_report = json.loads((outdir / "lamp_adapter_audit.json").read_text(encoding="utf-8"))
            if adapter_report.get("status") != "PASS":
                raise ValueError("Lamp adapter failed fitted-collar preservation or assembly checks")

    p_stl = outdir / "lithophane_model.stl"
    stage("exporting")
    export_binary_stl(verts, faces, p_stl)
    export_qa = audit_stl(
        p_stl,
        expected_width_mm=expected_width,
        expected_height_mm=expected_height,
    )
    if export_qa["status"] != "PASS":
        raise ValueError("Published STL failed reload QA: " + "; ".join(export_qa.get("errors", [])))
    print_fit = evaluate_print_fit(export_qa, spec.printer_volume_mm, spec.brim_width_mm)

    p_3mf = outdir / "lithophane_geometry.3mf"
    build_3mf_package({"lithophane": (verts, faces)}, p_3mf, layer_height=spec.layer_height_mm)
    threemf_qa = audit_3mf(
        p_3mf,
        expected_vertex_count=len(verts),
        expected_face_count=len(faces),
        expected_bounds_mm=np.array([verts.min(axis=0), verts.max(axis=0)]),
    )
    if threemf_qa["status"] != "PASS":
        raise ValueError("Published 3MF failed geometry round-trip QA: " + "; ".join(threemf_qa["errors"]))
    stl_rel = str(p_stl.relative_to(repo_root))
    threemf_rel = str(p_3mf.relative_to(repo_root))
    recipe = {
        "schema_version": 1,
        "status": "generic_unverified",
        "units": "millimeter",
        "shape": spec.shape.value,
        "image_area_mm": [spec.width_mm, spec.height_mm],
        "total_thickness_mm": [spec.min_thickness_mm, spec.max_thickness_mm],
        "filament": filament.to_dict(),
        "calibration_status": "user_calibrated" if spec.calibration_profile else "generic_uncalibrated",
        "printer_fit": print_fit,
        "guidance": slicing_guidance(spec.layer_height_mm, spec.nozzle_diameter_mm),
        "slicer_import": "BLOCKED",
        "physical_print": "BLOCKED",
    }
    recipe_path = outdir / "print_recipe.json"
    recipe_path.write_text(json.dumps(recipe, indent=2), encoding="utf-8")
    recipe_bytes = recipe_path.read_bytes()

    state = {
        "task_id": task_id,
        "revision": "rev1",
        "status": "COMPLETED",
        "spec": spec.to_dict(),
        "resource_estimate": spec.estimate_panel_resources(),
        "adaptive_sampling": adaptive_report,
        "experimental_shape": experimental_shape,
        "filament": filament.to_dict(),
        "image": image_meta,
        "vertex_count": len(verts),
        "face_count": len(faces),
        "stl_path": stl_rel,
        "threemf_path": threemf_rel,
        "artifacts": [
            {
                "kind": "stl",
                "path": stl_rel,
                "bytes": export_qa["artifact_bytes"],
                "sha256": export_qa["sha256"],
                "gate": "PASS",
            },
            {
                "kind": "geometry_3mf",
                "path": threemf_rel,
                "bytes": threemf_qa["artifact_bytes"],
                "sha256": threemf_qa["sha256"],
                "gate": "PASS",
                "note": "Geometry round trip passed; target-slicer import was not executed",
            },
            {
                "kind": "print_recipe",
                "path": str(recipe_path.relative_to(repo_root)),
                "bytes": len(recipe_bytes),
                "sha256": sha256(recipe_bytes).hexdigest(),
                "gate": "PASS",
                "note": "Generic slicer handoff; settings and toolpaths are not validated",
            },
        ],
        "qa": {
            "generated_mesh": memory_qa,
            "blender_audit": blender_report,
            "blender_evaluated_mesh": blender_mesh_qa,
            "published_stl": export_qa,
            "published_3mf": threemf_qa,
            "print_fit": print_fit,
        },
        "print_guidance": slicing_guidance(spec.layer_height_mm, spec.nozzle_diameter_mm),
        "gates": {
            "specification": "PASS",
            "image_normalization": "PASS",
            "topology_and_dimensions": "PASS",
            "geometry": "BLOCKED",
            "stl_reload": "PASS",
            "3mf_geometry_reload": "PASS",
            "blender_evaluated_export": "PASS" if run_blender else "BLOCKED",
            "self_intersection": "BLOCKED",
            "slicer_import": "BLOCKED",
            "printer_envelope": print_fit["status"],
            "physical_optics": "BLOCKED",
            "advanced_shape_release": "BLOCKED" if experimental_shape else "NOT_APPLICABLE",
        },
        "limitations": [
            "User calibration still needs a physical tone-verification print" if spec.calibration_profile else
            "Filament optical coefficients are uncalibrated for the user's spool",
            *([] if run_blender else ["No Blender evaluated-mesh run was requested for this job"]),
            "3MF slicer interpretation and physical print quality remain unverified",
            *(["Experimental shape: seam, opening, support and optical mapping require independent validation"] if experimental_shape else []),
        ],
    }
    normalized_bytes = normalized_path.read_bytes()
    preview_bytes = preview_path.read_bytes()
    state["artifacts"].append({
        "kind": "backlit_thickness_preview",
        "path": str(preview_path.relative_to(repo_root)),
        "bytes": len(preview_bytes),
        "sha256": sha256(preview_bytes).hexdigest(),
        "gate": "PASS",
        "note": "Fixed-exposure illustration from the export thickness field; physical print response unverified",
    })
    for kind, path in (("normalized_grayscale", gray_path), ("thickness_heatmap", heatmap_path),
                       ("neutral_relief_shading", shaded_path)):
        payload = path.read_bytes()
        state["artifacts"].append({
            "kind": kind, "path": str(path.relative_to(repo_root)),
            "bytes": len(payload), "sha256": sha256(payload).hexdigest(), "gate": "PASS",
        })
    if adapter_report is not None:
        state["lamp_adapter"] = {
            "id": spec.lamp_adapter_id,
            "name": "Philips JoyVision 27/32 mm collar",
            "assembly": "fused_single_piece",
            "physical_assembly_validation": "unverified",
            "audit": adapter_report,
        }
        state["qa"]["lamp_adapter"] = adapter_report
        state["gates"]["collar_preservation"] = "PASS"
        state["limitations"].append(
            "The collar reproduces the previously fitted Philips JoyVision profile; "
            "the new assembly's physical fit, strength and lighting remain unverified"
        )
        for kind, filename in (("lamp_adapter_audit", "lamp_adapter_audit.json"),
                               ("resolved_spec", "resolved_spec.json")):
            path = outdir / filename
            payload = path.read_bytes()
            state["artifacts"].append({
                "kind": kind, "path": str(path.relative_to(repo_root)),
                "bytes": len(payload), "sha256": sha256(payload).hexdigest(), "gate": "PASS",
            })
    state["artifacts"].append({
        "kind": "normalized_image",
        "path": str(normalized_path.relative_to(repo_root)),
        "bytes": len(normalized_bytes),
        "sha256": sha256(normalized_bytes).hexdigest(),
        "gate": "PASS",
    })
    if run_blender:
        blend_path = outdir / "lithophane_checked.blend"
        blend_bytes = blend_path.read_bytes()
        state["artifacts"].append({
            "kind": "blend",
            "path": str(blend_path.relative_to(repo_root)),
            "bytes": len(blend_bytes),
            "sha256": sha256(blend_bytes).hexdigest(),
            "gate": "PASS",
        })
    state_text = json.dumps(state, indent=2)
    for state_path in (outdir / "state.json", task_dir / "state.json"):
        temp_path = state_path.with_suffix(".json.tmp")
        temp_path.write_text(state_text, encoding="utf-8")
        os.replace(temp_path, state_path)
    return state
