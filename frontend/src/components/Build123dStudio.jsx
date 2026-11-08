import React, { useState } from "react";
import { build123dRequest } from "../build123dRequest";
import {
  selectableSurfaceHit,
  visibleModelObjects,
} from "../modelGeometry";
import ModelPreview from "./ModelPreview";
import "./modeling.css";

import firstPart from "../../../examples/first-part.json";

const initialDimensions = [20, 20, 30];

export default function Build123dStudio({ guidedExample = false }) {
  const [scene, setScene] = useState(null);
  const [builtParameters, setBuiltParameters] = useState(null);
  const [taskId, setTaskId] = useState("");
  const [technique, setTechnique] = useState("box");
  const [dimensions, setDimensions] = useState(guidedExample ? firstPart.dimensions_mm : initialDimensions);
  const [description, setDescription] = useState(guidedExample ? firstPart.description : "My part");
  const [pin, setPin] = useState(null);
  const [instruction, setInstruction] = useState("");
  const [radius, setRadius] = useState(5);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("Choose a shape and dimensions, then generate your part.");

  const run = async (action, payload, done) => {
    setBusy(true);
    setError("");
    setStatus(action === "build" ? "Creating your part…" : "Saving your comment…");
    try {
      const data = await build123dRequest(action, payload);
      done(data);
      setStatus(action === "build" ? "Your part is ready. Inspect it below, then download the STL." : "Comment saved.");
    } catch (exception) {
      setError(exception.message);
      setStatus("Blocked or failed — no geometry change claimed.");
    } finally {
      setBusy(false);
    }
  };

  const fields = technique === "box"
    ? [{ label: "Width (X, mm)", index: 0 }, { label: "Depth (Y, mm)", index: 1 }, { label: "Height (Z, mm)", index: 2 }]
    : technique === "cylinder"
      ? [{ label: "Diameter (mm)", index: 0 }, { label: "Height (mm)", index: 2 }]
      : [{ label: "Diameter (mm)", index: 0 }];
  const invalid = (value) => value === "" || !Number.isFinite(Number(value)) || Number(value) <= 0 || Number(value) > 1_000_000;
  const hasInvalidDimensions = fields.some(({ index }) => invalid(dimensions[index]));
  const shapeDimensions = technique === "box" ? dimensions.map(Number)
    : technique === "cylinder" ? [Number(dimensions[0]), Number(dimensions[0]), Number(dimensions[2])]
    : [Number(dimensions[0]), Number(dimensions[0]), Number(dimensions[0])];
  const parameters = JSON.stringify({ technique, dimensions: shapeDimensions, description });
  const previewOutdated = scene && builtParameters !== parameters;

  const build = () => {
    if (busy || hasInvalidDimensions || !description.trim() || description.trim().length > 2000) return;
    run(
      "build",
      {
        technique,
        dimensions_mm: shapeDimensions,
        description,
        name: description || "build123d model",
      },
      (data) => {
        setScene(data.scene);
        setBuiltParameters(parameters);
        setTaskId(data.task_id);
        setPin(null);
        setInstruction("");
      },
    );
  };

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
      <h2>Create a part</h2>
      <p>Choose a box, cylinder, or sphere and set its dimensions in millimetres. No open Blender scene is needed. The description names your part; it does not generate arbitrary shapes.</p>
      {guidedExample && <section className="first-part-guide" aria-label="Beginner walkthrough">
        <h3>Your first part: a 40 × 30 × 10 mm block</h3>
        <ol>
          <li>For this example, choose Box and set the width to 40, depth to 30, and height to 10 mm.</li>
          <li>Choose <strong>Generate part</strong> and inspect the model that appears.</li>
          <li>Choose <strong>Download STL</strong>. Open it in your slicer using millimetres and check that it measures 40 × 30 × 10 mm.</li>
        </ol>
        <p>You can finish this walkthrough without a printer. Exporting a model does not verify a physical print.</p>
      </section>}
      <section className="build123d-card">
        <h3>Shape and size</h3>
        <label>
          Part description
          <textarea
            value={description}
            disabled={busy}
            onChange={(event) => setDescription(event.target.value)}
          />
        </label>
        <label>
          Shape
          <select
            aria-label="Shape"
            value={technique}
            disabled={busy}
            onChange={(event) => setTechnique(event.target.value)}
          >
            <option value="box">Box</option>
            <option value="cylinder">Cylinder</option>
            <option value="sphere">Sphere</option>
          </select>
        </label>
        {fields.map(({ label, index }) => {
          const isInvalid = invalid(dimensions[index]);
          const errorId = `dimension-error-${index}`;
          return (
            <label key={label}>
              {label}
              <input
                type="number"
                aria-label={label}
                min="0.000001"
                max="1000000"
                step="any"
                value={dimensions[index]}
                disabled={busy}
                aria-invalid={isInvalid}
                aria-describedby={isInvalid ? errorId : undefined}
                onChange={(event) => {
                  const value = event.target.value;
                  setDimensions((current) => current.map((item, position) => position === index ? value : item));
                }}
              />
              {isInvalid && <span id={errorId} style={{ color: "#fca5a5" }}>Enter a number greater than 0 and no more than 1,000,000 mm.</span>}
            </label>
          );
        })}
        {description.trim().length > 2000 && <p role="alert">Part description must be at most 2,000 characters.</p>}
        <button disabled={busy || !description.trim() || description.trim().length > 2000 || hasInvalidDimensions} onClick={build}>
          Generate part
        </button>
      </section>
      <p role="status" aria-live="polite">{status}</p>
      {error && <p role="alert" style={{ color: "#fca5a5" }}>{error}</p>}
      {scene && (
        <>
          {previewOutdated && <p role="status">The preview and download show the last generated part, not the current settings. Generate again to update them.</p>}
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
              {scene.artifact?.topology_status === "REVIEW" && <p role="alert" style={{ color: "#fca5a5" }}>The exported mesh needs review: it is not watertight. Inspect or repair it before using it for printing.</p>}
              {scene.artifact && (
                <a
                  className="build123d-download"
                  href={scene.artifact.url}
                  download
                >
                  Download STL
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
