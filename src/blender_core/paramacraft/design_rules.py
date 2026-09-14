import json
import logging
import os
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Path to the bundled design-rules.json
_RULES_PATH = Path(__file__).resolve().parents[1] / "data" / "design-rules.json"

EXPECTED_SCHEMA_VERSION = 4
_TRUST_ORDER = {"source": 0, "default": 1, "none": 2}
_STOPWORDS = frozenset(
    """a an and are as at be by can do for from get has have how if in into is it
    its like make more must need not of on or should so that the then there this
    to use used using want was what when which will with you your part parts
    print printed printing design designed build building""".split()
)

_cache: dict[str, Any] | None = None
_cache_mtime: float | None = None


def load_rules(force: bool = False) -> dict[str, Any]:
    global _cache, _cache_mtime

    path = _RULES_PATH
    if not path.exists():
        return {"rules": [], "missing": str(path)}

    mtime = path.stat().st_mtime
    if force or _cache is None or mtime != _cache_mtime:
        try:
            _cache = json.loads(path.read_text(encoding="utf-8"))
            _cache_mtime = mtime
            logger.info("Loaded %d design rules from %s", len(_cache.get("rules", [])), path)
            found = _cache.get("schema_version")
            if found != EXPECTED_SCHEMA_VERSION:
                logger.warning(
                    "Design rules at %s declare schema_version %r, but this code was "
                    "written against %d.",
                    path,
                    found,
                    EXPECTED_SCHEMA_VERSION,
                )
        except (OSError, json.JSONDecodeError) as exc:
            logger.error("Could not read design rules at %s: %s", path, exc)
            return {"rules": [], "error": str(exc)}
    return _cache


def _format_value(rule: dict[str, Any]) -> str | None:
    value = rule.get("value")
    if not value:
        return None
    low, high, unit = value.get("low"), value.get("high"), value.get("unit", "")
    if low is None:
        return None

    if value.get("is_range") and high is not None and high != low:
        return f"{low:g}-{high:g} {unit}".strip()
    return f"{low:g} {unit}".strip()


def _present(rule: dict[str, Any]) -> dict[str, Any]:
    source = rule.get("source") or {}
    out: dict[str, Any] = {
        "id": rule.get("id"),
        "rule": rule.get("rule"),
        "topic": rule.get("topic"),
        "value": _format_value(rule),
        "value_source": rule.get("value_source"),
    }

    if rule.get("value_source") == "default":
        out["assumption"] = (
            "No number was stated in the source; this is a conventional FDM default "
            f"({rule.get('default_name')}). Apply it knowingly."
        )
    elif rule.get("value_source") == "none":
        out["assumption"] = (
            "The source stated no number. The rule still holds -- choose a dimension "
            "deliberately rather than treating this as inapplicable."
        )

    citation: dict[str, Any] = {
        "title": source.get("title"),
        "url": source.get("url"),
        "timestamp": source.get("timestamp"),
    }
    if source.get("timestamp_unverified"):
        citation["timestamp_unverified"] = True
        citation["note"] = "Citation could not be matched to the captions; the link may be off."
    out["source"] = citation

    if contested := rule.get("conflicts_with"):
        out["contested_by"] = [
            {
                "id": other.get("id"),
                "rule": other.get("rule"),
                "reason": other.get("reason"),
            }
            for other in contested
        ]
        out["contested_note"] = (
            "Another rule in the knowledge base contradicts this one."
        )
    return out


def _withhold_defaults(
    rules: list[dict[str, Any]], allow_defaults: bool
) -> tuple[list[dict[str, Any]], int]:
    if allow_defaults:
        return rules, 0
    kept = [r for r in rules if r.get("value_source") == "source"]
    return kept, len(rules) - len(kept)


def _withheld_note(withheld: int) -> dict[str, Any]:
    if not withheld:
        return {}
    return {
        "withheld": withheld,
        "note": (
            f"{withheld} further rule(s) matched but carry a conventional default or no "
            "number rather than a value stated by a source, and were withheld. Re-query "
            "with allow_defaults=True to include them."
        ),
    }


def _by_trust(rules: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rules, key=lambda r: _TRUST_ORDER.get(r.get("value_source", "none"), 3))


def _unavailable(data: dict[str, Any]) -> dict[str, Any] | None:
    if data.get("missing"):
        return {"status": "error", "error": f"No design rules file at {data['missing']}"}
    if data.get("error"):
        return {"status": "error", "error": f"Design rules file unreadable: {data['error']}"}
    return None


def query_rules(
    keyword: str = "",
    topic: str = "",
    unit: str = "",
    allow_defaults: bool = False,
    limit: int = 20,
) -> dict[str, Any]:
    data = load_rules()
    if problem := _unavailable(data):
        return problem

    needle = keyword.lower().strip()
    hits = [
        rule
        for rule in data.get("rules", [])
        if (not topic or rule.get("topic") == topic)
        and (not needle or needle in (rule.get("rule") or "").lower())
        and (not unit or ((rule.get("value") or {}).get("unit") == unit))
    ]

    kept, withheld = _withhold_defaults(hits, allow_defaults)
    ordered = _by_trust(kept)[: max(0, limit)]
    out = {
        "status": "success",
        "generated": data.get("generated"),
        "matched": len(kept),
        "returned": len(ordered),
        "rules": [_present(r) for r in ordered],
    }
    return {**out, **_withheld_note(withheld)}


def list_topics() -> dict[str, Any]:
    data = load_rules()
    if problem := _unavailable(data):
        return problem

    topics: dict[str, dict[str, int]] = {}
    for rule in data.get("rules", []):
        entry = topics.setdefault(
            rule.get("topic", "unknown"), {"rules": 0, "measured": 0, "defaulted": 0}
        )
        entry["rules"] += 1
        if rule.get("value_source") == "source":
            entry["measured"] += 1
        elif rule.get("value_source") == "default":
            entry["defaulted"] += 1

    ordered = sorted(topics.items(), key=lambda kv: -kv[1]["rules"])
    barren = [name for name, counts in ordered if not counts["measured"]]

    out: dict[str, Any] = {
        "status": "success",
        "topics": [{"topic": name, **counts} for name, counts in ordered],
    }
    if barren:
        out["no_attested_values"] = barren
    return out


def check_design(description: str, limit: int = 15, allow_defaults: bool = False) -> dict[str, Any]:
    data = load_rules()
    if problem := _unavailable(data):
        return problem

    terms = {
        word
        for word in re.findall(r"[a-z]+", description.lower())
        if len(word) > 2 and word not in _STOPWORDS
    }
    if not terms:
        return {"status": "error", "error": "No usable terms in the description."}

    scored: list[tuple[int, dict[str, Any]]] = []
    for rule in data.get("rules", []):
        text = f"{rule.get('rule', '')} {rule.get('topic', '')}".lower()
        matched = {t for t in terms if t in text or t.rstrip("s") in text}
        if matched:
            scored.append((len(matched), rule))

    scored.sort(
        key=lambda pair: (-pair[0], _TRUST_ORDER.get(pair[1].get("value_source", "none"), 3))
    )
    kept, withheld = _withhold_defaults([rule for _, rule in scored], allow_defaults)
    chosen = kept[: max(0, limit)]

    out = {
        "status": "success",
        "terms": sorted(list(terms)),
        "matched": len(kept),
        "returned": len(chosen),
        "rules": [_present(r) for r in chosen],
    }
    return {**out, **_withheld_note(withheld)}
