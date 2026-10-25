"""Real local slice evidence; failures and missing values never become zero savings."""

import json
import math
from pathlib import Path
import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET

from .analysis import digest, file_hash


def validate_profiles(profiles, spec):
    if set(profiles) != {"machine", "process", "filament"}:
        raise ValueError("Supply machine, process and filament profiles")
    machine, process, filament = (profiles[k] for k in ("machine", "process", "filament"))
    if machine.get("printer_model") != spec["printer"]["name"]:
        raise ValueError("Slicer machine does not match the job printer")
    if not machine.get("nozzle_diameter") or any(abs(float(n) - spec["printer"]["nozzle_mm"]) > 1e-6 for n in machine["nozzle_diameter"]):
        raise ValueError("Slicer nozzle does not match the job")
    if not filament.get("filament_type") or any(m != spec["printer"]["material"] for m in filament["filament_type"]):
        raise ValueError("Slicer filament does not match the job material")
    if str(process.get("enable_support")) != "1":
        raise ValueError("Support search requires enable_support=1 under controlled identical profiles")


def _settings_gate(archive, profiles):
    name = "Metadata/project_settings.config"
    if name not in archive.namelist():
        return "BLOCKED", {}
    effective = json.loads(archive.read(name))
    checks = {}
    for kind, fields in {"machine": ("printer_model", "nozzle_diameter"),
                         "process": ("layer_height", "wall_loops", "sparse_infill_density", "enable_support", "support_type", "brim_type", "brim_width", "curr_bed_type"),
                         "filament": ("filament_type", "filament_density")}.items():
        for key in fields:
            if key in profiles[kind]:
                checks[key] = dict(requested=profiles[kind][key], effective=effective.get(key),
                                   matches=profiles[kind][key] == effective.get(key))
    return ("PASS" if checks and all(c["matches"] for c in checks.values()) else "FAIL"), checks


def parse_header(text):
    time = re.search(r";\s*total estimated time\s*[:=]\s*([^;\r\n]+)", text, re.I)
    weight = re.search(r";\s*total filament weight \[g\]\s*[:=]\s*([^;\r\n]+)", text, re.I)
    seconds = None
    grams = None
    if time:
        terms = re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", time[1])
        if terms:
            seconds = sum(float(n) * {"d": 86400, "h": 3600, "m": 60, "s": 1}[unit] for n, unit in terms)
    if weight:
        try:
            grams = sum(float(v.strip()) for v in weight[1].split(","))
        except ValueError:
            pass
    return dict(time_s=seconds, filament_g=grams, support_g=None)


