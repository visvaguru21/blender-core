"""Resolve local installed Bambu JSON inheritance explicitly; no guessed process values."""

import json
from pathlib import Path


def resolve_profile(root, kind, name):
    root = Path(root).resolve()
    if kind not in {"machine", "process", "filament"}:
        raise ValueError("Unknown profile category")
    directory = root / kind
    files = {}
    for path in directory.glob("*.json"):
        value = json.loads(path.read_text())
        if value.get("name"):
            files[value["name"]] = (path, value)

    def load(key, stack=()):
        if key in stack or len(stack) > 32 or key not in files:
            raise ValueError(f"Missing or cyclic installed {kind} profile: {key}")
        _, value = files[key]
        result = load(value["inherits"], stack + (key,)) if value.get("inherits") else {}
        for include in value.get("include", []):
            result.update(load(include, stack + (key,)))
        result.update(value)
        result.pop("inherits", None)
        result.pop("include", None)
        return result

    return load(name)
