#!/usr/bin/env python3
"""On-demand Repository Steward. Standard library only; audit writes only stdout.

This is a cooperative maintenance tool, not a sandbox against hostile writers.
All writes require policy/plan attestation and exclusive access. No shell payloads
from plans or reports are executed. Structural moves are deliberately disabled.
"""
import argparse
from contextlib import contextmanager
try:
    import fcntl
except ImportError:  # Read-only auditing does not require Unix mutation primitives.
    fcntl = None
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid


POLICY = ".agents/skills/repo-maintain/references/policy.md"
OPS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge",
       "rebase-apply", "BISECT_LOG", "sequencer", "index.lock")
GENERATED = {"__pycache__", ".pytest_cache", "node_modules", ".venv", "venv", "dist", "build"}
SENSITIVE = re.compile(r"(^|/)(\.env(?:\..*)?|.*(?:secret|credential|private.key).*|id_rsa|id_ed25519)(/|$)|\.(db|sqlite3?|pem|key|p12)$", re.I)
MAX_BYTES = 8 * 1024 * 1024


class Refused(ValueError):
    pass


def require(value, message):
    if not value:
        raise Refused(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def git(root, *args, check=True):
    env = dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "-C", str(root), *args], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        raise Refused("Git inspection failed: " + " ".join(args[:2]))
    return result.stdout


