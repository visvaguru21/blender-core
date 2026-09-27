import React, { useEffect, useRef, useState } from "react";
import {
  fittedCamera,
  comparePainterFaces,
  objectInventoryKey,
  pickSurface,
  project,
  shouldResetCamera,
  triangleRenderDepth,
} from "../modelGeometry";

export default function ModelPreview({
  scene,
  plan,
  onPick,
  pin,
  before,
  annotations = [],
  backendLabel = "Actual Blender geometry",
}) {
  const canvas = useRef(null),
    drag = useRef(null),
    inventoryKey = useRef(objectInventoryKey(scene.objects));
  const [camera, setCamera] = useState(() => fittedCamera(scene.objects));
  const objects = before?.objects || scene.objects;
  useEffect(() => {
    if (before) return;
    const decision = shouldResetCamera(inventoryKey.current, objects, false);
    inventoryKey.current = decision.key;
    if (decision.reset) setCamera(fittedCamera(objects));
  }, [objects, before]);
  useEffect(() => {
    const ctx = canvas.current.getContext("2d"),
      faces = [];
    ctx.fillStyle = "#101b2a";
    ctx.fillRect(0, 0, camera.width, camera.height);
    const affected = new Set(plan?.affected_vertices || []);
    for (const obj of objects) {
      if (obj.hidden) continue;
      const p = obj.vertices.map((v) => project(v, camera));
      obj.triangles.forEach((t) =>
        faces.push({
          p: t.map((i) => p[i]),
          renderDepth: triangleRenderDepth(t.map((i) => p[i])),
          marker: obj.marker,
          selected:
            obj.id === plan?.object_id && t.some((i) => affected.has(i)),
        }),
      );
    }
    faces.sort(comparePainterFaces);
    for (const face of faces) {
      ctx.beginPath();
      face.p.forEach((p, i) =>
        i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]),
      );
      ctx.closePath();
      ctx.fillStyle = face.selected ? "#f59e0b" : "#527d9b";
      ctx.strokeStyle = face.marker ? "#e879f9" : "#173449";
      if (!face.marker) ctx.fill();
      ctx.lineWidth = face.marker ? 1.5 : 0.35;
      ctx.stroke();
    }
    for (const obj of objects)
      for (const path of obj.paths || []) {
        ctx.beginPath();
        path
          .map((v) => project(v, camera))
          .forEach((p, i) =>
            i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]),
          );
        ctx.strokeStyle = "#e879f9";
        ctx.lineWidth = 2;
        ctx.stroke();
      }
    annotations
      .map((annotation, index) => ({ annotation, index }))
      .filter(
        ({ annotation }) =>
          annotation.revision === scene.revision &&
          annotation.selection?.point_mm,
      )
      .forEach(({ annotation, index }) => {
        const p = project(annotation.selection.point_mm, camera);
        ctx.beginPath();
        ctx.arc(p[0], p[1], 10, 0, Math.PI * 2);
        ctx.fillStyle = "#7c3aed";
        ctx.fill();
        ctx.strokeStyle = "#ddd6fe";
        ctx.lineWidth = 2;
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.font = "bold 11px system-ui";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(String(index + 1), p[0], p[1]);
      });
    if (pin?.point_mm) {
      const p = project(pin.point_mm, camera);
      ctx.beginPath();
      ctx.arc(p[0], p[1], 7, 0, Math.PI * 2);
      ctx.fillStyle = "#fff";
      ctx.fill();
      ctx.strokeStyle = "#f59e0b";
      ctx.lineWidth = 3;
      ctx.stroke();
    }
  }, [objects, camera, plan, pin, annotations, scene.revision]);
  const pos = (e) => {
    const r = canvas.current.getBoundingClientRect();
    return [
      ((e.clientX - r.left) * camera.width) / r.width,
      ((e.clientY - r.top) * camera.height) / r.height,
    ];
  };
  return (
      <section aria-label={`${backendLabel} preview`}>
      <canvas
        ref={canvas}
        width={camera.width}
        height={camera.height}
        tabIndex={0}
        aria-label="3D model. Click to pin visible surface. Drag to orbit; shift drag to pan. Arrow keys orbit; plus and minus zoom."
        style={{
          width: "100%",
          border: "1px solid #42536a",
          borderRadius: 8,
          touchAction: "none",
        }}
        onPointerDown={(e) => {
          drag.current = { start: pos(e), last: pos(e), moved: false };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          if (!drag.current) return;
          const p = pos(e),
            d = drag.current;
          const dx = p[0] - d.last[0],
            dy = p[1] - d.last[1];
          d.moved ||= Math.hypot(p[0] - d.start[0], p[1] - d.start[1]) > 4;
          d.last = p;
          if (d.moved)
            setCamera((c) =>
              e.shiftKey
                ? { ...c, pan: [c.pan[0] + dx, c.pan[1] + dy] }
                : {
                    ...c,
                    yaw: c.yaw + dx * 0.008,
                    pitch: Math.max(-1.5, Math.min(1.5, c.pitch + dy * 0.008)),
                  },
            );
        }}
        onPointerUp={(e) => {
          if (drag.current && !drag.current.moved && !before)
            onPick(pickSurface(objects, camera, pos(e)));
          drag.current = null;
        }}
        onPointerCancel={() => {
          drag.current = null;
        }}
        onWheel={(e) =>
          setCamera((c) => ({
            ...c,
            scale: c.scale * (e.deltaY > 0 ? 0.9 : 1.1),
          }))
        }
        onKeyDown={(e) => {
          if (
            [
              "ArrowLeft",
              "ArrowRight",
              "ArrowUp",
              "ArrowDown",
              "+",
              "-",
            ].includes(e.key)
          ) {
            e.preventDefault();
            setCamera((c) => ({
              ...c,
              yaw:
                c.yaw +
                (e.key === "ArrowLeft"
                  ? -0.1
                  : e.key === "ArrowRight"
                    ? 0.1
                    : 0),
              pitch:
                c.pitch +
                (e.key === "ArrowUp" ? 0.1 : e.key === "ArrowDown" ? -0.1 : 0),
              scale: c.scale * (e.key === "+" ? 1.1 : e.key === "-" ? 0.9 : 1),
            }));
          }
        }}
      />
      <p>
        Click a visible surface to pin it. Drag to orbit · Shift-drag to pan ·
        Scroll to zoom. Purple: saved comment. Amber: proposed change.
        Blue: protected geometry. Magenta: guides.
      </p>
      <button onClick={() => setCamera(fittedCamera(objects))}>
        Fit model
      </button>
    </section>
  );
}
