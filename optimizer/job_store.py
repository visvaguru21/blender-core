import os
import json
import time
from typing import Dict, List, Optional
from .models import JobRecord, JobFeedback, MeshHealthReport, OrientationRecommendation, OptimizationResult, SliceResult


JOBS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "artifacts", "jobs")


class JobStore:
    """Manages print optimization and slicing job history with an adaptive feedback loop."""

    def __init__(self, storage_dir: str = JOBS_DIR):
        self.storage_dir = storage_dir
        os.makedirs(self.storage_dir, exist_ok=True)
        self.jobs_file = os.path.join(self.storage_dir, "jobs_history.json")
        self._jobs: Dict[str, JobRecord] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.jobs_file):
            try:
                with open(self.jobs_file, "r") as f:
                    data = json.load(f)
                    for j in data:
                        rec = JobRecord.model_validate(j)
                        self._jobs[rec.job_id] = rec
            except Exception:
                pass

    def _save(self):
        try:
            with open(self.jobs_file, "w") as f:
                json.dump([j.model_dump() for j in self._jobs.values()], f, indent=2)
        except Exception:
            pass

    def create_or_update_job(
        self,
        job_id: str,
        filename: Optional[str] = None,
        printer: str = "generic_04_nozzle",
        material: str = "PLA",
        intent: str = "functional",
        mesh_report: Optional[MeshHealthReport] = None,
        orientation: Optional[OrientationRecommendation] = None,
        optimization: Optional[OptimizationResult] = None,
        slice_result: Optional[SliceResult] = None,
    ) -> JobRecord:
        record = self._jobs.get(job_id)
        if record is None:
            record = JobRecord(
                job_id=job_id,
                created_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                filename=filename,
                printer=printer,
                material=material,
                intent=intent,
                mesh_report=mesh_report,
                orientation=orientation,
                optimization=optimization,
                slice_result=slice_result,
            )
        else:
            if filename: record.filename = filename
            if printer: record.printer = printer
            if material: record.material = material
            if intent: record.intent = intent
            if mesh_report: record.mesh_report = mesh_report
            if orientation: record.orientation = orientation
            if optimization: record.optimization = optimization
            if slice_result: record.slice_result = slice_result

        self._jobs[job_id] = record
        self._save()
        return record

    def get_job(self, job_id: str) -> Optional[JobRecord]:
        return self._jobs.get(job_id)

    def list_jobs(self, limit: int = 50) -> List[JobRecord]:
        sorted_jobs = sorted(self._jobs.values(), key=lambda j: j.created_at, reverse=True)
        return sorted_jobs[:limit]

    def record_feedback(self, feedback: JobFeedback) -> Optional[JobRecord]:
        job = self._jobs.get(feedback.job_id)
        if not job:
            return None
        if not feedback.timestamp:
            feedback.timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        job.feedback = feedback
        self._save()
        return job

    def get_adaptive_insights(self, material: str, printer: str) -> List[str]:
        """Analyze past failure modes and synthesize adaptive printing suggestions."""
        matching_jobs = [
            j for j in self._jobs.values()
            if j.material == material and j.feedback is not None
        ]
        if not matching_jobs:
            return []

        insights: List[str] = []
        failures = [j.feedback.failure_type for j in matching_jobs if j.feedback.outcome == "failed"]
        
        warping_count = failures.count("warping_lifting")
        if warping_count >= 1:
            insights.append(
                f"Historical Notice: {warping_count} previous {material} job(s) suffered corner warping. "
                "Recommendation: Increase brim width to 8-10mm and verify chamber/bed temperature."
            )

        stringing_count = failures.count("stringing")
        if stringing_count >= 1:
            insights.append(
                f"Historical Notice: {stringing_count} previous {material} job(s) exhibited stringing. "
                "Recommendation: Lower nozzle temp by 5°C and increase retraction speed."
            )

        first_layer_count = failures.count("first_layer_failure")
        if first_layer_count >= 1:
            insights.append(
                f"Historical Notice: First-layer adhesion failed in {first_layer_count} past run(s). "
                "Recommendation: Ensure textured PEI bed is wiped with 99% IPA and slow first-layer speed to 20 mm/s."
            )

        return insights


# Global singleton instance
job_store = JobStore()
