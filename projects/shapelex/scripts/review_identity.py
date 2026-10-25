"""A review decision applies to one content and plate revision."""
from __future__ import annotations

import hashlib
import json

CONTENT_FIELDS = ("id", "code", "name", "category", "definition", "family", "variant", "sampleDims", "aliases", "hiddenAliases", "misspellings", "notes")

LOCKING_FIELDS = ("relatedCategories", "lockingGroup", "retentionPrinciple", "releaseAction", "lockingFeature", "lockingDiagram", "referenceUrls")

def review_fingerprint(entry: dict, plate: bytes) -> str:
    revision = {
        "content": {**{key: entry.get(key) for key in CONTENT_FIELDS}, **{key: entry[key] for key in LOCKING_FIELDS if key in entry}},
        "plateSha256": hashlib.sha256(plate).hexdigest(),
    }
    return hashlib.sha256(json.dumps(revision, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
