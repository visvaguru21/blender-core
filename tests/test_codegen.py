from blender_core.codegen import generate, list_backends, normalize_spec

SPEC={"id":"desk-bin-001","backend":"openscad","template_id":"desk_organizer","dimensions":{"length_mm":120,"width_mm":80,"height_mm":40,"wall_mm":2.4},"features":[{"type":"hole","name":"mount","params":{"x":10,"y":10,"diameter":3.2}},{"type":"boss","name":"post","params":{"x":60,"y":40,"diameter":8,"height":6}}],"clearances":{"screw_clearance_mm":.3},"printer":{"nozzle_mm":.4}}
def test_normalize():
    part=normalize_spec(SPEC); assert part.shape_family=="bin" and len(part.features)==2
def test_backends(): assert set(list_backends())=={"openscad","build123d","blender","fusion"}
def test_open_scad():
    output=generate(SPEC,"openscad",validate=False).source
    assert "module desk_bin_001_body" in output and "cylinder" in output
def test_every_backend_generates():
    assert all(generate(SPEC,b,validate=False).source for b in list_backends())
