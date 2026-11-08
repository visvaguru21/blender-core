"""Independent STL topology/feature checks; requires numpy and trimesh, not bpy."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import trimesh

TOLERANCE_MM = 0.035


def unique_sorted(values):
    result = []
    for value in sorted(values):
        if not result or abs(result[-1]-value) > 0.001:
            result.append(float(value))
    return result


def section_crossings(mesh, z, centre, axis):
    """Intersect the actual triangles with a plane then an in-plane axis line."""
    segments = trimesh.intersections.mesh_plane(mesh, [0,0,1], [0,0,z])
    other = 1-axis
    fixed = centre[other]
    hits = []
    for a, b in segments:
        delta = b[other]-a[other]
        if abs(delta) < 1e-9:
            continue
        fraction = (fixed-a[other])/delta
        if -1e-8 <= fraction <= 1+1e-8:
            hits.append(a[axis]+fraction*(b[axis]-a[axis]))
    return unique_sorted(hits)


def opening_width(mesh, z, centre, axis):
    hits = section_crossings(mesh, z, centre, axis)
    left = [p for p in hits if p < centre[axis]-0.001]
    right = [p for p in hits if p > centre[axis]+0.001]
    if not left or not right:
        raise ValueError("No opposing opening boundaries at expected centre")
    # Even/odd crossing count establishes that the centre is void, not solid.
    if len(right) % 2:
        raise ValueError("Expected a void at the switch/ring centre")
    return min(right)-max(left)


def vertical_hits(mesh, x, y):
    """Barycentric vertical-ray intersections, avoiding optional rtree dependency."""
    triangles = mesh.triangles
    a = triangles[:,0]
    u, v = triangles[:,1]-a, triangles[:,2]-a
    det = u[:,0]*v[:,1]-u[:,1]*v[:,0]
    valid = np.abs(det) > 1e-9
    a, u, v, det = a[valid], u[valid], v[valid], det[valid]
    px, py = x-a[:,0], y-a[:,1]
    b = (px*v[:,1]-py*v[:,0])/det
    c = (u[:,0]*py-u[:,1]*px)/det
    valid = (b >= -1e-7) & (c >= -1e-7) & (b+c <= 1+1e-7)
    heights = a[:,2]+b*u[:,2]+c*v[:,2]
    return unique_sorted(heights[valid])


def check_export(path, record):
    mesh = trimesh.load_mesh(path, process=True)
    checks = []

    def check(name, passed, observed, expected):
        checks.append({"assertion": name, "status": "PASS" if passed else "FAIL",
                       "observed": observed, "expected": expected})

    def close(name, observed, expected):
        passed = bool(np.allclose(observed, expected, atol=TOLERANCE_MM, rtol=0))
        check(name, passed, observed, expected)

    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    check("artifact hash", digest == record["sha256"], digest, record["sha256"])
    check("finite nonempty mesh", bool(len(mesh.faces) and np.isfinite(mesh.vertices).all()),
          {"vertices": len(mesh.vertices), "triangles": len(mesh.faces)}, "finite nonempty")
    check("closed consistent positive-volume solid",
          bool(mesh.is_watertight and mesh.is_winding_consistent and mesh.volume > 0),
          {"watertight": bool(mesh.is_watertight), "winding_consistent": bool(mesh.is_winding_consistent),
           "volume_mm3": float(mesh.volume)}, "watertight, consistent winding, volume > 0")
    count = len(mesh.split(only_watertight=False))
    check("connected solid", count == 1, count, 1)
    close("Z bounds in millimetres", mesh.bounds[:,2].tolist(), [0, record["height_mm"]])
    span_crossings = section_crossings(mesh, record["height_mm"]*0.55, [0,0], 0)
    if span_crossings:
        close("body width in millimetres", span_crossings[-1]-span_crossings[0], record["width_mm"])
    else:
        check("body width in millimetres", False, "no section", record["width_mm"])
    for index, (x, y) in enumerate(record["centres_mm"]):
        for axis in (0,1):
            for feature, z, expected in [
                ("plate opening", record["height_mm"]-record["plate_mm"]*0.5, record["cutout_mm"]),
                ("clip relief", (record["floor_mm"]+record["height_mm"]-record["plate_mm"])/2,
                 record["relief_mm"]),
            ]:
                name = f"switch {index+1} {feature} {'XY'[axis]}"
                try:
                    close(name, opening_width(mesh, z, [x,y], axis), expected)
                except ValueError as error:
                    check(name, False, str(error), expected)
        # Sample the centre and four points throughout each floor, not just bbox.
        for n, (dx, dy) in enumerate([(0,0),(-0.35,-0.35),(-0.35,0.35),(0.35,-0.35),(0.35,0.35)]):
            hits = vertical_hits(mesh, x+dx*record["cutout_mm"], y+dy*record["cutout_mm"])
            expected = [0, record["floor_mm"]] if record["floor_mm"] else []
            if len(hits) == len(expected):
                close(f"switch {index+1} floor sample {n+1}", hits, expected)
            else:
                check(f"switch {index+1} floor sample {n+1}", False, hits, expected)
        # A ray between opening and relief boundaries must hit the deck underside.
        edge_x = x+(record["cutout_mm"]+record["relief_mm"])/4
        hits = vertical_hits(mesh, edge_x, y+0.173)
        expected = ([0,record["floor_mm"]] if record["floor_mm"] else []) + [
            record["height_mm"]-record["plate_mm"], record["height_mm"]]
        if len(hits) == len(expected):
            close(f"switch {index+1} retention deck", hits, expected)
        else:
            check(f"switch {index+1} retention deck", False, hits, expected)
    ring = record.get("ring")
    if ring:
        try:
            close("keyring through-hole", opening_width(mesh, ring["height_mm"]/2,
                  ring["centre_mm"], 0), ring["diameter_mm"])
        except ValueError as error:
            check("keyring through-hole", False, str(error), ring["diameter_mm"])
    return {"file": str(path), "sha256": digest,
            "status": "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL",
            "checks": checks}


def verify_manifest(manifest_path):
    manifest_path = Path(manifest_path).resolve()
    manifest = json.loads(manifest_path.read_text())
    if manifest.get("schema") != "keyboard-clicker.v1" or not manifest.get("exports"):
        raise ValueError("Expected a nonempty keyboard-clicker.v1 manifest")
    results = []
    for record in manifest["exports"]:
        path = (manifest_path.parent/record["file"]).resolve()
        if path.parent != manifest_path.parent:
            raise ValueError("Export path must stay in the manifest directory")
        results.append(check_export(path, record))
    return {"status": "PASS" if all(r["status"] == "PASS" for r in results) else "FAIL",
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "method": "Reopened STL triangles; mesh-plane sections and barycentric vertical rays",
            "tolerance_mm": TOLERANCE_MM, "exports": results,
            "coverage": "Each opening X/Y and relief X/Y; 5 floor points and 1 deck ray per switch; ring hole",
            "limits": "No complete wall/self-intersection proof, physical fit, clip force, travel or slicing",
            "physical_fit": "BLOCKED", "slicing": "BLOCKED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = verify_manifest(args.manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps({"status": report["status"], "exports": len(report["exports"]),
                      "checks": sum(len(r["checks"]) for r in report["exports"]), "report": str(args.output)}))
    if report["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
