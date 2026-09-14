import os
import sys

# Ensure root & src in path
root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src_dir = os.path.join(root_dir, "src")
for p in [root_dir, src_dir]:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    import pytest
except ImportError:
    pytest = None

from blender_core.paramacraft.catalog import TemplateCatalog
from blender_core.paramacraft.engine import ParamacraftEngine
from blender_core.paramacraft.exporter import ParamacraftExporter
from blender_core.paramacraft.slicer_bridge import ParamacraftSlicerBridge
from blender_core.paramacraft.models import TemplateEngine

SCRATCH_TEST_DIR = os.path.join(root_dir, "scratch", "test_runs")


def setup_scratch():
    os.makedirs(SCRATCH_TEST_DIR, exist_ok=True)


if pytest:
    @pytest.fixture(scope="session", autouse=True)
    def _pytest_setup():
        setup_scratch()


def test_catalog_discovery():
    catalog = TemplateCatalog()
    templates = catalog.list_templates()
    assert len(templates) >= 21

    tmpl_ids = [t.id for t in templates]
    for expected_id in [
        "desk_organizer",
        "parametric_vase",
        "phone_stand",
        "snap_box",
        "custom_keychain",
        "threaded_container",
        "mechanical_bracket",
        "gridfinity_bin",
        "spur_gear",
        "cable_clip",
        "battery_dispenser",
        "parametric_funnel",
        "honeycomb_tile",
        "geometric_coaster",
        "spool_adapter",
        "rugged_box",
        "hex_bit_holder",
        "caliper_stand",
        "measuring_scoop",
        "sd_card_case",
        "wire_duct",
    ]:
        assert expected_id in tmpl_ids

    # Check parameter definitions
    vase = catalog.get_template("parametric_vase")
    assert vase is not None
    assert vase.engine == TemplateEngine.BUILD123D
    assert len(vase.parameters) >= 5


@pytest.mark.skipif(not __import__("shutil").which("openscad"), reason="OpenSCAD not installed")
def test_openscad_generation():
    catalog = TemplateCatalog()
    engine = ParamacraftEngine()

    tmpl = catalog.get_template("desk_organizer")
    script_path = catalog.get_template_source_path("desk_organizer")
    out_stl = os.path.join(SCRATCH_TEST_DIR, "test_desk_organizer.stl")

    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters={"compartments_x": 1, "compartments_y": 1, "height": 20},
        output_stl_path=out_stl,
    )

    assert result.success is True
    assert os.path.exists(out_stl)
    assert result.is_watertight is True
    assert result.is_manifold is True
    assert result.fits_bambu_p1s is True
    assert result.volume_cm3 > 0.0


def test_build123d_generation():
    catalog = TemplateCatalog()
    engine = ParamacraftEngine()

    tmpl = catalog.get_template("mechanical_bracket")
    script_path = catalog.get_template_source_path("mechanical_bracket")
    out_stl = os.path.join(SCRATCH_TEST_DIR, "test_bracket.stl")

    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters={"arm_length_a": 40.0, "arm_length_b": 40.0, "bracket_width": 25.0},
        output_stl_path=out_stl,
    )

    assert result.success is True
    assert os.path.exists(out_stl)
    assert result.is_watertight is True
    assert result.triangle_count > 0


@pytest.mark.skipif(not __import__("shutil").which("openscad"), reason="OpenSCAD not installed")
def test_bambu_3mf_export():
    catalog = TemplateCatalog()
    engine = ParamacraftEngine()
    exporter = ParamacraftExporter()

    tmpl = catalog.get_template("custom_keychain")
    script_path = catalog.get_template_source_path("custom_keychain")
    out_stl = os.path.join(SCRATCH_TEST_DIR, "test_keychain.stl")
    out_3mf = os.path.join(SCRATCH_TEST_DIR, "test_keychain.3mf")

    result = engine.build_model(
        template=tmpl,
        script_path=script_path,
        parameters={"tag_text": "BAMBU"},
        output_stl_path=out_stl,
    )
    assert result.success is True

    exported_3mf = exporter.export_bambu_3mf(
        source_stl=out_stl,
        output_3mf_path=out_3mf,
        object_name="test_keychain",
    )

    assert os.path.exists(exported_3mf)
    assert os.path.getsize(exported_3mf) > 1000  # Non-empty 3MF archive


