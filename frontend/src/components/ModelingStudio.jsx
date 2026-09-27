import React, { useEffect, useRef, useState } from "react";
import { modelingRequest } from "../modelingRequest";
import {
  editableModelObjects,
  failedValidationEntries,
  objText,
  requestGuard,
  selectableSurfaceHit,
  visibleModelObjects,
} from "../modelGeometry";
import "./modeling.css";
import BuildPanel from "./BuildPanel";
import ModelPreview from "./ModelPreview";

export default function ModelingStudio() {
  const [scene, setScene] = useState(null),
    [pin, setPin] = useState(null),
    [plan, setPlan] = useState(null);
  const [instruction, setInstruction] = useState(""),
    [radius, setRadius] = useState(10),
    [offset, setOffset] = useState(-1);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [status, setStatus] = useState(
      "Connect to Blender to load its actual geometry.",
    );
  const [before, setBefore] = useState(null),
    [showBefore, setShowBefore] = useState(false),
    [broad, setBroad] = useState(false);
  const [target, setTarget] = useState(""),
    [guides, setGuides] = useState([]),
    [markerId, setMarkerId] = useState(""),
    [markerKind, setMarkerKind] = useState("box"),
    [selectionMessage, setSelectionMessage] = useState("");
  const guard = useRef(requestGuard());
  useEffect(() => () => guard.current.invalidate(), []);
  const run = async (action, payload, done) => {
    const id = guard.current.next();
    setBusy(true);
    setError("");
    setStatus(`Running: ${action}`);
    try {
      const data = await modelingRequest(action, payload);
      if (guard.current.valid(id)) {
        done(data);
        setStatus(`Completed: ${action}`);
      }
    } catch (e) {
      if (guard.current.valid(id)) {
        setError(e.message);
        setStatus(
          "Blocked or failed — no success claimed. Refresh after a timeout before retrying a mutation.",
        );
      }
    } finally {
      if (guard.current.valid(id)) setBusy(false);
    }
  };
  const invalidate = () => {
    setPlan(null);
    setBroad(false);
  };
  const load = (data) => {
    setScene(data);
    setPin(null);
    invalidate();
    setShowBefore(false);
    setGuides([]);
    setTarget("");
    setMarkerId("");
    setSelectionMessage("");
  };
  const request = () => ({
    revision: scene.revision,
    instruction,
    protected_objects: [],
    operation: { type: "surface_offset", distance_mm: Number(offset) },
    selection: {
      type: guides.length ? "markers" : "surface",
      coordinate_space: "BLENDER_WORLD_MM_Z_UP",
      object_id: guides.length ? target : pin?.object_id,
      triangle_index: pin?.triangle_index,
      barycentric: pin?.barycentric,
      radius_mm: Number(radius),
      marker_ids: guides,
      protected_vertices: [],
    },
  });
  const commentRequest = () => ({
    revision: scene.revision,
    instruction,
    selection: {
      type: "surface",
      coordinate_space: "BLENDER_WORLD_MM_Z_UP",
      object_id: pin?.object_id,
      triangle_index: pin?.triangle_index,
      barycentric: pin?.barycentric,
      radius_mm: Number(radius),
    },
  });
  const select = (hit) => {
    const result = selectableSurfaceHit(scene, hit, false);
    setSelectionMessage(result.message);
    setPin(result.hit);
    if (!result.hit) {
      invalidate();
      return;
    }
    setGuides([]);
    invalidate();
  };
  const modelObjects = visibleModelObjects(scene);
  const editableObjects = editableModelObjects(scene);
  const targetEditable = editableObjects.some((o) => o.id === target);
  const activePinEditable =
    pin && editableObjects.some((o) => o.id === pin.object_id);
  const canComment =
    scene && !scene.pending && pin && instruction.trim() && Number(radius) > 0;
  const canPlan =
    scene &&
    !scene.pending &&
    ((activePinEditable && !guides.length) ||
      (guides.length && targetEditable)) &&
    instruction.trim();
  const markerSelected = scene?.objects.some(
    (o) => o.id === markerId && !o.marker,
  );
  const validationFailures = failedValidationEntries(
    scene?.pending?.validation,
  );
  const download = (data) => {
    const url = URL.createObjectURL(
      new Blob([objText(data)], { type: "text/plain" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = `blender-${data.revision.slice(0, 12)}-mm.obj`;
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="modeling-studio">
      <h2>3D model viewer · Comment · Review · Edit</h2>
      <p>
        Orbit the actual Blender geometry, pin the exact surface that needs
        attention, and attach a comment. The AI receives the object, triangle,
        world-space point, influence radius, and model revision—so it can
        propose a localized change instead of guessing.
      </p>
      <button disabled={busy} onClick={() => run("snapshot", {}, load)}>
        Connect / refresh Blender model
      </button>
      <p role="status" aria-live="polite">
        {status}
      </p>
      {error && (
        <p role="alert" style={{ color: "#fca5a5" }}>
          {error}
        </p>
      )}
      {!scene && (
        <p>
          Open your model in Blender and start the configured bridge. Enter the
          dashboard token below, then connect. This view never substitutes
          sample geometry.
        </p>
      )}
      {scene && (
        <>
          <p>
            Revision <code>{scene.revision.slice(0, 12)}</code> · World
            millimetres · Z up · {modelObjects.length} model objects
          </p>
          <p>{scene.persistence}</p>
          <BuildPanel
            scene={scene}
            busy={busy}
            run={run}
            onBuilt={(data) => {
              setBefore(scene);
              setScene(data.scene);
              setPlan(null);
              setPin(null);
            }}
          />
          <div className="modeling-grid">
            <div>
              {!modelObjects.length ? (
                <p>
                  No mesh geometry in this scene. Create or open a model in
                  Blender and refresh.
                </p>
              ) : (
                <ModelPreview
                  scene={scene}
                  plan={plan || scene.pending?.plan}
                  pin={pin}
                  before={showBefore ? before : null}
                  annotations={scene.annotations}
                  onPick={busy || scene.pending ? () => {} : select}
                />
              )}
              {pin && (
                <div
                  className="selection-card"
                  aria-label="Selected model region"
                >
                  <strong>Selected region</strong>
                  <span>
                    {scene.objects.find((o) => o.id === pin.object_id)?.name} ·
                    triangle {pin.triangle_index}
                  </span>
                  <code>
                    {pin.point_mm
                      ?.map((value) => Number(value).toFixed(2))
                      .join(", ")} {" "}
                    mm
                  </code>
                </div>
              )}
              {selectionMessage && (
                <p role="alert" style={{ color: "#fbbf24" }}>
                  {selectionMessage}
                </p>
              )}
              {before && scene.pending && (
                <label>
                  <input
                    type="checkbox"
                    checked={showBefore}
                    onChange={(e) => setShowBefore(e.target.checked)}
                  />{" "}
                  Show before edit (same camera)
                </label>
              )}
              <h3>Objects and accessible surface selection</h3>
              {modelObjects.map((o) => (
                <div key={o.id}>
                  <strong>{o.name}</strong> —{" "}
                  {o.editable
                    ? "editable"
                    : "preview only: modifiers, shape keys or shared data"}{" "}
                  <button
                    disabled={busy || !!scene.pending}
                    onClick={() =>
                      select({
                        object_id: o.id,
                        triangle_index: 0,
                        barycentric: [1 / 3, 1 / 3, 1 / 3],
                        point_mm: [0, 1, 2].map((a) =>
                          o.triangles[0].reduce(
                            (s, i) => s + o.vertices[i][a] / 3,
                            0,
                          ),
                        ),
                      })
                    }
                  >
                    Pin first triangle
                  </button>
                </div>
              ))}
              {pin && (
                <label>
                  Surface triangle index{" "}
                  <input
                    type="number"
                    min="0"
                    max={
                      scene.objects.find((o) => o.id === pin.object_id)
                        .triangles.length - 1
                    }
                    value={pin.triangle_index}
                    disabled={busy || !!scene.pending || !activePinEditable}
                    onChange={(e) => {
                      const obj = scene.objects.find(
                          (o) => o.id === pin.object_id,
                        ),
                        i = Number(e.target.value);
                      if (obj.triangles[i])
                        select({
                          object_id: obj.id,
                          triangle_index: i,
                          barycentric: [1 / 3, 1 / 3, 1 / 3],
                          point_mm: [0, 1, 2].map((a) =>
                            obj.triangles[i].reduce(
                              (s, j) => s + obj.vertices[j][a] / 3,
                              0,
                            ),
                          ),
                        });
                    }}
                  />
                </label>
              )}
            </div>
            <div>
              <h3>Comment on this region</h3>
              <fieldset disabled={busy || !!scene.pending}>
                <p>
                  {pin
                    ? `Pinned object: ${scene.objects.find((o) => o.id === pin.object_id)?.name}`
                    : "Pin a surface or select registered guides below."}
                </p>
                <label>
                  Requested change
                  <textarea
                    value={instruction}
                    onChange={(e) => {
                      setInstruction(e.target.value);
                      invalidate();
                    }}
                    placeholder="Example: widen this opening by 2 mm, but keep the outer wall unchanged"
                  />
                </label>
                <label>
                  Commented region radius (mm)
                  <input
                    type="number"
                    min="0.001"
                    step="1"
                    value={radius}
                    onChange={(e) => {
                      setRadius(e.target.value);
                      invalidate();
                    }}
                  />
                </label>
                <button
                  disabled={!canComment}
                  onClick={() =>
                    run("comment", commentRequest(), (data) => {
                      setScene((current) => ({
                        ...current,
                        annotations: [...current.annotations, data.annotation],
                      }));
                      setPin({
                        ...data.annotation.selection,
                        point_mm: data.annotation.selection.point_mm,
                      });
                      setPlan(null);
                    })
                  }
                >
                  Save spatial comment for AI
                </button>
                <p>
                  Saving a comment does not mutate Blender. It creates a
                  revision-bound spatial instruction that is returned in every
                  modeling snapshot for AI planning and review.
                </p>
                <hr />
                <h3>Supported measured preview</h3>
                <label>
                  Normal offset (mm)
                  <input
                    type="number"
                    step="0.1"
                    value={offset}
                    onChange={(e) => {
                      setOffset(e.target.value);
                      invalidate();
                    }}
                  />
                </label>
                <p>
                  Negative moves inward, positive outward, with quadratic
                  falloff. This is the currently supported automatic operation;
                  arbitrary comments remain instructions for an AI-generated
                  proposal. All vertices outside the highlighted region and all
                  other objects are protected.
                </p>
                <button
                  disabled={!canPlan}
                  onClick={() =>
                    run("plan", request(), setPlan)
                  }
                >
                  Preview measured offset region
                </button>
              </fieldset>
              {plan && !scene.pending && (
                <>
                  <p>
                    {plan.affected_vertices.length} vertices affected ·{" "}
                    {plan.protected_vertices.length} protected
                  </p>
                  {plan.assumptions.map((x) => (
                    <p key={x}>{x}</p>
                  ))}
                  {plan.broad_change && (
                    <label>
                      <input
                        type="checkbox"
                        checked={broad}
                        onChange={(e) => setBroad(e.target.checked)}
                      />{" "}
                      This affects over half the target mesh. I confirm this
                      broad scope.
                    </label>
                  )}
                  <button
                    disabled={busy || (plan.broad_change && !broad)}
                    onClick={() =>
                      run(
                        "apply",
                        {
                          request: plan.request,
                          plan_id: plan.plan_id,
                          confirm: true,
                          confirm_broad: broad,
                        },
                        (data) => {
                          setBefore(scene);
                          setScene(data.scene);
                          setPlan(null);
                        },
                      )
                    }
                  >
                    Confirm scope & build reversible preview
                  </button>
                </>
              )}
              {scene.pending && (
                <section>
                  <h3>Review edit</h3>
                  <p>{scene.pending.status}</p>
                  {scene.pending.render && (
                    <>
                      <img
                        src={scene.pending.render.png}
                        alt="Actual Blender validation render"
                        style={{ width: 256, maxWidth: "100%" }}
                      />
                      <p>Stopped: {scene.pending.stop_reason}</p>
                      <p>
                        Render SHA-256:{" "}
                        <code style={{ overflowWrap: "anywhere" }}>
                          {scene.pending.render.sha256}
                        </code>
                      </p>
                      {scene.pending.attempts?.map((a) => (
                        <p key={a.iteration}>
                          Attempt {a.iteration}: {a.strategy} · silhouette IoU{" "}
                          {a.metrics.silhouette_iou?.toFixed(4) ??
                            "not applicable"}
                        </p>
                      ))}
                    </>
                  )}
                  <pre style={{ whiteSpace: "pre-wrap" }}>
                    {JSON.stringify(scene.pending.validation, null, 2)}
                  </pre>
                  <p>
                    Preservation and displacement checks do not prove the
                    instruction is satisfied or the mesh has no self
                    intersections. Inspect the result.
                  </p>
                  <button
                    disabled={busy || validationFailures.length > 0}
                    onClick={() =>
                      run("accept", { revision: scene.revision }, load)
                    }
                  >
                    Accept edit
                  </button>{" "}
                  {validationFailures.length > 0 && (
                    <p role="alert" style={{ color: "#fca5a5" }}>
                      Cannot accept while validation has failed:{" "}
                      {validationFailures.map(([key]) => key).join(", ")}.
                    </p>
                  )}
                  <button
                    disabled={busy}
                    onClick={() =>
                      run("undo", { revision: scene.revision }, load)
                    }
                  >
                    Undo preview
                  </button>
                </section>
              )}
            </div>
          </div>
          <h3>Spatial comments</h3>
          {!scene.annotations.length && (
            <p>No annotations yet. Pin a surface and describe the change.</p>
          )}
          {scene.annotations.map((a, index) => (
            <div
              key={a.id}
              style={{ padding: 8, borderBottom: "1px solid #334155" }}
            >
              <span>
                <strong>#{index + 1}</strong> {a.instruction} ·{" "}
                {a.target?.object_name ||
                  scene.objects.find((o) => o.id === a.selection?.object_id)
                    ?.name ||
                  "unknown object"}{" "}
                ·{" "}
                {a.revision === scene.revision
                  ? "current"
                  : "stale — select again"}
              </span>{" "}
              <button
                disabled={
                  busy || a.revision !== scene.revision || !!scene.pending
                }
                onClick={() => {
                  if (a.kind === "spatial_comment") {
                    setInstruction(a.instruction);
                    setRadius(a.selection.radius_mm);
                    setPin({
                      ...a.selection,
                      point_mm: a.selection.point_mm,
                    });
                    invalidate();
                    return;
                  }
                  run("plan", a, (p) => {
                    setInstruction(a.instruction);
                    setRadius(a.selection.radius_mm);
                    setOffset(a.operation.distance_mm);
                    setPlan(p);
                    setPin(p.point_mm ? { ...a.selection, point_mm: p.point_mm } : null);
                  });
                }}
              >
                Focus in viewer
              </button>{" "}
              <button
                disabled={busy}
                onClick={() => run("delete_annotation", { id: a.id }, setScene)}
              >
                Delete
              </button>
            </div>
          ))}
          <details>
            <summary>Blender marker guides</summary>
            <p>
              Register existing small mesh boxes or spheres as selection
              boundaries, or polyline curves as paths. Registered guides become
              wireframe, are hidden from renders, and are excluded from this
              studio's OBJ export. Other Blender exporters must be scoped
              explicitly.
            </p>
            <fieldset disabled={busy || !!scene.pending}>
              <label>
                Existing guide object
                <select
                  value={markerId}
                  onChange={(e) => setMarkerId(e.target.value)}
                >
                  <option value="">Choose object</option>
                  {scene.objects
                    .filter(
                      (o) => !o.marker && ["MESH", "CURVE"].includes(o.type),
                    )
                    .map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.name}
                      </option>
                    ))}
                </select>
              </label>
              <label>
                Meaning
                <select
                  value={markerKind}
                  onChange={(e) => setMarkerKind(e.target.value)}
                >
                  <option value="box">Box selection boundary</option>
                  <option value="sphere">Sphere selection boundary</option>
                  <option value="path">
                    Polyline influence path (not a cut)
                  </option>
                </select>
              </label>
              <button
                disabled={!markerSelected}
                onClick={() =>
                  run(
                    "marker",
                    {
                      revision: scene.revision,
                      object_id: markerId,
                      kind: markerKind,
                      role:
                        markerKind === "path"
                          ? "operation_path"
                          : "selection_boundary",
                    },
                    load,
                  )
                }
              >
                Register guide
              </button>
              <label>
                Model to edit
                <select
                  value={target}
                  onChange={(e) => {
                    setTarget(e.target.value);
                    invalidate();
                  }}
                >
                  <option value="">Choose target</option>
                  {modelObjects.map((o) => (
                    <option key={o.id} value={o.id} disabled={!o.editable}>
                      {o.name}
                      {o.editable ? "" : " (preview only)"}
                    </option>
                  ))}
                </select>
              </label>
              {scene.objects
                .filter((o) => o.marker)
                .map((o) => (
                  <label key={o.id}>
                    <input
                      type="checkbox"
                      checked={guides.includes(o.id)}
                      onChange={(e) => {
                        setGuides((g) =>
                          e.target.checked
                            ? [...g, o.id]
                            : g.filter((x) => x !== o.id),
                        );
                        setPin(null);
                        invalidate();
                      }}
                    />
                    {o.name} ({o.marker}){" "}
                    <button
                      onClick={() =>
                        run(
                          "unmarker",
                          { revision: scene.revision, object_id: o.id },
                          load,
                        )
                      }
                    >
                      Restore as model object
                    </button>
                  </label>
                ))}
            </fieldset>
          </details>
          <h3>Edit history</h3>
          {scene.history.map((h) => (
            <p key={h.id}>
              {h.plan.request.instruction || h.plan.description} — {h.status} ·
              preservation {h.validation?.preservation}
            </p>
          ))}
          <button
            disabled={
              busy ||
              !!scene.pending ||
              !scene.history.some((h) => h.status === "accepted")
            }
            onClick={() => run("undo", { revision: scene.revision }, load)}
          >
            Restore last accepted edit
          </button>{" "}
          <button
            disabled={busy || !!scene.pending || !modelObjects.length}
            onClick={() =>
              run("export", { revision: scene.revision }, download)
            }
          >
            Export evaluated model (.obj, mm)
          </button>
        </>
      )}
    </div>
  );
}
