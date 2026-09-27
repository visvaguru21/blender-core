import React, { useState } from "react";
import { build123dRequest } from "../build123dRequest";
import {
  selectableSurfaceHit,
  visibleModelObjects,
} from "../modelGeometry";
import ModelPreview from "./ModelPreview";
import "./modeling.css";

const initialDimensions = [20, 20, 30];

export default function Build123dStudio() {
  const [scene, setScene] = useState(null);
  const [taskId, setTaskId] = useState("");
  const [technique, setTechnique] = useState("box");
  const [dimensions, setDimensions] = useState(initialDimensions);
  const [description, setDescription] = useState("Dimensioned build123d part");
  const [pin, setPin] = useState(null);
  const [instruction, setInstruction] = useState("");
  const [radius, setRadius] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("Define a part to start the build123d viewer.");

  const run = async (action, payload, done) => {
    setBusy(true);
    setError("");
    setStatus(`Running build123d ${action}…`);
    try {
      const data = await build123dRequest(action, payload);
      done(data);
      setStatus(`Completed build123d ${action}.`);
    } catch (exception) {
      setError(exception.message);
      setStatus("Blocked or failed — no geometry change claimed.");
    } finally {
      setBusy(false);
    }
  };

  const build = () =>
    run(
      "build",
      {
        technique,
        dimensions_mm: dimensions.map(Number),
        description,
        name: description || "build123d model",
      },
      (data) => {
        setScene(data.scene);
        setTaskId(data.task_id);
        setPin(null);
        setInstruction("");
      },
    );

  const select = (hit) => {
    const result = selectableSurfaceHit(scene, hit, false);
    setError(result.message);
    setPin(result.hit);
  };

  const comment = () => {
    if (!scene || !pin || !instruction.trim()) return;
    run(
      "comment",
      {
        task_id: taskId,
        revision: scene.revision,
        instruction,
        selection: {
          type: "surface",
          coordinate_space: "BUILD123D_WORLD_MM_Z_UP",
          object_id: pin.object_id,
          triangle_index: pin.triangle_index,
          barycentric: pin.barycentric,
          radius_mm: Number(radius),
        },
      },
      (data) => {
        setScene(data.scene);
        setPin({ ...data.annotation.selection });
      },
    );
  };

  const modelObjects = visibleModelObjects(scene);
  return (
    <div className="modeling-studio">
      <h2>CAD viewer · build123d · Comment & regenerate later</h2>
      <p>
        This is the Blender-independent CAD path. build123d creates a
        dimensioned solid, then the portal lets you point at a surface and save
        a revision-bound comment for the next parametric edit.
      </p>
      <section className="build123d-card">
        <h3>Generate a parametric solid</h3>
        <label>
          Part description
          <textarea
            value={description}
            disabled={busy}
            onChange={(event) => setDescription(event.target.value)}
          />
        </label>
        <label>
          Technique
          <select
            value={technique}
            disabled={busy}
            onChange={(event) => setTechnique(event.target.value)}
          >
            <option value="box">Box</option>
            <option value="cylinder">Cylinder</option>
            <option value="sphere">Sphere</option>
          </select>
        </label>
        {[
          "X / diameter (mm)",
          "Y / diameter (mm)",
          "Z / height (mm)",
        ].map((label, index) => (
          <label key={label}>
            {label}
            <input
              type="number"
              min="0.001"
              step="0.1"
              value={dimensions[index]}
              disabled={busy}
              onChange={(event) =>
                setDimensions((current) =>
                  current.map((value, item) =>
                    item === index ? Number(event.target.value) : value,
                  ),
                )
              }
            />
          </label>
        ))}
        <button disabled={busy || !description.trim()} onClick={build}>
          Generate build123d artifact
        </button>
      </section>
      <p role="status" aria-live="polite">{status}</p>
      {error && <p role="alert" style={{ color: "#fca5a5" }}>{error}</p>}
      {scene && (
        <>
          <p>
            Revision <code>{scene.revision.slice(0, 12)}</code> · build123d ·
            world millimetres · {modelObjects.length} model object
          </p>
          <div className="modeling-grid">
            <div>
              <ModelPreview
                scene={scene}
                pin={pin}
                annotations={scene.annotations}
                backendLabel="Actual build123d geometry"
                onPick={busy ? () => {} : select}
              />
              {scene.artifact && (
                <a
                  className="build123d-download"
                  href={scene.artifact.url}
                  download
                >
                  Download evaluated STL
                </a>
              )}
            </div>
            <div>
              <h3>Comment on selected region</h3>
              <p>
                {pin
                  ? `Pinned triangle ${pin.triangle_index}`
                  : "Click a surface in the viewer first."}
              </p>
              <label>
                Requested parametric change
                <textarea
                  value={instruction}
                  disabled={busy || !pin}
                  placeholder="Make this wall 2 mm thicker; preserve the hole pattern"
                  onChange={(event) => setInstruction(event.target.value)}
                />
              </label>
              <label>
                Comment radius (mm)
                <input
                  type="number"
                  min="0.001"
                  step="0.1"
                  value={radius}
                  disabled={busy || !pin}
                  onChange={(event) => setRadius(Number(event.target.value))}
                />
              </label>
              <button
                disabled={busy || !pin || !instruction.trim() || radius <= 0}
                onClick={comment}
              >
                Save spatial comment
              </button>
              <p>
                Comments are stored with the artifact manifest. A future
                regeneration should map this region to a named build123d
                feature or dimension before changing the model.
              </p>
            </div>
          </div>
          <h3>Saved comments</h3>
          {!scene.annotations.length && <p>No comments saved for this artifact.</p>}
          {scene.annotations.map((annotation, index) => (
            <div key={annotation.id} className="build123d-comment">
              <strong>#{index + 1}</strong> {annotation.instruction} · {annotation.target.object_name}
            </div>
          ))}
        </>
      )}
    </div>
  );
}
