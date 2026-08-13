import json
import sys

try:
    import bmesh
    import bpy

    audit_results = []
    for obj in bpy.context.scene.objects:
        if obj.type == 'MESH':
            # Check unapplied scale
            scale = list(obj.scale)
            unapplied_scale = any(abs(s - 1.0) > 1e-4 for s in scale)

            # Audit bmesh topology
            bm = bmesh.new()
            bm.from_mesh(obj.data)

            non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
            ngons = sum(1 for f in bm.faces if len(f.verts) > 4)

            audit_results.append({
                "name": obj.name,
                "scale": scale,
                "unapplied_scale": unapplied_scale,
                "vertex_count": len(bm.verts),
                "face_count": len(bm.faces),
                "non_manifold_edges": non_manifold,
                "ngon_count": ngons
            })
            bm.free()

    report = {"scene_objects_audited": audit_results}
    print(json.dumps(report, indent=2))
except Exception as e:
    print(f"Scene audit error: {e}")
