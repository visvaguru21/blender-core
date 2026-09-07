"""Small, reusable trust-boundary primitives for task runtime operations."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import resource
import shutil
import subprocess
from typing import Iterable, List, Optional, Sequence


class WorkspacePathError(ValueError):
    """Raised when a path escapes the explicitly scoped workspace."""


class CommandPolicyError(PermissionError):
    """Raised when a process is not included in an explicit command allowlist."""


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

    def __post_init__(self) -> None:
        self._allowed = {str(item) for item in self.allowed_executables}
        if not self._allowed:
            raise ValueError("Command allowlist cannot be empty")

    def validate(self, command: Sequence[str]) -> None:
        if not command:
            raise CommandPolicyError("Command cannot be empty")
        executable = command[0]
        basename = os.path.basename(executable)
        resolved = shutil.which(executable) if not os.path.isabs(executable) else executable
        candidates = {executable, basename}
        if resolved:
            candidates.add(os.path.realpath(resolved))
        if not candidates.intersection(self._allowed):
            raise CommandPolicyError(
                "Executable is not allowlisted: {0}".format(executable)
            )

    def _limit_resources(self) -> None:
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
        return subprocess.run(
            list(command),
            cwd=str(cwd) if cwd else None,
            capture_output=capture_output,
            text=True,
            shell=False,
            check=False,
            timeout=self.timeout_seconds,
            preexec_fn=self._limit_resources if (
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

