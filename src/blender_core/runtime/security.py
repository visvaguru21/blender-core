"""Small, reusable trust-boundary primitives for task runtime operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import secrets
import shutil
import subprocess
from typing import Any, Iterable, Mapping, Optional, Sequence

try:
    import resource
except ImportError:  # pragma: no cover - exercised on Windows CI.
    resource = None


class WorkspacePathError(ValueError):
    """Raised when a path escapes the explicitly scoped workspace."""


class CommandPolicyError(PermissionError):
    """Raised when a process is not included in an explicit command allowlist."""


def token_is_authorized(headers: Mapping[str, Any], expected_token: Optional[str]) -> bool:
    """Constant-time check for the dashboard's mutation API token."""
    if not expected_token:
        return False
    supplied = str(headers.get("X-Blender-Core-Token", ""))
    authorization = str(headers.get("Authorization", ""))
    if authorization.startswith("Bearer "):
        supplied = authorization[len("Bearer "):]
    return bool(supplied) and secrets.compare_digest(supplied, expected_token)


def bounded_content_length(
    headers: Mapping[str, Any],
    max_bytes: int,
    require_body: bool = False,
) -> int:
    """Validate a fixed-length request before a handler reads its body.

    ``OverflowError`` is reserved for the HTTP 413 case; malformed framing uses
    ``ValueError``.  Chunked bodies are intentionally unsupported by this small
    development server.
    """
    if headers.get("Transfer-Encoding"):
        raise ValueError("Transfer-Encoding is not supported; send Content-Length")
    raw_length = headers.get("Content-Length")
    if raw_length is None:
        if require_body:
            raise ValueError("Content-Length is required")
        return 0
    try:
        length = int(raw_length)
    except (TypeError, ValueError) as exc:
        raise ValueError("Content-Length must be an integer") from exc
    if length < 0:
        raise ValueError("Content-Length cannot be negative")
    if require_body and length == 0:
        raise ValueError("Request body is required")
    if length > max_bytes:
        raise OverflowError("Request body exceeds {0} byte limit".format(max_bytes))
    return length


def resolve_in_scope(root: Path, candidate: Path, must_exist: bool = False) -> Path:
    """Resolve a path and reject lexical as well as symlink-based escapes.

    ``Path.resolve`` follows every existing parent symlink, so it catches paths
    such as ``artifacts/link-to-home/output.stl`` in addition to ``../output``.
    The root itself must be a real directory chosen by the caller.
    """
    root = Path(root).expanduser().resolve()
    raw = Path(candidate).expanduser()
    resolved = raw.resolve() if raw.is_absolute() else (root / raw).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        raise WorkspacePathError("Path escapes workspace scope: {0}".format(candidate))
    if must_exist and not resolved.exists():
        raise WorkspacePathError("Scoped path does not exist: {0}".format(candidate))
    return resolved


def relative_in_scope(root: Path, candidate: Path) -> str:
    """Return a canonical, portable path after enforcing workspace scope."""
    root = Path(root).expanduser().resolve()
    return str(resolve_in_scope(root, candidate).relative_to(root))


