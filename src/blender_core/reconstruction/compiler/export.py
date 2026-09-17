import os
import json
import hashlib
from typing import Dict, Any
import build123d as bd

def calculate_sha256(filepath: str) -> str:
    hasher = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()

def export_results(
    solid: bd.Part,
    output_dir: str,
    spec_id: str,
    candidate_id: str = "candidate_001",
    linear_deflection: float = 0.01,
    angular_deflection: float = 0.1
) -> Dict[str, Any]:
    """
    Export the authoritative solid to STEP and a derived mesh to STL.
    Generates a full handoff manifest documenting units, transforms, and tessellation.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    step_path = os.path.join(output_dir, f"{spec_id}.step")
    stl_path = os.path.join(output_dir, f"{spec_id}.stl")
    manifest_path = os.path.join(output_dir, f"{spec_id}_manifest.json")
    
    # 1. Authoritative STEP export
    bd.export_step(solid, step_path)
    
    # 2. Derived mesh STL export with controlled tessellation
    bd.export_stl(
        solid,
        stl_path,
        tolerance=linear_deflection,
        angular_tolerance=angular_deflection
    )
    
    step_hash = calculate_sha256(step_path)
    stl_hash = calculate_sha256(stl_path)
    
    manifest_data = {
        "spec_id": spec_id,
        "candidate_id": candidate_id,
        "units": "mm",
        "cad_engine": f"build123d {bd.__version__}",
        "export_transform": {
            "origin": [0.0, 0.0, 0.0],
            "up_axis": "Z",
            "front_axis": "-Y"
        },
        "tessellation": {
            "format": "STL",
            "linear_deflection_mm": linear_deflection,
            "angular_deflection_rad": angular_deflection
        },
        "artifacts": {
            "step": {
                "path": step_path,
                "sha256": step_hash
            },
            "stl": {
                "path": stl_path,
                "sha256": stl_hash
            }
        }
    }
    
    with open(manifest_path, "w") as f:
        json.dump(manifest_data, f, indent=2)
        
    return {
        "step": step_path,
        "stl": stl_path,
        "manifest": manifest_path,
        "step_hash": step_hash,
        "stl_hash": stl_hash
    }
