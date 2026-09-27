import React, { useEffect, useRef, useState } from "react";
import { fileToBase64, userModelRequest } from "../userModelRequest";
import {
  failedValidationEntries,
  objText,
  requestGuard,
  selectableSurfaceHit,
  visibleModelObjects,
} from "../modelGeometry";
import ModelPreview from "./ModelPreview";
import "./modeling.css";

// JSON base64 expands the binary payload; the backend accepts up to 128 MB of
// source mesh data (the default request envelope is 192 MB).
const DEFAULT_MAX_UPLOAD_BYTES = 128 * 1024 * 1024;

export default function UserModelStudio() {
  const [file, setFile] = useState(null);
  const [scale, setScale] = useState(1);
  const [scene, setScene] = useState(null);
  const [taskId, setTaskId] = useState("");
  const [pin, setPin] = useState(null);
  const [plan, setPlan] = useState(null);
  const [instruction, setInstruction] = useState("");
  const [radius, setRadius] = useState(10);
  const [offset, setOffset] = useState(-1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("Upload an STL, OBJ, PLY, or OFF mesh to begin.");
  const [before, setBefore] = useState(null);
  const [showBefore, setShowBefore] = useState(false);
  const [broad, setBroad] = useState(false);
  const [maxUploadBytes, setMaxUploadBytes] = useState(DEFAULT_MAX_UPLOAD_BYTES);
  const guard = useRef(requestGuard());

  useEffect(() => () => guard.current.invalidate(), []);
  useEffect(() => {
    fetch("/api/user-model/limits")
      .then((response) => (response.ok ? response.json() : null))
      .then((limits) => {
        if (limits?.max_upload_bytes) setMaxUploadBytes(Number(limits.max_upload_bytes));
      })
      .catch(() => {});
  }, []);

  const run = async (action, payload, done) => {
    const id = guard.current.next();
    setBusy(true);
    setError("");
    setStatus(`Running: ${action}…`);
    try {
      const data = await userModelRequest(action, payload);
      if (guard.current.valid(id)) {
        done(data);
        setStatus(`Completed: ${action}.`);
      }
    } catch (exception) {
      if (guard.current.valid(id)) {
        setError(exception.message);
        setStatus("Blocked or failed — no success claimed.");
      }
    } finally {
      if (guard.current.valid(id)) setBusy(false);
    }
  };

  const loadResponse = (data) => {
    setScene(data.scene);
    setTaskId(data.task_id);
    setPin(null);
    setPlan(null);
    setBefore(null);
    setShowBefore(false);
    setBroad(false);
  };

  const upload = async () => {
    if (!file) return;
    if (file.size > maxUploadBytes) {
      setError(`This upload is larger than the ${Math.floor(maxUploadBytes / (1024 * 1024))} MB viewer limit.`);
      return;
    }
    let data;
    try {
      data = await fileToBase64(file);
    } catch (exception) {
      setError(`Could not read upload: ${exception.message}`);
      return;
    }
    run(
      "upload",
      {
        filename: file.name,
        data_base64: data,
        scale_to_mm: Number(scale),
      },
      loadResponse,
    );
  };

  const select = (hit) => {
    const result = selectableSurfaceHit(scene, hit, true);
    setError("");
    setPin(result.hit);
    if (!result.hit) return;
    setPlan(null);
  };

  const selection = pin
    ? {
        type: "surface",
        coordinate_space: "USER_MODEL_COORDINATES_MM_Z_UP",
        object_id: pin.object_id,
        triangle_index: pin.triangle_index,
        barycentric: pin.barycentric,
        radius_mm: Number(radius),
      }
    : null;
  const request =
    scene && pin && instruction.trim()
      ? {
          task_id: taskId,
          revision: scene.revision,
          instruction,
          operation: { type: "surface_offset", distance_mm: Number(offset) },
          selection,
        }
      : null;
  const canComment = Boolean(scene && pin && instruction.trim() && Number(radius) > 0 && !scene.pending);
  const canPlan = Boolean(request && Number(radius) > 0 && !scene.pending);
  const validationFailures = failedValidationEntries(scene?.pending?.validation);
  const modelObjects = visibleModelObjects(scene);

  const exportObj = () => {
    if (!scene) return;
    const url = URL.createObjectURL(new Blob([objText(scene)], { type: "text/plain" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${scene.artifact?.source_filename || "user-model"}-edited.obj`;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const downloadStl = async () => {
    if (!scene?.artifact?.url) return;
    try {
      const token = window.localStorage.getItem("blender_core_token") || "";
      const response = await fetch(scene.artifact.url, {
        headers: token ? { "X-Blender-Core-Token": token } : {},
      });
      if (!response.ok) throw Error(`HTTP ${response.status}`);
      const url = URL.createObjectURL(await response.blob());
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${scene.artifact.source_filename || "user-model"}-edited.stl`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (exception) {
      setError(`Could not download the edited STL: ${exception.message}`);
    }
  };

  return (
    <div className="modeling-studio">
      <h2>User model viewer · Spatial edit</h2>
      <p>
        Upload your mesh, click the exact surface that needs a change, and save
        a revision-bound instruction. The original upload is preserved; edits
        are previews until you accept them.
      </p>
      <section className="build123d-card">
        <h3>Open a user model</h3>
        <label>
          Mesh file
          <input
            type="file"
            accept=".stl,.obj,.ply,.off,model/stl,model/obj,model/ply"
            disabled={busy}
            onChange={(event) => setFile(event.target.files?.[0] || null)}
          />
        </label>
        <label>
          Scale to millimetres
          <input
            type="number"
            min="0.000001"
            step="0.1"
            value={scale}
            disabled={busy}
            onChange={(event) => setScale(event.target.value)}
          />
        </label>
        <p>
          STL/OBJ units are not guaranteed. Use 1 when the file is already in
          millimetres; use a measured multiplier otherwise.
        </p>
        <p>Upload limit: {Math.floor(maxUploadBytes / (1024 * 1024))} MB.</p>
        <button disabled={!file || busy} onClick={upload}>
          Upload and open in viewer
        </button>
        {file && <span> {file.name} · {(file.size / 1024).toFixed(1)} KB</span>}
      </section>
      <p role="status" aria-live="polite">{status}</p>
      {error && <p role="alert" style={{ color: "#fca5a5" }}>{error}</p>}
      {scene && (
        <>
          <p>
            Revision <code>{scene.revision.slice(0, 12)}</code> · User model
            coordinates · millimetres · {modelObjects.length} mesh object · task <code>{taskId}</code>
          </p>
          <p>{scene.persistence}</p>
          <div className="modeling-grid">
            <div>
              <ModelPreview
                scene={scene}
                plan={plan}
                pin={pin}
                before={showBefore ? before : null}
                annotations={scene.annotations}
                backendLabel="Uploaded user model preview"
                onPick={busy || scene.pending ? () => {} : select}
              />
              {pin && (
                <div className="selection-card" aria-label="Selected model region">
                  <strong>Selected region</strong>
                  <span>triangle {pin.triangle_index}</span>
                  <code>{pin.point_mm?.map((value) => Number(value).toFixed(2)).join(", ")} mm</code>
                </div>
              )}
              {before && scene.pending && (
                <label>
                  <input type="checkbox" checked={showBefore} onChange={(event) => setShowBefore(event.target.checked)} /> Show before edit
                </label>
              )}
            </div>
            <div>
              <h3>Spatial instruction</h3>
              <fieldset disabled={busy || !!scene.pending}>
                <p>{pin ? "Surface pinned. Describe the localized change." : "Click a visible surface first."}</p>
                <label>
                  Requested change
                  <textarea
                    value={instruction}
                    onChange={(event) => { setInstruction(event.target.value); setPlan(null); }}
                    placeholder="Example: make this wall 2 mm thicker"
                  />
                </label>
                <label>
                  Region radius (mm)
                  <input type="number" min="0.001" step="1" value={radius} onChange={(event) => { setRadius(event.target.value); setPlan(null); }} />
                </label>
                <button disabled={!canComment} onClick={() => run("comment", { task_id: taskId, revision: scene.revision, instruction, selection }, (data) => { setScene(data.scene); setPin({ ...data.annotation.selection }); })}>
                  Save spatial comment
                </button>
                <hr />
                <h3>Measured edit preview</h3>
                <label>
                  Surface offset (mm)
                  <input type="number" step="0.1" value={offset} onChange={(event) => { setOffset(event.target.value); setPlan(null); }} />
                </label>
                <button disabled={!canPlan} onClick={() => run("plan", request, setPlan)}>
                  Preview spatial edit
                </button>
              </fieldset>
              {plan && !scene.pending && (
                <section>
                  <p>{plan.affected_vertices.length} vertices affected · {plan.protected_vertices.length} protected</p>
                  {plan.assumptions.map((assumption) => <p key={assumption}>{assumption}</p>)}
                  {plan.broad_change && (
                    <label>
                      <input type="checkbox" checked={broad} onChange={(event) => setBroad(event.target.checked)} /> I confirm this broad edit
                    </label>
                  )}
                  <button disabled={busy || (plan.broad_change && !broad)} onClick={() => run("apply", { task_id: taskId, revision: scene.revision, plan_id: plan.plan_id, confirm: true, confirm_broad: broad }, (data) => { setBefore(scene); setScene(data.scene); setPlan(null); setPin(null); })}>
                    Apply reversible preview
                  </button>
                </section>
              )}
              {scene.pending && (
                <section>
                  <h3>Review edit</h3>
                  <p>{scene.pending.status}</p>
                  <pre style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(scene.pending.validation, null, 2)}</pre>
                  {validationFailures.length > 0 && <p role="alert" style={{ color: "#fca5a5" }}>Cannot accept: {validationFailures.map(([key]) => key).join(", ")}</p>}
                  <button disabled={busy || validationFailures.length > 0} onClick={() => run("accept", { task_id: taskId, revision: scene.revision }, loadResponse)}>Accept edit</button>
                  <button disabled={busy} onClick={() => run("undo", { task_id: taskId, revision: scene.revision }, loadResponse)}>Undo preview</button>
                </section>
              )}
              <button disabled={!scene || busy || !!scene.pending} onClick={exportObj}>Export current model (.obj)</button>
              {scene.artifact?.url && (
                <button className="build123d-download" disabled={busy} onClick={downloadStl}>
                  Download current STL
                </button>
              )}
            </div>
          </div>
          <h3>Saved spatial comments</h3>
          {!scene.annotations.length && <p>No spatial comments saved yet.</p>}
          {scene.annotations.map((annotation, index) => (
            <div key={annotation.id} className="build123d-comment">
              <strong>#{index + 1}</strong> {annotation.instruction} · triangle {annotation.selection.triangle_index} · {annotation.revision === scene.revision ? "current" : "stale"}
            </div>
          ))}
        </>
      )}
    </div>
  );
}
