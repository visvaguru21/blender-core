from .topology import inspect_topology
from .printability import check_p1s_printability, run_slicer_dry_run
from .reporter import build_validation_report
from .primitive_detection import detect_primitives, generate_build123d_code

__version__ = "1.0.0"
__all__ = [
    "inspect_topology",
    "check_p1s_printability",
    "run_slicer_dry_run",
    "build_validation_report",
    "detect_primitives",
    "generate_build123d_code"
]
