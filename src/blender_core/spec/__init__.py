"""
blender_core.spec – shared part specification schema and validators.
"""

from .validate import validate_spec, validate_spec_file, load_schema

__all__ = [
    "validate_spec",
    "validate_spec_file",
    "load_schema",
]
