"""Optimization Strategy Profiles & Objective Function Weights.

Defines the strategy matrices, profile parameters, and multi-objective utility weights:
U = w_s * S + w_q * Q - w_t * (T / T_ref) - w_m * (M / M_ref)
"""

from typing import Dict, Any

# Multi-objective utility function weights per profile (Section 13)
PROFILE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "functional-structural": {
        "w_s": 1.0,   # Strength
        "w_q": 0.2,   # Quality
        "w_t": 0.3,   # Time
        "w_m": 0.3,   # Mass / Material
    },
    "functional-precision": {
        "w_s": 0.6,
        "w_q": 0.9,
        "w_t": 0.2,
        "w_m": 0.2,
    },
    "decorative-display": {
        "w_s": 0.1,
        "w_q": 1.0,
        "w_t": 0.5,
        "w_m": 0.4,
    },
    "decorative-draft": {
        "w_s": 0.0,
        "w_q": 0.3,
        "w_t": 1.0,
        "w_m": 0.8,
    },
    "balanced": {
        "w_s": 0.5,
        "w_q": 0.5,
        "w_t": 0.5,
        "w_m": 0.5,
    },
    "mixed": {
        "w_s": 0.8,
        "w_q": 0.6,
        "w_t": 0.4,
        "w_m": 0.4,
    }
}

# Strategy matrix defaults per profile and zone type (Section 9)
STRATEGY_MATRICES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "functional-structural": {
        "fastener": {
            "wall_loops": 5,
            "sparse_infill_density": "60%",
            "sparse_infill_pattern": "cubic",
            "top_shell_layers": 5,
            "bottom_shell_layers": 4,
        },
        "neck": {
            "wall_loops": 5,
            "sparse_infill_density": "50%",
            "sparse_infill_pattern": "gyroid",
            "top_shell_layers": 5,
            "bottom_shell_layers": 4,
        },
        "stress_riser": {
            "wall_loops": 4,
            "sparse_infill_density": "40%",
            "sparse_infill_pattern": "gyroid",
        },
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "12%",
            "sparse_infill_pattern": "gyroid",
        },
        "global": {
            "wall_loops": 4,
            "sparse_infill_density": "25%",
            "sparse_infill_pattern": "gyroid",
            "top_shell_layers": 5,
            "bottom_shell_layers": 4,
            "layer_height": 0.20,
        }
    },
    "speed-economy": {
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "8%",
            "sparse_infill_pattern": "lightning",
            "sparse_infill_speed": 350,
        },
        "thin_wall": {
            "wall_loops": 2,
            "detect_thin_wall": 1,
        },
        "global": {
            "wall_loops": 2,
            "sparse_infill_density": "8%",
            "sparse_infill_pattern": "lightning",
            "top_shell_layers": 3,
            "bottom_shell_layers": 3,
            "layer_height": 0.24,
            "outer_wall_speed": 250,
            "inner_wall_speed": 350,
            "sparse_infill_speed": 350,
        }
    },
    "functional-precision": {
        "fastener": {
            "wall_loops": 4,
            "sparse_infill_density": "40%",
            "sparse_infill_pattern": "concentric",
            "outer_wall_speed": 100,
        },
        "bearing_surface": {
            "wall_loops": 4,
            "outer_wall_speed": 80,
            "top_surface_speed": 60,
        },
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "12%",
            "sparse_infill_pattern": "gyroid",
        },
        "global": {
            "wall_loops": 3,
            "sparse_infill_density": "20%",
            "sparse_infill_pattern": "gyroid",
            "top_shell_layers": 4,
            "bottom_shell_layers": 4,
        }
    },
    "decorative-display": {
        "cosmetic": {
            "wall_loops": 2,
            "ironing_type": "no_ironing",
        },
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "5%",
            "sparse_infill_pattern": "lightning",
        },
        "thin_wall": {
            "wall_loops": 2,
            "detect_thin_wall": 1,
        },
        "global": {
            "wall_loops": 2,
            "sparse_infill_density": "5%",
            "sparse_infill_pattern": "lightning",
            "top_shell_layers": 4,
            "bottom_shell_layers": 3,
        }
    },
    "decorative-draft": {
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "3%",
            "sparse_infill_pattern": "lightning",
            "sparse_infill_speed": 350,
        },
        "global": {
            "wall_loops": 2,
            "sparse_infill_density": "5%",
            "sparse_infill_pattern": "lightning",
            "top_shell_layers": 3,
            "bottom_shell_layers": 2,
            "layer_height": 0.28,
        }
    },
    "balanced": {
        "fastener": {
            "wall_loops": 4,
            "sparse_infill_density": "40%",
            "sparse_infill_pattern": "gyroid",
        },
        "neck": {
            "wall_loops": 4,
            "sparse_infill_density": "35%",
            "sparse_infill_pattern": "gyroid",
        },
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "8%",
            "sparse_infill_pattern": "gyroid",
        },
        "global": {
            "wall_loops": 3,
            "sparse_infill_density": "12%",
            "sparse_infill_pattern": "gyroid",
            "top_shell_layers": 4,
            "bottom_shell_layers": 3,
        }
    },
    "mixed": {
        "fastener": {
            "wall_loops": 5,
            "sparse_infill_density": "60%",
            "sparse_infill_pattern": "cubic",
        },
        "neck": {
            "wall_loops": 5,
            "sparse_infill_density": "50%",
            "sparse_infill_pattern": "gyroid",
        },
        "cosmetic": {
            "wall_loops": 2,
        },
        "bulk_interior": {
            "wall_loops": 2,
            "sparse_infill_density": "6%",
            "sparse_infill_pattern": "lightning",
        },
        "global": {
            "wall_loops": 3,
            "sparse_infill_density": "10%",
            "sparse_infill_pattern": "gyroid",
            "top_shell_layers": 4,
            "bottom_shell_layers": 3,
        }
    }
}
