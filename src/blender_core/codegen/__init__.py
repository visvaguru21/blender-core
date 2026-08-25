"""Phase D: PartSpec-to-CAD source generation."""
from .registry import generate, generate_to_dir, list_backends
from .ir import normalize_spec, NormalizedPart

__all__ = ["generate", "generate_to_dir", "list_backends", "normalize_spec", "NormalizedPart"]