@dataclass
class CommandPolicy:
    """Validate an argv command before spawning a process.

    This does not claim to sandbox arbitrary CAD scripts.  It creates a narrow
    runtime boundary: callers choose both the executable allowlist and limits,
    then invoke ``run`` rather than forwarding unreviewed shell text.
    """

    allowed_executables: Iterable[str]
    timeout_seconds: int = 180
    cpu_seconds: Optional[int] = None
    max_memory_bytes: Optional[int] = None
    _allowed: set = field(init=False, repr=False)
    _allowed_names: set = field(init=False, repr=False)
    _allowed_paths: set = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._allowed = {str(item) for item in self.allowed_executables}
        if not self._allowed:
            raise ValueError("Command allowlist cannot be empty")
        self._allowed_names = {
            item for item in self._allowed
            if not os.path.isabs(item) and os.sep not in item
        }
        self._allowed_paths = {
            os.path.realpath(item) for item in self._allowed if os.path.isabs(item)
        }
        for name in self._allowed_names:
            resolved = shutil.which(name)
            if resolved:
                self._allowed_paths.add(os.path.realpath(resolved))

    def validate(self, command: Sequence[str]) -> None:
        if not command:
            raise CommandPolicyError("Command cannot be empty")
        executable = command[0]
        explicit_path = os.path.isabs(executable) or os.sep in executable
        resolved = (
            os.path.realpath(executable)
            if explicit_path
            else shutil.which(executable)
        )
        resolved_path = os.path.realpath(resolved) if resolved else None
        allowed = (
            resolved_path in self._allowed_paths
            if explicit_path
            else executable in self._allowed_names and resolved_path in self._allowed_paths
        )
        if not allowed:
            raise CommandPolicyError(
                "Executable is not allowlisted: {0}".format(executable)
            )

    def _limit_resources(self) -> None:
        if resource is None:
            raise CommandPolicyError("Process resource limits are unavailable on this platform")
        if self.cpu_seconds is not None:
            resource.setrlimit(resource.RLIMIT_CPU, (self.cpu_seconds, self.cpu_seconds))
        if self.max_memory_bytes is not None:
            resource.setrlimit(
                resource.RLIMIT_AS,
                (self.max_memory_bytes, self.max_memory_bytes),
            )

    def run(
        self,
        command: Sequence[str],
        cwd: Optional[Path] = None,
        capture_output: bool = True,
    ) -> subprocess.CompletedProcess:
        self.validate(command)
        if resource is None and (
            self.cpu_seconds is not None or self.max_memory_bytes is not None
        ):
            raise CommandPolicyError(
                "Process resource limits are unavailable on this platform"
            )
        return subprocess.run(
            list(command),
            cwd=str(cwd) if cwd else None,
            capture_output=capture_output,
            text=True,
            shell=False,
            check=False,
            timeout=self.timeout_seconds,
            preexec_fn=self._limit_resources if resource is not None and (
                self.cpu_seconds is not None or self.max_memory_bytes is not None
            ) else None,
        )


STANDARD_CAD_EXECUTABLES = {
    "python",
    "python3",
    "python3.11",
    "python3.12",
    "python3.13",
    "python3.14",
    "openscad",
    "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
    "/opt/homebrew/bin/openscad",
    "/usr/local/bin/openscad",
    "blender",
    "/Applications/Blender.app/Contents/MacOS/Blender",
    "/opt/homebrew/bin/blender",
    "/usr/local/bin/blender",
    "BambuStudio",
    "bambu-studio",
    "bambu_studio",
    "/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
    "git",
    "which",
}


def default_command_policy(
    extra_executables: Optional[Iterable[str]] = None,
    timeout_seconds: int = 180,
    cpu_seconds: Optional[int] = None,
    max_memory_bytes: Optional[int] = None,
) -> CommandPolicy:
    """Build a default CommandPolicy covering the current Python executable and standard CAD tools."""
    import sys
    allowed = set(STANDARD_CAD_EXECUTABLES)
    allowed.add(sys.executable)
    if extra_executables:
        allowed.update(str(item) for item in extra_executables)
    return CommandPolicy(
        allowed_executables=allowed,
        timeout_seconds=timeout_seconds,
        cpu_seconds=cpu_seconds,
        max_memory_bytes=max_memory_bytes,
    )


def run_command_in_policy(
    command: Sequence[str],
    cwd: Optional[Path] = None,
    policy: Optional[CommandPolicy] = None,
    capture_output: bool = True,
) -> subprocess.CompletedProcess:
    """Execute a command validated by CommandPolicy within an optional scoped workspace."""
    p = policy or default_command_policy()
    return p.run(command, cwd=cwd, capture_output=capture_output)
