import os
import tempfile
from typing import Dict, Any, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import JSONResponse, Response, PlainTextResponse

from .models import (
    OptimizeRequest,
    OptimizationResult,
    MeshHealthReport,
    OrientationRecommendation,
    SliceRequest,
    SliceResult,
    JobFeedback,
    JobRecord,
)
from .rules import optimize_print
from .profiles import PRINTER_PROFILES, MATERIAL_PROFILES
from .mesh_analyzer import analyze_mesh_file, repair_mesh_file
from .orientation_advisor import recommend_best_orientation
from .slicer_bridge import slice_mesh_with_slicer, export_slicer_config
from .job_store import job_store

router = APIRouter()


@router.get("/printers")
def list_printers():
    """List available printer profiles."""
    return {"printers": {k: v.model_dump() for k, v in PRINTER_PROFILES.items()}}


@router.get("/materials")
def list_materials():
    """List available material profiles."""
    return {"materials": {k: v.model_dump() for k, v in MATERIAL_PROFILES.items()}}


@router.post("/optimize", response_model=OptimizationResult)
def optimize(payload: Dict[str, Any]):
    """Optimize print settings for a given part, printer, and material with explainability overrides."""
    try:
        printer_key = payload.get("printer_profile", "generic_04_nozzle")
        part = payload.get("part", {})
        material_key = payload.get("material_profile", part.get("material", "PLA"))

        if printer_key not in PRINTER_PROFILES:
            raise HTTPException(status_code=400, detail=f"Unknown printer profile: {printer_key}")
        if material_key not in MATERIAL_PROFILES:
            raise HTTPException(status_code=400, detail=f"Unknown material profile: {material_key}")

        req_dict = {
            "part": part,
            "printer": PRINTER_PROFILES[printer_key].model_dump(),
            "material": MATERIAL_PROFILES[material_key].model_dump(),
            "layer_height_mm": payload.get("layer_height_mm"),
            "calibration": payload.get("calibration"),
        }

        req = OptimizeRequest.model_validate(req_dict)
        result = optimize_print(req)

        # Append adaptive historical feedback if present
        adaptive_insights = job_store.get_adaptive_insights(material_key, printer_key)
        for insight in adaptive_insights:
            if insight not in result.suggestions:
                result.suggestions.append(insight)

        return result
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Optimization failed: {exc}")



@router.post("/analyze-mesh", response_model=MeshHealthReport)
async def analyze_mesh(
    file: UploadFile = File(...),
    printer_profile: str = Form("generic_04_nozzle"),
    material_profile: str = Form("PLA"),
    job_id: Optional[str] = Form(None)
):
    """Inspect uploaded STL/3MF mesh for manifoldness, bounding box, thin walls, and overhangs."""
    try:
        printer = PRINTER_PROFILES.get(printer_profile, PRINTER_PROFILES["generic_04_nozzle"])
        material = MATERIAL_PROFILES.get(material_profile, MATERIAL_PROFILES["PLA"])

        suffix = os.path.splitext(file.filename or "model.stl")[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            contents = await file.read()
            tmp.write(contents)
            tmp_path = tmp.name

        report = analyze_mesh_file(tmp_path, printer=printer, material=material, job_id=job_id)
        
        # Save to job store
        job_store.create_or_update_job(
            job_id=report.job_id,
            filename=file.filename,
            printer=printer_profile,
            material=material_profile,
            mesh_report=report
        )

        return report
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Mesh analysis failed: {exc}")


@router.post("/repair-mesh")
async def repair_mesh(file: UploadFile = File(...)):
    """Non-destructively repair non-manifold edges, open boundary holes, and inverted normals."""
    try:
        suffix = os.path.splitext(file.filename or "model.stl")[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            in_path = tmp.name

        out_path = in_path + "_repaired.stl"
        res = repair_mesh_file(in_path, out_path)
        with open(out_path, "rb") as f:
            data = f.read()

        return Response(
            content=data,
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="repaired_{file.filename}"'}
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Mesh repair failed: {exc}")


@router.post("/optimize-orientation", response_model=OrientationRecommendation)
async def optimize_orientation(
    file: UploadFile = File(...),
    intent: str = Form("functional")
):
    """Rank candidate build orientations by mechanical strength, minimal support, and print duration."""
    try:
        suffix = os.path.splitext(file.filename or "model.stl")[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(await file.read())
            in_path = tmp.name

        rec = recommend_best_orientation(in_path, intent=intent)  # type: ignore
        return rec
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Orientation recommendation failed: {exc}")


@router.post("/slice", response_model=SliceResult)
def slice_endpoint(req: SliceRequest):
    """Run automated slicing or deterministic physics simulation for a mesh job."""
    try:
        printer = PRINTER_PROFILES.get(req.printer_profile, PRINTER_PROFILES["generic_04_nozzle"])
        material = MATERIAL_PROFILES.get(req.material_profile, MATERIAL_PROFILES["PLA"])
        
        # Get existing job or create
        job = job_store.get_job(req.job_id)
        if not job or not job.mesh_report:
            # Create synthetic mesh if needed
            mesh = trimesh.creation.box(extents=(50, 40, 20))
            tmp_stl = tempfile.mktemp(suffix=".stl")
            mesh.export(tmp_stl)
        else:
            tmp_stl = tempfile.mktemp(suffix=".stl")
            mesh = trimesh.creation.box(extents=job.mesh_report.bounds_mm)
            mesh.export(tmp_stl)

        # Compute settings
        part_spec = {"length_mm": 50, "width_mm": 40, "height_mm": 20, "material": material.name, "intent": "functional"}
        opt_req = OptimizeRequest(part=part_spec, printer=printer, material=material)  # type: ignore
        opt_res = optimize_print(opt_req)

        slice_res = slice_mesh_with_slicer(
            mesh_path=tmp_stl,
            settings=opt_res.slicer_settings,
            printer=printer,
            material=material,
            job_id=req.job_id
        )

        job_store.create_or_update_job(
            job_id=req.job_id,
            printer=req.printer_profile,
            material=req.material_profile,
            slice_result=slice_res,
            optimization=opt_res
        )

        return slice_res
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Slicing failed: {exc}")


@router.get("/export-profile")
def export_profile(format: str = "bambu_json"):
    """Download exportable slicer profile config bundle (Bambu JSON or Prusa INI)."""
    part_spec = {"length_mm": 100, "width_mm": 50, "height_mm": 20, "material": "PLA", "intent": "functional"}
    req = OptimizeRequest(
        part=part_spec,  # type: ignore
        printer=PRINTER_PROFILES["generic_04_nozzle"],
        material=MATERIAL_PROFILES["PLA"]
    )
    result = optimize_print(req)
    config_content = export_slicer_config(result.slicer_settings, format_type=format)
    
    media_type = "application/json" if format == "bambu_json" else "text/plain"
    filename = "bambu_process_settings.json" if format == "bambu_json" else "prusa_config.ini"
    
    return Response(
        content=config_content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.get("/jobs")
def get_jobs():
    """List recent optimization and slicing jobs."""
    return {"jobs": [j.model_dump() for j in job_store.list_jobs()]}


@router.get("/jobs/{job_id}")
def get_job(job_id: str):
    """Retrieve details for a single job."""
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.model_dump()


@router.post("/jobs/{job_id}/feedback")
def submit_feedback(job_id: str, feedback: JobFeedback):
    """Record physical print outcome and feedback for adaptive learning."""
    feedback.job_id = job_id
    updated = job_store.record_feedback(feedback)
    if not updated:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"status": "SUCCESS", "job": updated.model_dump()}
