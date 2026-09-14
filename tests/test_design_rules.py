import pytest
from blender_core.paramacraft.design_rules import (
    load_rules,
    query_rules,
    list_topics,
    check_design,
)


def test_load_rules():
    data = load_rules()
    assert "rules" in data
    assert len(data["rules"]) > 0


def test_list_topics():
    result = list_topics()
    assert result["status"] == "success"
    assert "topics" in result
    assert len(result["topics"]) > 0


def test_query_rules():
    result = query_rules(keyword="clearance")
    assert result["status"] == "success"
    assert len(result["rules"]) > 0


def test_check_design():
    result = check_design(description="A snap-fit enclosure lid with 2mm walls and pin joints")
    assert result["status"] == "success"
    assert len(result["rules"]) > 0