def root_at(path):
    root = Path(git(path, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    return root


def git_path(root, name):
    value = Path(os.fsdecode(git(root, "rev-parse", "--git-path", name)).strip())
    return value if value.is_absolute() else root / value


def state(root):
    raw = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    return {"head": git(root, "rev-parse", "HEAD").decode().strip(),
            "status_sha256": digest(raw), "clean": not raw,
            "operations": [name for name in OPS if git_path(root, name).exists()]}


def status_paths(root):
    fields = git(root, "status", "--porcelain=v1", "-z", "--untracked-files=all").split(b"\0")
    output, i = [], 0
    while i < len(fields) and fields[i]:
        item = fields[i]
        output.append({"status": item[:2].decode(), "path": os.fsdecode(item[3:])})
        if b"R" in item[:2] or b"C" in item[:2]:
            i += 1
            output.append({"status": "rename-source", "path": os.fsdecode(fields[i])})
        i += 1
    return output


def tracked_paths(root):
    return {os.fsdecode(p) for p in git(root, "ls-files", "-z").split(b"\0") if p}


def normalize_protected(root, paths):
    result = set()
    for name in paths:
        require(isinstance(name, str) and name and ".." not in Path(name).parts, "Invalid protected path")
        path = Path(os.path.abspath(root / name))
        require(path.is_relative_to(root), "Protected path must be within repository")
        result.add(path.relative_to(root).as_posix())
    return sorted(result)


def safe_path(root, name):
    require(isinstance(name, str) and name and "\0" not in name, "Invalid path")
    parts = Path(name).parts
    require(not Path(name).is_absolute() and all(p not in ("..", ".git") for p in parts), "Path outside boundary")
    require(Path(name).as_posix() == name and name != ".", "Path must be canonical repository-relative")
    cursor = root
    for part in parts:
        cursor = cursor / part
        require(not cursor.is_symlink(), "Symlink boundary: " + name)
        if cursor.is_dir():
            require(not os.path.lexists(cursor / ".git"), "Nested repository boundary: " + name)
    require(not SENSITIVE.search(name), "Protected sensitive/local-data path")
    return cursor


def fingerprint(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "Only regular, non-hardlinked files supported")
    require(before.st_size <= MAX_BYTES, "Mutation file exceeds bounded backup limit (8 MiB)")
    data = path.read_bytes()
    after = path.lstat()
    require((before.st_ino, before.st_size, before.st_mtime_ns) ==
            (after.st_ino, after.st_size, after.st_mtime_ns), "Concurrent file edit")
    return {"sha256": digest(data), "bytes": len(data), "mode": stat.S_IMODE(after.st_mode),
            "mtime_ns": after.st_mtime_ns, "inode": after.st_ino,
            "allocated_bytes": after.st_blocks * 512 if hasattr(after, "st_blocks") else None}


def directory_fingerprint(path):
    """Content and metadata inventory for an exact directory move; never follows links."""
    root_stat = path.lstat()
    require(stat.S_ISDIR(root_stat.st_mode) and not path.is_symlink(), "Move source must be a real directory")
    files, dirs = [], []
    def walk(directory):
        for entry in sorted(os.scandir(directory), key=lambda e: e.name):
            rel = Path(entry.path).relative_to(path).as_posix()
            child = Path(entry.path)
            require(not entry.is_symlink(), "Move tree contains symlink: " + rel)
            if entry.is_dir(follow_symlinks=False):
                require(not os.path.lexists(child / ".git"), "Move tree contains nested repository: " + rel)
                st = entry.stat(follow_symlinks=False)
                dirs.append({"path": rel, "mode": stat.S_IMODE(st.st_mode)})
                walk(child)
            elif entry.is_file(follow_symlinks=False):
                st = entry.stat(follow_symlinks=False)
                require(st.st_nlink == 1, "Move tree contains hard-linked file: " + rel)
                h = hashlib.sha256()
                with child.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        h.update(block)
                after = child.lstat()
                require((st.st_ino, st.st_size, st.st_mtime_ns) ==
                        (after.st_ino, after.st_size, after.st_mtime_ns), "Concurrent edit during move inventory: " + rel)
                files.append({"path": rel, "sha256": h.hexdigest(), "bytes": st.st_size,
                              "mode": stat.S_IMODE(st.st_mode)})
            else:
                raise Refused("Move tree contains special file: " + rel)
    walk(path)
    files.sort(key=lambda x: x["path"])
    dirs.sort(key=lambda x: x["path"])
    return {"sha256": digest(canonical({"files": files, "directories": dirs})),
            "files": files, "directories": dirs, "file_count": len(files),
            "directory_count": len(dirs), "bytes": sum(x["bytes"] for x in files),
            "mode": stat.S_IMODE(root_stat.st_mode), "device": root_stat.st_dev}


def ignored_path(root, relative):
    result = subprocess.run(["git", "-C", str(root), "check-ignore", "-q", "--", relative],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
    return result.returncode == 0


def scan(root):
    files, excluded, errors = [], [], []
    def walk(directory):
        try:
            entries = sorted(os.scandir(directory), key=lambda e: e.name)
        except OSError:
            errors.append(directory.relative_to(root).as_posix())
            return
        for entry in entries:
            rel = Path(entry.path).relative_to(root).as_posix()
            try:
                if entry.name == ".git":
                    excluded.append({"path": rel, "reason": "Git metadata (reported separately)"})
                elif entry.is_symlink():
                    excluded.append({"path": rel, "reason": "symlink; target not followed"})
                elif entry.is_dir(follow_symlinks=False):
                    if os.path.lexists(Path(entry.path) / ".git"):
                        excluded.append({"path": rel, "reason": "nested repository/worktree"})
                    else:
                        walk(Path(entry.path))
                elif entry.is_file(follow_symlinks=False):
                    st = entry.stat(follow_symlinks=False)
                    files.append({"path": rel, "bytes": st.st_size,
                                  "allocated_bytes": st.st_blocks * 512 if hasattr(st, "st_blocks") else None})
                else:
                    excluded.append({"path": rel, "reason": "special file"})
            except OSError:
                errors.append(rel)
    walk(root)
    return files, excluded, errors


def audit(root, protected=()):
    protected = normalize_protected(root, protected)
    before = state(root)
    files, excluded, errors = scan(root)
    tracked = tracked_paths(root)
    untracked = [f["path"] for f in files if f["path"] not in tracked]
    ignored = set()
    if untracked:
        result = subprocess.run(["git", "-C", str(root), "check-ignore", "-z", "--stdin"],
                                input=b"\0".join(os.fsencode(p) for p in untracked) + b"\0",
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"))
        require(result.returncode in (0, 1), "Ignore inspection failed")
        ignored = {os.fsdecode(p) for p in result.stdout.split(b"\0") if p}
    totals, findings, hashes = {}, [], {}
    for file in files:
        name = file["path"]
        file["tracking"] = "tracked" if name in tracked else "ignored" if name in ignored else "untracked"
        bucket = name.split("/")[0]
        total = totals.setdefault(bucket, {"bytes": 0, "allocated_bytes": 0, "files": 0})
        for key in ("bytes", "allocated_bytes"):
            if file[key] is None:
                total[key] = None
            elif total[key] is not None:
                total[key] += file[key]
        total["files"] += 1
        if name in tracked and any(p in GENERATED for p in Path(name).parts):
            findings.append({"kind": "tracked-generated-candidate", "path": name,
                             "certainty": "hypothesis", "evidence": "Tracked path contains a conventional generated directory; provenance not established"})
        # Bounded duplicate inspection: no secret/local-data content, dependencies or large blobs.
        if name in tracked and 0 < file["bytes"] <= 1024 * 1024 and not SENSITIVE.search(name) and not any(p in GENERATED for p in Path(name).parts):
            try:
                p = safe_path(root, name)
                h = fingerprint(p)["sha256"]
                hashes.setdefault(h, []).append(name)
            except (OSError, Refused):
                errors.append(name)
    duplicates = [sorted(group) for group in hashes.values() if len(group) > 1]
    conventions = sorted(f["path"] for f in files if
                         Path(f["path"]).name in {"AGENTS.md", "README.md", "pyproject.toml", "package.json", ".gitignore", ".gitattributes", "Makefile", "tox.ini", "pytest.ini"}
                         and not any(p in GENERATED for p in Path(f["path"]).parts))
    conventions.extend(sorted(f["path"] for f in files if f["path"].startswith(".github/workflows/")))
    after = state(root)
    return {"schema": 1, "summary": {"status": "audited", "root": str(root),
            "scope": "Regular working-tree files including ignored artifacts; no symlink traversal", "excluded": excluded},
            "working_state": before, "working_paths": status_paths(root), "protected_paths": sorted(protected),
            "boundaries": {"worktrees": git(root, "worktree", "list", "--porcelain").decode().splitlines(),
                           "submodules": [os.fsdecode(x.split(b"\t", 1)[1]) for x in git(root, "ls-files", "--stage", "-z").split(b"\0") if x.startswith(b"160000 ")]},
            "conventions": conventions,
            "findings": {"confirmed": ["Inventory only; no disposal safety inferred"],
                         "suspected": findings, "identical_content_review": sorted(duplicates),
                         "deliberately_untouched": "All repository files and local artifacts"},
            "storage": {"logical_bytes": sum(f["bytes"] for f in files),
                        "allocated_bytes_sum": sum(f["allocated_bytes"] for f in files) if all(f["allocated_bytes"] is not None for f in files) else None,
                        "allocation_caveat": "Null means unavailable; per-file block sum can double-count hardlinks/shared extents; not free-space measurement",
                        "top_level": totals, "largest_files": sorted(files, key=lambda f: (-f["bytes"], f["path"]))[:40],
                        "git_objects_separate": git(root, "count-objects", "-v").decode().splitlines(),
                        "git_metadata_limit": "Object count/size only; shared history may serve other worktrees; no traversal or reclamation",
                        "net_reclaimed_bytes": 0},
            "validation": {"checks_passed": ["Read-only Git commands; no repository writes requested"],
                           "checks_failed": [], "checks_not_run": ["Application tests/builds (audit must not generate outputs)"],
                           "consistent_git_snapshot": before == after, "unreadable_or_changed_paths": sorted(set(errors))},
            "changes": [], "recovery": {"run_id": None, "method": "No mutations"},
            "decisions_needed": ["Review policy before enabling writes", "Confirm active development paths and exclusive access for any apply"],
            "unresolved": ["Monorepo ownership and runtime discovery require manifest review", "Duplicate hashing limited to tracked non-sensitive candidates <=1 MiB; not a secret detector", "Duplicate content is not deletion evidence", "File age and missing references do not prove obsolescence", "Running-process ownership is not established", "Filesystem inventory is not an atomic snapshot"]}


def policy_hash(root):
    return fingerprint(safe_path(root, POLICY))["sha256"]


def plan(root, actions, protected=()):
    protected = normalize_protected(root, protected)
    require(isinstance(actions, list) and len(actions) <= 21, "Plan supports at most 21 explicit actions")
    require(not actions or len(actions) == 1 or all(a.get("operation") == "move" for a in actions),
            "Batch plans may contain only one operation type")
    tracked = tracked_paths(root)
    submodules = [os.fsdecode(x.split(b"\t", 1)[1]) for x in
                  git(root, "ls-files", "--stage", "-z").split(b"\0") if x.startswith(b"160000 ")]
    planned = []
    for source in actions:
        a = dict(source)
        require(not any(a["source"] == p or a["source"].startswith(p + "/") for p in submodules), "Submodule boundary")
        path = safe_path(root, a["source"])
        require(path.exists(), "Action requires an existing source")
        require(not any(p == "." or a["source"] == p or a["source"].startswith(p.rstrip("/") + "/") for p in protected), "Active development path")
        require(a.get("operation") in ("edit", "delete", "leave unchanged", "move"), "Unsupported operation")
        if a.get("operation") != "move":
            require(not a.get("destination"), "Only move actions may have destinations")
        for field in ("reason", "evidence", "references", "validation", "recovery"):
            require(a.get(field), "Missing action evidence: " + field)
        require(isinstance(a["validation"], list) and all(isinstance(x, str) and x for x in a["validation"]), "Validation must name required checks")
        if a["operation"] == "move":
            require(path.is_dir() and not path.is_symlink(), "Move is limited to a real source directory")
            require(a.get("destination") == "projects/" + path.name, "Project directory destination must preserve its name under projects/")
            require(a["source"] == path.name and "/" not in a["source"], "Only repository-root project directories may move")
            require(not (root / a["destination"]).exists() and not (root / a["destination"]).is_symlink(), "Destination collision")
            require(a["source"] not in tracked and ignored_path(root, a["source"]), "Only ignored local project directories may move")
            require(not any(a["source"] == p or a["source"].startswith(p + "/") for p in
                            [os.fsdecode(x.split(b"\t", 1)[1]) for x in git(root, "ls-files", "--stage", "-z").split(b"\0") if x.startswith(b"160000 ")]),
                    "Move source crosses submodule boundary")
            parent = root / "projects"
            require(not parent.is_symlink() and (not parent.exists() or parent.is_dir()), "Invalid projects destination parent")
            if parent.exists():
                require(parent.stat().st_dev == path.stat().st_dev, "Move must remain on the same filesystem")
            a["category"], a["risk"] = "structural", "high"
            a["tree_manifest"] = directory_fingerprint(path)
            a["expected_gross_removed_bytes"] = 0
            a["expected_net_reclaimed_bytes"] = 0
            a["fingerprint"] = {"sha256": a["tree_manifest"]["sha256"], "file_count": a["tree_manifest"]["file_count"],
                                "directory_count": a["tree_manifest"]["directory_count"], "bytes": a["tree_manifest"]["bytes"]}
        elif a["operation"] == "edit":
            require(path.is_file(), "Edit action requires a regular documentation file")
            require(not re.match(r"(?i)(requirements.*|constraints.*|CMakeLists)\.txt$", path.name), "Build/dependency configuration is not documentation")
            require(a["source"] in tracked and path.suffix.lower() in (".md", ".rst", ".txt") and
                    (path.parent == root or a["source"].startswith("docs/")), "Only existing tracked root/docs documentation edits enabled")
            require(path.parent != root or path.suffix.lower() == ".md" or path.stem.lower() in
                    {"readme", "contributing", "changelog", "license", "notice", "authors", "security", "code_of_conduct"},
                    "Root text/reStructuredText file is not recognized documentation")
            require(isinstance(a.get("content"), str) and len(a["content"].encode()) <= MAX_BYTES, "Bounded UTF-8 replacement content required")
            require(path.read_text(encoding="utf-8") != a["content"], "No-op edit; use leave unchanged")
            a["category"], a["risk"] = "cosmetic", "moderate"
        elif a["operation"] == "delete":
            require(path.is_file(), "Delete action requires a regular file")
            require(a["source"] not in tracked and git(root, "check-ignore", "--", a["source"], check=False), "Only exact ignored, untracked artifacts may be deleted")
            require(a.get("regeneration") and a.get("disposable_artifact") is True, "Confirmed regeneration evidence required")
            a["category"], a["risk"] = "disk-space", "high"
        elif a["operation"] == "leave unchanged":
            require(path.is_file(), "Review action requires an existing file")
            a["category"], a["risk"] = "review", "low"
        else:
            raise Refused("Unsupported action")
        a["id"] = "action-" + digest(canonical(source))[:16]
        if a["operation"] != "move":
            a["fingerprint"] = fingerprint(path)
        a["approval_status"] = "pending"
        if a["operation"] != "move":
            a["destination"] = None
            a["expected_gross_removed_bytes"] = a["fingerprint"]["bytes"] if a["operation"] == "delete" else 0
            a["expected_net_reclaimed_bytes"] = 0  # recovery copy retained
        planned.append(a)
    value = {"schema": 1, "root": str(root), "state": state(root), "policy_sha256": policy_hash(root),
             "protected_paths": sorted(protected), "actions": planned, "status": "planned"}
    value["plan_id"] = digest(canonical(value))
    return value


def check_plan(value):
    unsigned = {k: v for k, v in value.items() if k != "plan_id"}
    require(value.get("plan_id") == digest(canonical(unsigned)), "Plan digest mismatch")


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save_json(path, value):
    # Journal is durable before touching a repository file.
    temp = path.with_suffix(".tmp")
    with temp.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp, path)
    sync_directory(path.parent)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def attest(approval, value, operation="apply"):
    require(approval.get("policy_approved") is True and approval.get("policy_sha256") == value["policy_sha256"], "Explicit approval of exact policy required")
    require(approval.get("plan_id") == value["plan_id"] and approval.get("operation") == operation, "Exact plan/operation approval required")
    require(approval.get("action_ids") == [a["id"] for a in value["actions"]], "Exact action approval required")
    require(approval.get("exclusive_access") is True and approval.get("coordinator") and approval.get("active_paths") == [], "Exclusive access and active-path coordination required")
    require(approval.get("recovery_acknowledged") is True, "Recovery coverage acknowledgment required")


def external_store(root, path):
    absolute = Path(path).absolute()
    for component in [absolute, *absolute.parents]:
        require(not component.is_symlink(), "Recovery store cannot traverse symlinks")
    absolute = absolute.resolve()
    require(not absolute.is_relative_to(root) and not root.is_relative_to(absolute), "Recovery store must be outside repository")
    require(not any((p / ".git").exists() for p in [absolute, *absolute.parents]), "Recovery store must be outside all Git repositories")
    return absolute


def check_ready(root, value):
    require(state(root) == value["state"], "Stale plan: Git state changed")
    require(value["state"]["clean"] and not value["state"]["operations"], "Dirty or in-progress Git state; audit only")
    require(policy_hash(root) == value["policy_sha256"], "Policy changed")
    for a in value["actions"]:
        path = safe_path(root, a["source"])
        actual = directory_fingerprint(path) if a["operation"] == "move" else fingerprint(path)
        expected = a["tree_manifest"]["sha256"] if a["operation"] == "move" else a["fingerprint"]["sha256"]
        observed = actual["sha256"] if a["operation"] == "move" else actual["sha256"]
        require(observed == expected, "Stale plan: source changed")


@contextmanager
def store_lock(store):
    """Serialize cooperative steward processes sharing the agreed recovery store."""
    require(fcntl is not None and os.name == "posix", "Recovery operations require supported Unix locking; use read-only audit on this platform")
    lock = store / "steward.lock"
    require(not lock.is_symlink(), "Symlink lock file")
    with lock.open("a+b") as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise Refused("Another steward owns the recovery store") from error
        try:
            yield
        finally:
            fcntl.flock(stream, fcntl.LOCK_UN)


def apply_plan(value, approval, store):
    require(fcntl is not None and os.name == "posix", "Apply requires supported Unix locking; use read-only audit on this platform")
    check_plan(value)
    attest(approval, value)
    root = root_at(value["root"])
    check_ready(root, value)
    store = external_store(root, store)
    require(approval.get("store") == str(store), "Exact external recovery store must be approved")
    store.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(stat.S_IMODE(store.stat().st_mode) & 0o077 == 0, "Recovery store must be private (mode 700)")
    with store_lock(store):
        for previous in sorted(store.glob("run-*")):
            require(not previous.is_symlink() and (previous / "manifest.json").is_file(), "Incomplete recovery run; inspect before continuing")
            record = load_json(previous / "manifest.json")
            require(record.get("plan", {}).get("root") != str(root) or
                    record.get("status") in ("verified", "undone"),
                    "Previous batch requires successful validation or recovery before continuing")
        return _apply_plan(value, approval, store)


def _apply_plan(value, approval, store):
    check_plan(value)
    root = root_at(value["root"])
    require(str(root) == value["root"], "Repository boundary changed")
    # Reconstruct all action constraints, so a hand-edited plan cannot bypass policy.
    rebuilt = plan(root, value["actions"], value["protected_paths"])
    require(len(rebuilt["actions"]) == len(value["actions"]), "Executable plan action count changed")
    attest(approval, value)
    check_ready(root, value)
    if value["actions"] and all(a["operation"] == "move" for a in value["actions"]):
        return _apply_move_batch(value, approval, store, root)
    require(len(value["actions"]) == 1, "Only a homogeneous directory-move batch can contain multiple actions")
    a = value["actions"][0]
    require(a["operation"] != "leave unchanged", "No write necessary")
    if a["operation"] == "edit":
        gitdir = Path(os.fsdecode(git(root, "rev-parse", "--absolute-git-dir")).strip()).resolve()
        common = Path(os.fsdecode(git(root, "rev-parse", "--git-common-dir")).strip())
        common = (root / common).resolve()
        require((root / ".git").is_file() and gitdir != common, "Documentation writes require an isolated linked worktree")
    else:
        require(approval.get("artifact_not_in_use") is True, "Artifact process ownership must be confirmed")
    required_checks = a["validation"]
    baseline = approval.get("baseline", {})
    require(all(baseline.get(c) == "pass" for c in required_checks), "Required baseline checks must pass before apply")
    store = external_store(root, store)
    require(approval.get("store") == str(store), "Exact external recovery store must be approved")
    store.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(stat.S_IMODE(store.stat().st_mode) & 0o077 == 0, "Recovery store must be private (mode 700)")
    require(len(list(store.glob("run-*"))) < 20, "Retention cap reached; review records/backups manually")
    run = store / ("run-" + uuid.uuid4().hex)
    run.mkdir(mode=0o700)
    sync_directory(store)
    path = safe_path(root, a["source"])
    backup = path.read_bytes()
    require(digest(backup) == a["fingerprint"]["sha256"], "Concurrent edit before backup")
    with (run / "before.bin").open("xb") as stream:
        stream.write(backup)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(run / "before.bin", 0o600)
    expected = None if a["operation"] == "delete" else digest(a["content"].encode())
    manifest = {"schema": 1, "run_id": run.name, "plan": value, "status": "prepared",
                "approval": approval,
                "operations": [{"id": a["id"], "source": a["source"], "operation": a["operation"], "status": "approved-not-yet-applied"}],
                "expected_after_sha256": expected, "baseline": baseline, "validation": {},
                "recovery": "before.bin; scoped restore after fingerprint/conflict checks",
                "storage": {"gross_removed_bytes": 0, "backup_bytes": len(backup),
                            "net_reclaimed_bytes": None,
                            "note": "Recovery bytes retained; allocated/free-space change not measured"},
                "skipped_or_failed": []}
    save_json(run / "manifest.json", manifest)
    try:
        check_ready(root, value)
        # No check-then-write API can exclude uncooperative external writers.
        # Exclusive coordination is a mandatory approval condition.
        if a["operation"] == "delete":
            path.unlink()
            manifest["storage"]["gross_removed_bytes"] = len(backup)
        else:
            with path.open("r+b") as stream:
                require(digest(stream.read()) == a["fingerprint"]["sha256"], "Concurrent edit at write")
                stream.seek(0)
                stream.write(a["content"].encode())
                stream.truncate()
                stream.flush()
                os.fsync(stream.fileno())
        sync_directory(path.parent)
        manifest["status"] = "applied-awaiting-validation"
        manifest["operations"][0]["status"] = "performed"
        manifest["after_fingerprint"] = fingerprint(path) if path.exists() else None
        manifest["after_state"] = state(root)
        save_json(run / "manifest.json", manifest)
    except BaseException as error:
        manifest["status"] = "interrupted-or-failed"
        manifest["skipped_or_failed"] = [type(error).__name__]
        save_json(run / "manifest.json", manifest)
        raise
    return {"status": manifest["status"], "run_id": run.name, "run_directory": str(run),
            "next": "Review scoped diff, run required checks, then verify with --validation JSON"}


def _apply_move_batch(value, approval, store, root):
    require(approval.get("artifact_not_in_use") is True, "Every project must be confirmed not in use")
    baseline = approval.get("baseline", {})
    for action in value["actions"]:
        require(all(baseline.get(check) == "pass" for check in action["validation"]),
                "Every required baseline check must pass before apply")
    require(len(list(store.glob("run-*"))) < 20, "Retention cap reached; review records/backups manually")
    destination_root = root / "projects"
    require(not destination_root.is_symlink(), "projects directory is a symlink")
    if destination_root.exists():
        require(destination_root.is_dir(), "projects destination is not a directory")
    else:
        destination_root.mkdir(mode=0o755)
        sync_directory(root)
    run = store / ("run-" + uuid.uuid4().hex)
    run.mkdir(mode=0o700)
    sync_directory(store)
    operations = [{"id": a["id"], "source": a["source"], "destination": a["destination"],
                   "operation": "move", "status": "approved-not-yet-applied"} for a in value["actions"]]
    manifest = {"schema": 1, "run_id": run.name, "plan": value, "approval": approval,
                "status": "prepared", "operations": operations, "baseline": baseline,
                "validation": {}, "storage": {"gross_removed_bytes": 0, "backup_bytes": 0,
                    "net_reclaimed_bytes": 0, "note": "Same-filesystem atomic moves; compatibility links retain original paths"},
                "recovery": "Conflict-checked inverse same-filesystem renames; original paths retained as symlinks",
                "skipped_or_failed": []}
    save_json(run / "manifest.json", manifest)
    try:
        for index, action in enumerate(value["actions"]):
            require(state(root) == value["state"],
                    "Concurrent Git/worktree change during move batch")
            source = safe_path(root, action["source"])
            destination = safe_path(root, action["destination"])
            require(not destination.exists() and not destination.is_symlink(), "Destination appeared after planning")
            current = directory_fingerprint(source)
            require(current["sha256"] == action["tree_manifest"]["sha256"], "Project changed since planning")
            require(source.stat().st_dev == destination_root.stat().st_dev, "Cross-filesystem move refused")
            os.rename(source, destination)
            operations[index]["status"] = "renamed-awaiting-compatibility-link"
            save_json(run / "manifest.json", manifest)
            alias_tmp = root / ("." + action["source"] + ".steward-link")
            require(not alias_tmp.exists() and not alias_tmp.is_symlink(), "Temporary link collision")
            alias_target = os.path.relpath(destination, root)
            os.symlink(alias_target, alias_tmp, target_is_directory=True)
            require(not source.exists() and not source.is_symlink(), "Source path recreated during move")
            os.rename(alias_tmp, source)
            sync_directory(root)
            sync_directory(destination_root)
            require(directory_fingerprint(destination)["sha256"] == action["tree_manifest"]["sha256"],
                    "Moved tree differs from its approved inventory")
            require((root / action["source"]).is_symlink() and
                    (root / action["source"]).resolve() == destination.resolve(), "Compatibility link validation failed")
            require(ignored_path(root, action["source"]), "Compatibility link would appear as untracked Git work")
            operations[index]["status"] = "performed"
            operations[index]["after_sha256"] = action["tree_manifest"]["sha256"]
            manifest["status"] = "partially-applied"
            save_json(run / "manifest.json", manifest)
        manifest["status"] = "applied-awaiting-validation"
        manifest["after_state"] = state(root)
        save_json(run / "manifest.json", manifest)
    except BaseException as error:
        manifest["status"] = "interrupted-or-failed"
        manifest["skipped_or_failed"] = [type(error).__name__]
        save_json(run / "manifest.json", manifest)
        raise
    return {"status": manifest["status"], "run_id": run.name, "run_directory": str(run),
            "operations": operations, "next": "Review moved project paths and legacy path links; validate before further maintenance"}


def read_run(directory):
    run = Path(directory).absolute()
    require(not any(p.is_symlink() for p in [run, *run.parents]), "Symlink recovery path")
    require(not (run / "manifest.json").is_symlink() and not (run / "before.bin").is_symlink(), "Symlink recovery files")
    manifest = load_json(run / "manifest.json")
    value = manifest["plan"]
    check_plan(value)
    root = root_at(value["root"])
    external_store(root, run)
    require(manifest["run_id"] == run.name, "Run identity mismatch")
    require(value["actions"], "Invalid empty run")
    if all(a["operation"] == "move" for a in value["actions"]):
        require(not (run / "before.bin").exists(), "Unexpected content backup in move run")
    else:
        require(len(value["actions"]) == 1, "Invalid run action count")
        backup = (run / "before.bin").read_bytes()
        require(digest(backup) == value["actions"][0]["fingerprint"]["sha256"], "Recovery checksum mismatch")
    return run, manifest, root


def verify_run(directory, validation=None):
    run, _, _ = read_run(directory)
    with store_lock(run.parent):
        return _verify_run(directory, validation)


def _verify_run(directory, validation=None):
    run, m, root = read_run(directory)
    require(m["status"] not in ("undone", "undo-prepared"), "Run already undone or recovery in progress")
    if all(a["operation"] == "move" for a in m["plan"]["actions"]):
        return _verify_move_run(run, m, root, validation)
    a = m["plan"]["actions"][0]
    path = safe_path(root, a["source"])
    expected = m["expected_after_sha256"]
    actual = fingerprint(path) if path.exists() else None
    content_ok = (actual is None if expected is None else actual is not None and actual["sha256"] == expected and actual["mode"] == a["fingerprint"]["mode"])
    current = state(root)
    changed = status_paths(root)
    scope_ok = all(p["path"] == a["source"] and p["status"] == " M" for p in changed)
    scope_ok = scope_ok and current["head"] == m["plan"]["state"]["head"] and not current["operations"]
    checks = validation if validation is not None else m["validation"]
    require(isinstance(checks, dict) and all(v in ("pass", "fail", "not-run") for v in checks.values()), "Invalid validation status map")
    required = a["validation"]
    passed = content_ok and scope_ok and all(checks.get(c) == "pass" for c in required)
    result = {"status": "verified" if passed else "verification-incomplete-or-failed", "run_id": m["run_id"],
              "content_matches": content_ok, "approved_git_scope_only": scope_ok,
              "validation": checks, "not_run": [c for c in required if c not in checks],
              "baseline": m["baseline"], "storage": m["storage"],
              "limitations": ["External checks are operator attestations", "Ignored local files outside the action are not monitored", "Tests do not prove structural safety"]}
    if validation is not None:
        m["validation"], m["status"] = checks, result["status"]
        save_json(run / "manifest.json", m)
    return result


def _verify_move_run(run, m, root, validation):
    actions = m["plan"]["actions"]
    checks = validation if validation is not None else m["validation"]
    require(isinstance(checks, dict) and all(v in ("pass", "fail", "not-run") for v in checks.values()), "Invalid validation status map")
    moved, scope_ok = [], True
    for action, operation in zip(actions, m["operations"]):
        destination = safe_path(root, action["destination"])
        alias = root / action["source"]
        is_moved = destination.exists() and (alias.is_symlink() or not alias.exists())
        moved.append({"source": action["source"], "destination": action["destination"], "moved": is_moved})
        if is_moved:
            scope_ok &= destination.is_dir() and directory_fingerprint(destination)["sha256"] == action["tree_manifest"]["sha256"]
            if alias.is_symlink():
                scope_ok &= alias.resolve() == destination.resolve()
            else:
                scope_ok &= not alias.exists() and operation["status"] == "renamed-awaiting-compatibility-link"
        else:
            scope_ok &= (safe_path(root, action["source"]).is_dir() and not destination.exists() and not destination.is_symlink())
    current = state(root)
    scope_ok &= current == m.get("after_state") and current["clean"] and not current["operations"]
    required = sorted({check for a in actions for check in a["validation"]})
    passed = scope_ok and bool(moved) and all(item["moved"] for item in moved) and all(checks.get(c) == "pass" for c in required)
    result = {"status": "verified" if passed else "verification-incomplete-or-failed", "run_id": m["run_id"],
              "moves": moved, "approved_git_scope_only": scope_ok, "validation": checks,
              "not_run": [c for c in required if c not in checks], "baseline": m["baseline"],
              "storage": m["storage"], "limitations": ["External checks are operator attestations",
              "Compatibility links are required for old paths", "Running external consumers cannot be inferred"]}
    if validation is not None:
        m["validation"], m["status"] = checks, result["status"]
        save_json(run / "manifest.json", m)
    return result


def undo_run(directory, approval):
    run, m, root = read_run(directory)
    attest(approval, m["plan"], "undo")
    with store_lock(run.parent):
        return _undo_run(directory, approval)


def _undo_run(directory, approval):
    run, m, root = read_run(directory)
    value = m["plan"]
    attest(approval, value, "undo")
    require(approval.get("run_id") == m["run_id"], "Exact undo run approval required")
    require(policy_hash(root) == value["policy_sha256"], "Policy changed; manual recovery review required")
    current = state(root)
    require(current["head"] == value["state"]["head"] and not current["operations"], "Git history/operation changed; manual review required")
    a = value["actions"][0]
    if all(item["operation"] == "move" for item in value["actions"]):
        return _undo_move_run(run, m, root)
    require(all(p["path"] == a["source"] and p["status"] == " M" for p in status_paths(root)), "Unrelated/staged work; defer undo")
    path = safe_path(root, a["source"])
    actual = fingerprint(path) if path.exists() else None
    if "after_fingerprint" in m:
        require(actual == m["after_fingerprint"], "Subsequent edits/destination collision; refuse undo")
    else:
        require(actual == a["fingerprint"] or
                (actual is None and m["expected_after_sha256"] is None),
                "Interrupted write has ambiguous state; inspect backup and recover manually")
    if actual == a["fingerprint"]:
        m["status"] = "undone"
        m["restored_fingerprint"] = actual
        save_json(run / "manifest.json", m)
        return {"status": "already-original", "run_id": m["run_id"]}
    # Persist intent first; interrupted restoration never triggers a broad reset.
    m["status"] = "undo-prepared"
    save_json(run / "manifest.json", m)
    data = (run / "before.bin").read_bytes()
    if actual is None:
        with path.open("xb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    else:
        with path.open("r+b") as stream:
            require(digest(stream.read()) == actual["sha256"], "Concurrent edit at undo")
            stream.seek(0)
            stream.write(data)
            stream.truncate()
            stream.flush()
            os.fsync(stream.fileno())
    os.chmod(path, a["fingerprint"]["mode"])
    sync_directory(path.parent)
    m["status"] = "undone"
    m["restored_fingerprint"] = fingerprint(path)
    save_json(run / "manifest.json", m)
    return {"status": "undone", "run_id": m["run_id"], "restored": a["source"],
            "limitation": "Content and mode restored; original timestamps/inode not promised; backups retained"}


def _undo_move_run(run, manifest, root):
    actions = manifest["plan"]["actions"]
    source_names = {a["source"] for a in actions}
    require(state(root)["head"] == manifest["plan"]["state"]["head"] and not state(root)["operations"],
            "Git history/operation changed; refuse move undo")
    require(all(item["path"] in source_names and item["status"] == "??" for item in status_paths(root)),
            "Unrelated Git work appeared; defer move undo")
    for action, operation in zip(actions, manifest["operations"]):
        source = root / action["source"]
        destination = safe_path(root, action["destination"])
        link_tmp = root / ("." + action["source"] + ".steward-link")
        if link_tmp.is_symlink():
            require(link_tmp.resolve() == destination.resolve(), "Unexpected temporary compatibility link; refusing undo")
            link_tmp.unlink()
        else:
            require(not link_tmp.exists(), "Temporary path occupied; refusing undo")
        if destination.exists():
            require(destination.is_dir() and directory_fingerprint(destination)["sha256"] == action["tree_manifest"]["sha256"],
                    "Moved project changed after migration; refusing move undo")
            require(not source.exists() or (source.is_symlink() and source.resolve() == destination.resolve()),
                    "Compatibility path changed; refusing move undo")
        else:
            require(source.is_dir() and not source.is_symlink() and not destination.exists() and not destination.is_symlink(),
                    "Partial batch has a source/destination collision")
    manifest["status"] = "undo-prepared"
    save_json(run / "manifest.json", manifest)
    for action, operation in reversed(list(zip(actions, manifest["operations"]))):
        source = root / action["source"]
        destination = safe_path(root, action["destination"])
        if not destination.exists():
            continue
        temp = root / ("." + action["source"] + ".steward-undo")
        require(not temp.exists() and not temp.is_symlink(), "Undo temporary path collision")
        if source.is_symlink():
            os.rename(destination, temp)
            source.unlink()
            os.rename(temp, source)
        else:
            os.rename(destination, source)
        sync_directory(root)
        sync_directory(destination.parent)
        operation["status"] = "reversed"
        save_json(run / "manifest.json", manifest)
    manifest["status"] = "undone"
    manifest["restored_state"] = state(root)
    save_json(run / "manifest.json", manifest)
    return {"status": "undone", "run_id": manifest["run_id"],
            "restored": [a["source"] for a in actions],
            "limitation": "Files were atomically renamed back and compatibility links removed; timestamps are not recorded"}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--protect", action="append", default=[])
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("audit")
    p = sub.add_parser("plan")
    p.add_argument("--actions", help="JSON list of exact proposed actions; omitted produces an empty plan")
    p = sub.add_parser("apply")
    p.add_argument("plan")
    p.add_argument("--approval", required=True)
    p.add_argument("--store", required=True)
    p = sub.add_parser("verify")
    p.add_argument("run")
    p.add_argument("--validation", help="JSON check-name -> pass/fail/not-run attestation")
    p = sub.add_parser("undo")
    p.add_argument("run")
    p.add_argument("--approval", required=True)
    args = parser.parse_args(argv)
    try:
        if args.command in (None, "audit"):
            result = audit(root_at(args.root), args.protect)
        elif args.command == "plan":
            result = plan(root_at(args.root), load_json(args.actions) if args.actions else [], args.protect)
        elif args.command == "apply":
            result = apply_plan(load_json(args.plan), load_json(args.approval), args.store)
        elif args.command == "verify":
            result = verify_run(args.run, load_json(args.validation) if args.validation else None)
        else:
            result = undo_run(args.run, load_json(args.approval))
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0 if result.get("status") != "verification-incomplete-or-failed" else 2
    except (Refused, OSError, KeyError, TypeError, UnicodeError, json.JSONDecodeError) as error:
        # Avoid leaking content from payloads, credentials, or operating-system errors.
        print(json.dumps({"status": "refused", "reason": str(error) if isinstance(error, Refused) else type(error).__name__}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
