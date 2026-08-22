"""Unit tests for strategy synthesis and profile matrices."""

from tools.print_opt.strategy.synthesize import synthesize_strategy
from tools.print_opt.strategy.profiles import PROFILE_WEIGHTS, STRATEGY_MATRICES


def test_profile_definitions():
    assert "functional-structural" in STRATEGY_MATRICES
    assert "decorative-display" in STRATEGY_MATRICES
    assert "w_s" in PROFILE_WEIGHTS["functional-structural"]


def test_synthesize_functional_strategy():
    zones = [
        {
            "id": "fastener_1",
            "type": "fastener",
            "criticality": 0.9,
            "bounds": {"shape": "cylinder", "radius": 6.0, "height": 20.0},
            "center": [10.0, 10.0, 0.0]
        },
        {
            "id": "bulk_1",
            "type": "bulk_interior",
            "criticality": 0.1,
            "bounds": {"shape": "box", "extents": [40.0, 30.0, 15.0]},
            "center": [0.0, 0.0, 0.0]
        }
    ]

    plan = synthesize_strategy(zones, profile="functional-structural")
    assert plan["modifier_count"] == 2
    assert "global_overrides" in plan
    
    mod_fast = next(m for m in plan["modifiers"] if m["zone_type"] == "fastener")
    assert mod_fast["params"]["wall_loops"] == "5" or mod_fast["params"]["wall_loops"] == 5
    assert "60%" in mod_fast["params"]["sparse_infill_density"]

    mod_bulk = next(m for m in plan["modifiers"] if m["zone_type"] == "bulk_interior")
    assert "12%" in mod_bulk["params"]["sparse_infill_density"]
