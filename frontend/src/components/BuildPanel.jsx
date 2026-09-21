import React, { useState } from "react";
export default function BuildPanel({ scene, busy, run, onBuilt }) {
  const [description, setDescription] = useState(""),
    [technique, setTechnique] = useState("auto"),
    [dimensions, setDimensions] = useState([20, 20, 30]);
  const [reference, setReference] = useState(null),
    [plan, setPlan] = useState(null),
    [approved, setApproved] = useState(false),
    [fileError, setFileError] = useState("");
  const invalidate = () => {
    setPlan(null);
    setApproved(false);
  };
  const file = async (e) => {
    invalidate();
    setFileError("");
    setReference(null);
    const file = e.target.files[0];
    if (!file) return;
    if (file.size > 300000) {
      setFileError("Use a PNG smaller than 300 KB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setReference(reader.result);
    reader.onerror = () => setFileError("Could not read the reference");
    reader.readAsDataURL(file);
  };
  return (
    <section
      style={{
        padding: 16,
        border: "1px solid #334155",
        borderRadius: 8,
        marginBottom: 16,
      }}
    >
      <h3>Reference / request → Plan → Build → Render → Compare → Review</h3>
      <p>
        Local, measured construction. The local planner recognizes simple
        primitive descriptions and asks for clarification when ambiguous.
        Explicit technique selection is also available. Transparent front
        silhouettes support solid rotational reconstruction. General photo
        understanding and arbitrary text-to-model generation are unavailable.
      </p>
      <fieldset disabled={busy || !!scene.pending}>
        <label>
          Intended shape and important features
          <textarea
            value={description}
            onChange={(e) => {
              setDescription(e.target.value);
              invalidate();
            }}
          />
        </label>
        <label>
          Supported technique
          <select
            value={technique}
            onChange={(e) => {
              setTechnique(e.target.value);
              invalidate();
            }}
          >
            <option value="auto">Choose from my description</option>
            <option value="box">Box primitive</option>
            <option value="sphere">Sphere / ellipsoid</option>
            <option value="cylinder">Cylinder</option>
            <option value="reference_revolve">
              Revolve a front silhouette
            </option>
          </select>
        </label>
        {["X width / diameter", "Y depth / diameter", "Z height"].map(
          (label, i) => (
            <label key={label}>
              {label} (mm)
              <input
                type="number"
                min="0.001"
                value={dimensions[i]}
                onChange={(e) => {
                  setDimensions((d) =>
                    d.map((v, j) => (j === i ? Number(e.target.value) : v)),
                  );
                  invalidate();
                }}
              />
            </label>
          ),
        )}
        {technique === "reference_revolve" && (
          <>
            <label>
              Transparent PNG, front view (local processing)
              <input type="file" accept="image/png" onChange={file} />
            </label>
            {fileError && <p role="alert">{fileError}</p>}
            {reference && (
              <img
                src={reference}
                alt="Reference silhouette"
                style={{ maxWidth: 180, maxHeight: 180, background: "#64748b" }}
              />
            )}
            <p>
              Use a solid contiguous silhouette with a transparent background.
              The inferred solid is rotationally symmetric; it cannot recover
              hidden cavities or attachments.
            </p>
          </>
        )}
        <button
          disabled={
            !description.trim() ||
            (technique === "reference_revolve" && !reference)
          }
          onClick={() =>
            run(
              "build_plan",
              {
                description,
                technique,
                dimensions_mm: dimensions,
                reference: technique === "reference_revolve" ? reference : null,
                tolerance_mm: 0.1,
                max_iterations: 3,
                max_seconds: 20,
              },
              setPlan,
            )
          }
        >
          Create modeling plan
        </button>
        {plan?.status === "blocked" && (
          <div role="alert">
            {plan.questions.map((q) => (
              <p key={q}>{q}</p>
            ))}
          </div>
        )}
        {plan?.status === "planned" && (
          <>
            <p>Chosen technique: {plan.technique}</p>
            <ol>
              {plan.steps.map((x) => (
                <li key={x}>{x}</li>
              ))}
            </ol>
            {plan.assumptions.map((x) => (
              <p key={x}>{x}</p>
            ))}
            <p>
              Limits: {plan.limits.max_iterations} attempts;{" "}
              {plan.limits.max_seconds}s checked between builds and renders. An
              active Blender render cannot be interrupted by this workflow.
            </p>
            <label>
              <input
                type="checkbox"
                checked={approved}
                onChange={(e) => setApproved(e.target.checked)}
              />{" "}
              I reviewed the dimensions and hidden-geometry assumptions.
            </label>
            <button
              disabled={!approved}
              onClick={() =>
                run(
                  "build",
                  { revision: scene.revision, plan, confirm_assumptions: true },
                  (data) => {
                    onBuilt(data);
                    setPlan(null);
                    setApproved(false);
                  },
                )
              }
            >
              Build & validate in Blender
            </button>
          </>
        )}
      </fieldset>
    </section>
  );
}
