import os
import re
import json
import base64
from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional

from blender_core.reconstruction.models.spec import ReconstructionSpec
from blender_core.reconstruction.prompts import (
    RECONSTRUCTION_SYSTEM_PROMPT,
    CAD_DRAWING_PERCEPTION_PROMPT,
    RECONSTRUCTION_REPAIR_PROMPT,
    format_geometric_repair_feedback
)
from blender_core.reconstruction.perception.board_extractor import (
    cross_check_callout_against_pixels,
    PerceptionConflictError
)
from blender_core.reconstruction.validator.preflight import validate_spec, PreflightError
from blender_core.reconstruction.compiler.brep_builder import build_geometry, BuildError
from blender_core.reconstruction.validator.post_build import validate_geometry, PostBuildValidationError

class LLMProvider(ABC):
    """Abstract interface for multimodal LLM providers."""
    @abstractmethod
    def generate(
        self,
        prompt: str,
        image_path: Optional[str] = None,
        system_prompt: Optional[str] = None
    ) -> str:
        """Return the raw text response from the model."""
        pass

class OpenAIProvider(LLMProvider):
    """OpenAI multimodal provider for live vision models."""
    def __init__(self, api_key: Optional[str] = None, model: str = "gpt-4o"):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        if not self.api_key:
            raise ValueError("OpenAIProvider requires an API key.")
        from openai import OpenAI
        self.client = OpenAI(api_key=self.api_key)

    def generate(
        self,
        prompt: str,
        image_path: Optional[str] = None,
        system_prompt: Optional[str] = None
    ) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        user_content = []
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                b64_data = base64.b64encode(f.read()).decode("utf-8")
            ext = os.path.splitext(image_path)[1].lstrip(".").lower() or "png"
            mime_type = f"image/{ext}" if ext in ["png", "jpeg", "jpg", "webp"] else "image/png"
            user_content.append({
                "type": "image_url",
                "image_url": {"url": f"data:{mime_type};base64,{b64_data}"}
            })

        user_content.append({"type": "text", "text": prompt})
        messages.append({"role": "user", "content": user_content})

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.1
        )
        return response.choices[0].message.content or ""

class MockProvider(LLMProvider):
    """
    Mock multimodal provider for offline, deterministic CI testing.
    Strict discipline: returns raw string outputs with markdown fencing
    rather than pre-parsed dictionaries, testing JSON extraction and sanitization.
    """
    def __init__(self, responses: Optional[List[str]] = None):
        self.responses = responses or []
        self.call_history: List[Dict[str, Any]] = []
        self._current_index = 0

    def add_response(self, raw_response_text: str):
        self.responses.append(raw_response_text)

    def generate(
        self,
        prompt: str,
        image_path: Optional[str] = None,
        system_prompt: Optional[str] = None
    ) -> str:
        self.call_history.append({
            "prompt": prompt,
            "image_path": image_path,
            "system_prompt": system_prompt
        })
        if self._current_index < len(self.responses):
            resp = self.responses[self._current_index]
            self._current_index += 1
            return resp
        elif self.responses:
            return self.responses[-1]
        else:
            return "```json\n{\"status\": \"underdetermined\"}\n```"