from unittest.mock import patch

def test_slicer_bridge_is_available():
    slicer = ParamacraftSlicerBridge(slicer_bin="/dummy/path")

    with patch("os.path.isfile") as mock_isfile, patch("os.access") as mock_access:
        # Both true
        mock_isfile.return_value = True
        mock_access.return_value = True
        assert slicer.is_available() is True

        # isfile true, access false
        mock_isfile.return_value = True
        mock_access.return_value = False
        assert slicer.is_available() is False

        # isfile false, access true
        mock_isfile.return_value = False
        mock_access.return_value = True
        assert slicer.is_available() is False

        # Both false
        mock_isfile.return_value = False
        mock_access.return_value = False
        assert slicer.is_available() is False


def test_slicer_bridge():
    slicer = ParamacraftSlicerBridge()
    if not slicer.is_available():
        if pytest:
            pytest.skip("Bambu Studio CLI not available on system")
        return

    stl_path = os.path.join(SCRATCH_TEST_DIR, "test_keychain.stl")
    if not os.path.exists(stl_path):
        if pytest:
            pytest.skip("Test STL not found")
        return

    metrics = slicer.slice(stl_path)
    assert metrics.print_time_s > 0
    assert metrics.layer_count > 0
    assert metrics.filament_weight_g > 0


if __name__ == "__main__":
    print("Running ParamaCraft test suite...")
    setup_scratch()
    test_catalog_discovery()
    print("  ✅ test_catalog_discovery passed")
    test_openscad_generation()
    print("  ✅ test_openscad_generation passed")
    test_build123d_generation()
    print("  ✅ test_build123d_generation passed")
    test_bambu_3mf_export()
    print("  ✅ test_bambu_3mf_export passed")
    test_slicer_bridge_is_available()
    print("  ✅ test_slicer_bridge_is_available passed")
    test_slicer_bridge()
    print("  ✅ test_slicer_bridge passed")
    print("\n🎉 ALL 5 PARAMACRAFT TESTS PASSED!")

import json
from http.server import HTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import threading
from blender_core.paramacraft.server import ParamacraftHandler, start_server, CACHE_DIR, WEB_DIR

def test_stateless_fallback():
    ParamacraftHandler.catalog = TemplateCatalog()
    ParamacraftHandler.engine = ParamacraftEngine()
    
    server = HTTPServer(("127.0.0.1", 0), ParamacraftHandler)
    port = server.server_address[1]
    
    thread = threading.Thread(target=server.serve_forever)
    thread.daemon = True
    thread.start()
    
    # 1. Provide an auth token
    import os
    os.environ["PARAMACRAFT_API_TOKEN"] = "test-token"
    
    try:
        # 2. Invalid method
        req = Request(f"http://127.0.0.1:{port}/api/rpc", method="POST")
        req.add_header("Authorization", "Bearer test-token")
        data = json.dumps({"method": "unknown_method"}).encode("utf-8")
        try:
            urlopen(req, data=data)
            assert False, "Should have failed with 400"
        except HTTPError as e:
            assert e.code == 400
            
        # 3. Valid method but missing template
        req2 = Request(f"http://127.0.0.1:{port}/api/rpc", method="POST")
        req2.add_header("Authorization", "Bearer test-token")
        data2 = json.dumps({"method": "generate", "params": {"template_id": "nonexistent_template"}}).encode("utf-8")
        try:
            urlopen(req2, data=data2)
            assert False, "Should have failed with 400"
        except HTTPError as e:
            assert e.code == 400
            
    finally:
        server.shutdown()
        server.server_close()