def slice_stl(stl, out, profiles, executable, timeout=240):
    """Slice explicitly oriented models together; sum every generated plate's overhead."""
    models = [Path(p).resolve() for p in stl] if isinstance(stl, (list, tuple)) else [Path(stl).resolve()]
    if not models or len(models) > 64:
        raise ValueError("Provide 1–64 oriented models per slice job")
    out, executable = Path(out).resolve(), Path(executable).resolve()
    out.mkdir(parents=True, exist_ok=False)
    hashes = {str(p): file_hash(p) for p in models}
    record = dict(status="BLOCKED", evidence_kind="SLICER_ESTIMATE", input_sha256=digest(list(hashes.values())),
                  input_paths=list(hashes), input_hashes=hashes, time_s=None, filament_g=None, support_g=None,
                  slicer_sha256=file_hash(executable), profiles={}, profile_paths={}, gcode=[])
    paths = {}
    if set(profiles) != {"machine", "process", "filament"}:
        raise ValueError("Supply full machine, process and filament JSON profiles")
    for name, value in profiles.items():
        if not isinstance(value, dict) or value.get("inherits"):
            raise ValueError("Profiles must be resolved JSON objects without unresolved inherits")
        data = json.dumps(value, sort_keys=True, allow_nan=False).encode()
        path = out / (name + ".json")
        path.write_bytes(data)
        paths[name] = path
        record["profiles"][name] = file_hash(path)
        record["profile_paths"][name] = str(path)
    record["profile_fingerprint"] = digest(record["profiles"])
    sliced = out / "sliced.3mf"
    command = [str(executable), "--datadir", str(out / "slicer-state"),
               "--load-settings", f"{paths['machine']};{paths['process']}",
               "--load-filaments", str(paths["filament"]),
               "--orient", "0", "--arrange", "1", "--ensure-on-bed", "--slice", "0",
               "--export-3mf", str(sliced), *map(str, models)]
    record["command"] = command
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        (out / "stdout.log").write_text(result.stdout)
        (out / "stderr.log").write_text(result.stderr)
        record["exit_code"] = result.returncode
        if result.returncode == 0 and sliced.is_file() and zipfile.is_zipfile(sliced):
            with zipfile.ZipFile(sliced) as archive:
                record["settings_gate"], record["effective_settings"] = _settings_gate(archive, profiles)
                model_settings = ET.fromstring(archive.read("Metadata/model_settings.config")) if "Metadata/model_settings.config" in archive.namelist() else None
                record["model_count_gate"] = "PASS" if model_settings is not None and len(model_settings.findall("object")) == len(models) else "BLOCKED"
                toolpaths = [entry for entry in archive.infolist() if entry.filename.endswith(".gcode")]
                if toolpaths:
                    measurements = []
                    for entry in toolpaths:
                        with archive.open(entry) as stream:
                            header = stream.read(128 * 1024).decode("utf-8", "replace")
                        measurements.append(dict(plate=entry.filename, **parse_header(header)))
                    record["plate_metrics"] = measurements
                    record["gcode"] = [entry.filename for entry in toolpaths]
                    valid = all(all(isinstance(m[k], (float, int)) and math.isfinite(m[k]) and m[k] > 0 for k in ("time_s", "filament_g")) for m in measurements)
                    if valid:
                        record["time_s"] = sum(m["time_s"] for m in measurements)
                        record["filament_g"] = sum(m["filament_g"] for m in measurements)
                    unchanged = all(file_hash(p) == h for p, h in hashes.items())
                    if record["settings_gate"] == "PASS" and record["model_count_gate"] == "PASS" and unchanged and valid:
                        record["status"] = "PASS"
            record["sliced_3mf"] = str(sliced)
            record["sliced_sha256"] = file_hash(sliced)
    except subprocess.TimeoutExpired:
        record["reason"] = "Local slicer timed out"
    record.setdefault("reason", "Real toolpaths and positive total time/mass required; support-only mass unavailable")
    record["evidence_path"] = str(out / "slice_evidence.json")
    (out / "slice_evidence.json").write_text(json.dumps(record, indent=2))
    return record


def compare(baselines, candidates, objective):
    """Compare all separate parts against the best measured whole-model orientation."""
    records = baselines + candidates
    if not baselines or not candidates or any(r.get("status") != "PASS" or r.get("evidence_kind") != "SLICER_ESTIMATE" for r in records):
        return dict(status="BLOCKED", reason="Every baseline orientation and every candidate part needs real slice evidence")
    if len({r.get("profile_fingerprint") for r in records}) != 1 or len({r.get("slicer_sha256") for r in records}) != 1:
        return dict(status="BLOCKED", reason="Slicer/profile mismatch")
    if any(not r.get("profile_fingerprint") or not r.get("slicer_sha256") or not r.get("input_sha256") or not r.get("gcode") for r in records):
        return dict(status="BLOCKED", reason="Missing slice provenance")
    if any(any(not isinstance(r.get(k), (float, int)) or not math.isfinite(r[k]) or r[k] <= 0 for k in ("time_s", "filament_g")) for r in records):
        return dict(status="BLOCKED", reason="Nonpositive or missing metrics")
    totals = {k: sum(r[k] for r in candidates) for k in ("time_s", "filament_g")}
    comparisons = []
    for baseline in baselines:
        savings = {k: 100 * (baseline[k] - totals[k]) / baseline[k] for k in totals}
        useful = (savings["time_s"] >= objective["min_time_savings_percent"] or savings["filament_g"] >= objective["min_filament_savings_percent"])
        acceptable = (savings["time_s"] >= -objective["max_time_regression_percent"] and savings["filament_g"] >= -objective["max_filament_regression_percent"])
        comparisons.append(dict(baseline_sha256=baseline["input_sha256"], savings_percent=savings, improves=useful and acceptable))
    # Must improve against every tested whole-model alternative, not a weak orientation.
    return dict(status="PASS", recommend_split=all(c["improves"] for c in comparisons),
                candidate_totals=totals, comparisons=comparisons, evidence_kind="SLICER_ESTIMATE",
                support_savings_gate="BLOCKED", assembly_time_included=False,
                note="Parts of the same color share an arranged slice job; all plate startup times are included. Review assembly effort and seams.")


def slice_parts(parts, out, profiles, executable):
    """Avoid per-pin plate overhead while keeping distinct color jobs separate."""
    groups = {}
    for part in parts:
        groups.setdefault(part["color"].upper(), []).append(part["print_path"])
    return [slice_stl(paths, Path(out) / f"color_{i}", profiles, executable) for i, paths in enumerate(groups.values())]