class LLMDrawingInterpreter:
    """
    Multimodal LLM perception interpreter with deterministic pixel cross-checks
    and transactional repair loop.
    """
    def __init__(
        self,
        provider: LLMProvider,
        max_repair_attempts: int = 3,
        camera_scale: float = 120.0,
        pixel_tolerance_pct: float = 0.05 # 5% tiered tolerance for clean engineering drawings
    ):
        self.provider = provider
        self.max_repair_attempts = max_repair_attempts
        self.camera_scale = camera_scale
        self.pixel_tolerance_pct = pixel_tolerance_pct

    def interpret_drawing(
        self,
        drawing_path: str,
        tokens: Optional[List[Dict[str, Any]]] = None,
        panel_crops: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Interpret an engineering drawing sheet into an auditable ReconstructionSpec.
        Executes:
        1. Multimodal LLM perception call with formatted OCR token context.
        2. Raw string markdown stripping and JSON extraction.
        3. Tiered 5% pixel cross-check against visual silhouettes.
        4. Preflight semantic validation (including multi-view consistency).
        5. Transactional repair loop with geometric feedback translation on gate failures.
        """
        log = []
        tokens_summary = ""
        if tokens:
            tokens_summary = "\nEXTRACTED OCR TOKENS (Text, Confidence, Box [l,t,w,h]):\n"
            for t in tokens[:60]: # Top 60 tokens
                box_str = f"[{t.get('box', [0,0,0,0])[0]}, {t.get('box', [0,0,0,0])[1]}, {t.get('box', [0,0,0,0])[2]}, {t.get('box', [0,0,0,0])[3]}]"
                tokens_summary += f"- '{t.get('text', '')}' (conf: {t.get('conf', 0.0):.1f}%, box: {box_str})\n"

        user_prompt = f"{CAD_DRAWING_PERCEPTION_PROMPT}\n{tokens_summary}"

        attempt = 0
        current_prompt = user_prompt
        last_raw_response = ""
        last_error = None

        while attempt <= self.max_repair_attempts:
            attempt += 1
            log.append({"attempt": attempt, "prompt_preview": current_prompt[:250]})

            # 1. Query Provider
            raw_response = self.provider.generate(
                prompt=current_prompt,
                image_path=drawing_path,
                system_prompt=RECONSTRUCTION_SYSTEM_PROMPT
            )
            last_raw_response = raw_response

            # 2. Extract and Parse JSON
            try:
                spec_dict = self._extract_json(raw_response)
            except Exception as e:
                last_error = e
                feedback = f"JSON parsing failed: {e}. Return valid JSON enclosed in ```json ... ```."
                current_prompt = RECONSTRUCTION_REPAIR_PROMPT.format(
                    feedback=feedback,
                    previous_spec_json=raw_response[:500]
                )
                continue

            # Check if LLM explicitly declined/flagged
            if spec_dict.get("status") in ["underdetermined", "unsupported_geometry", "inconsistent_evidence"]:
                return {
                    "status": spec_dict["status"],
                    "accepted": False,
                    "spec": None,
                    "attempts": attempt,
                    "raw_response": raw_response,
                    "log": log
                }

            # 3. Instantiate and Validate Pydantic Schema
            try:
                spec = ReconstructionSpec(**spec_dict)
            except Exception as e:
                last_error = e
                feedback = f"Schema validation failed: {e}. Match the exact ReconstructionSpec structure."
                current_prompt = RECONSTRUCTION_REPAIR_PROMPT.format(
                    feedback=feedback,
                    previous_spec_json=json.dumps(spec_dict, indent=2)
                )
                continue

            # 4. Enforce Multi-View Consistency and Preflight Checks
            try:
                validate_spec(spec)
            except PreflightError as e:
                last_error = e
                err_lower = str(e).lower()
                if "perspective" in err_lower or "underdetermined" in err_lower:
                    return {
                        "status": "underdetermined",
                        "accepted": False,
                        "spec": None,
                        "attempts": attempt,
                        "failure_reason": str(e),
                        "raw_response": raw_response,
                        "log": log
                    }
                feedback = format_geometric_repair_feedback(e)
                current_prompt = RECONSTRUCTION_REPAIR_PROMPT.format(
                    feedback=feedback,
                    previous_spec_json=spec.model_dump_json(indent=2)
                )
                continue

            # In scale-invariant mode, auto-scale camera anchor if requested
            cam_scale = self.camera_scale
            if getattr(spec.evidence, "is_scale_invariant", False) and panel_crops and "front" in panel_crops:
                from blender_core.reconstruction.perception.board_extractor import compute_scale_invariant_camera_scale
                im = Image.open(panel_crops["front"])
                max_dim_mm = max(spec.geometry.overall_width, spec.geometry.overall_length, spec.geometry.overall_height)
                # Calibrate camera scale against reference image max pixel dimension
                cam_scale = compute_scale_invariant_camera_scale(
                    cad_max_extent_mm=max_dim_mm,
                    reference_max_extent_px=max(im.width, im.height) * 0.75, # nominal centered span
                    render_resolution=spec.render_contract.resolution[0]
                )
                spec.render_contract.camera_scale = cam_scale

            # 5. Enforce Tiered Pixel Cross-Check against Panel Silhouettes
            if panel_crops and not getattr(spec.evidence, "is_scale_invariant", False):
                pixel_conflict = None
                geom = spec.geometry
                
                # Check width against Front view
                if "front" in panel_crops and os.path.exists(panel_crops["front"]):
                    try:
                        cross_check_callout_against_pixels(
                            panel_crop_path=panel_crops["front"],
                            callout_value=geom.overall_width,
                            dimension_axis="width",
                            camera_scale=cam_scale,
                            tolerance_pct=self.pixel_tolerance_pct,
                            is_clean_drawing=True
                        )
                    except PerceptionConflictError as pe:
                        pixel_conflict = pe

                # Check height against Front view
                if pixel_conflict is None and "front" in panel_crops and os.path.exists(panel_crops["front"]):
                    try:
                        cross_check_callout_against_pixels(
                            panel_crop_path=panel_crops["front"],
                            callout_value=geom.overall_height,
                            dimension_axis="height",
                            camera_scale=self.camera_scale,
                            tolerance_pct=self.pixel_tolerance_pct,
                            is_clean_drawing=True
                        )
                    except PerceptionConflictError as pe:
                        pixel_conflict = pe

                # Check length against Top view
                if pixel_conflict is None and "top" in panel_crops and os.path.exists(panel_crops["top"]):
                    try:
                        cross_check_callout_against_pixels(
                            panel_crop_path=panel_crops["top"],
                            callout_value=geom.overall_length,
                            dimension_axis="height", # Length is vertical in top view
                            camera_scale=self.camera_scale,
                            tolerance_pct=self.pixel_tolerance_pct,
                            is_clean_drawing=True
                        )
                    except PerceptionConflictError as pe:
                        pixel_conflict = pe

                if pixel_conflict:
                    last_error = pixel_conflict
                    feedback = format_geometric_repair_feedback(pixel_conflict)
                    current_prompt = RECONSTRUCTION_REPAIR_PROMPT.format(
                        feedback=feedback,
                        previous_spec_json=spec.model_dump_json(indent=2)
                    )
                    continue

            # 6. Physical Geometry Validation Gate (CAD compile + post-build physical gates)
            try:
                solid = build_geometry(spec)
                metrics = validate_geometry(solid, spec)
            except (BuildError, PostBuildValidationError) as ge:
                last_error = ge
                feedback = format_geometric_repair_feedback(ge)
                current_prompt = RECONSTRUCTION_REPAIR_PROMPT.format(
                    feedback=feedback,
                    previous_spec_json=spec.model_dump_json(indent=2)
                )
                continue

            # All gates passed!
            return {
                "status": "accepted",
                "accepted": True,
                "spec": spec,
                "solid": solid,
                "metrics": metrics,
                "attempts": attempt,
                "raw_response": raw_response,
                "log": log
            }

        # Exhausted repair attempts
        return {
            "status": "rejected_max_repairs_exceeded",
            "accepted": False,
            "spec": None,
            "attempts": attempt,
            "failure_reason": str(last_error),
            "raw_response": last_raw_response,
            "log": log
        }

    def _extract_json(self, raw_text: str) -> Dict[str, Any]:
        """Strip markdown fences and parse the JSON block."""
        text = raw_text.strip()
        # Look for ```json ... ``` or ``` ... ```
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.IGNORECASE)
        if match:
            text = match.group(1).strip()
        
        # If no markdown block found, find outer curly braces
        if not (text.startswith("{") and text.endswith("}")):
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                text = text[start:end + 1]

        return json.loads(text)
