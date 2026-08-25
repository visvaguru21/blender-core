from fastapi import APIRouter, HTTPException
from .models import OptimizeRequest, OptimizationResult
from .rules import optimize_print
from .profiles import PRINTER_PROFILES, MATERIAL_PROFILES

router = APIRouter()

@router.post("/optimize", response_model=OptimizationResult)
def optimize(req: OptimizeRequest):
    """
    Optimize print settings for a given part, printer, and material.
    Returns recommended slicer settings, risk score, warnings, and suggestions.
    """
    try:
        result = optimize_print(req)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/printers")
def list_printers():
    """List available printer profile keys."""
    return list(PRINTER_PROFILES.keys())

@router.get("/materials")
def list_materials():
    """List available material profile keys."""
    return list(MATERIAL_PROFILES.keys())
