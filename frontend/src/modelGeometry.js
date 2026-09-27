// Preview and picking use the same world-mm vertices and orthographic projection.
export const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
export const sub = (a, b) => a.map((v, i) => v - b[i]);
export function cameraBasis(yaw, pitch) {
  return {
    right: [Math.cos(yaw), -Math.sin(yaw), 0],
    up: [
      Math.sin(yaw) * Math.sin(pitch),
      Math.cos(yaw) * Math.sin(pitch),
      Math.cos(pitch),
    ],
    depth: [
      Math.sin(yaw) * Math.cos(pitch),
      Math.cos(yaw) * Math.cos(pitch),
      -Math.sin(pitch),
    ],
  };
}
export function project(point, camera) {
  const p = sub(point, camera.center),
    b = cameraBasis(camera.yaw, camera.pitch);
  return [
    camera.width / 2 + camera.pan[0] + dot(p, b.right) * camera.scale,
    camera.height / 2 + camera.pan[1] - dot(p, b.up) * camera.scale,
    dot(p, b.depth),
  ];
}
export function barycentric2D(p, a, b, c) {
  const d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
  if (Math.abs(d) < 1e-10) return null;
  const u = ((b[1] - c[1]) * (p[0] - c[0]) + (c[0] - b[0]) * (p[1] - c[1])) / d;
  const v = ((c[1] - a[1]) * (p[0] - c[0]) + (a[0] - c[0]) * (p[1] - c[1])) / d;
  return u >= 0 && v >= 0 && u + v <= 1 ? [u, v, 1 - u - v] : null;
}
export function triangleRenderDepth(points) {
  return points.reduce((sum, point) => sum + point[2], 0) / points.length;
}
export function comparePainterFaces(a, b) {
  return b.renderDepth - a.renderDepth;
}
const DEPTH_EPSILON = 1e-7;
export function pickSurface(objects, camera, point) {
  let hit = null,
    painterHit = null;
  const candidates = [];
  for (const obj of objects) {
    if (obj.marker || obj.hidden) continue;
    const projected = obj.vertices.map((v) => project(v, camera));
    obj.triangles.forEach((tri, index) => {
      const coords = tri.map((i) => projected[i]),
        bary = barycentric2D(point, ...coords);
      if (!bary) return;
      const depth = coords.reduce((s, v, i) => s + v[2] * bary[i], 0);
      const renderDepth = triangleRenderDepth(coords);
      const candidate = {
        object_id: obj.id,
        triangle_index: index,
        barycentric: bary,
        depth,
        renderDepth,
        point_mm: [0, 1, 2].map((a) =>
          tri.reduce((s, j, i) => s + obj.vertices[j][a] * bary[i], 0),
        ),
      };
      candidates.push(candidate);
      if (!hit || depth < hit.depth) hit = candidate;
      if (!painterHit || renderDepth <= painterHit.renderDepth)
        painterHit = candidate;
    });
  }
  if (hit) {
    const equalDepthOverlap = candidates.some(
      (candidate) =>
        candidate !== hit &&
        candidate.object_id !== hit.object_id &&
        Math.abs(candidate.depth - hit.depth) <= DEPTH_EPSILON,
    );
    hit.ambiguous =
      equalDepthOverlap ||
      Boolean(
        painterHit &&
          (painterHit.object_id !== hit.object_id ||
            painterHit.triangle_index !== hit.triangle_index),
      );
  }
  return hit;
}
export function editableModelObjects(scene) {
  return (scene?.objects || []).filter(
    (o) => !o.marker && o.triangles.length && o.editable,
  );
}
export function visibleModelObjects(scene) {
  return (scene?.objects || []).filter((o) => !o.marker && o.triangles.length);
}
export function selectableSurfaceHit(scene, hit, requireEditable = true) {
  if (!hit) return { hit: null, message: "" };
  if (hit.ambiguous)
    return {
      hit: null,
      message:
        "Overlapping surfaces cannot be selected reliably in this view; rotate to isolate the target.",
    };
  const obj = scene?.objects.find((o) => o.id === hit.object_id);
  if (!obj?.editable && requireEditable)
    return {
      hit: null,
      message:
        "That visible surface is preview-only. Make it an editable single-user mesh in Blender, then refresh.",
    };
  return {
    hit,
    message: obj?.editable
      ? ""
      : "Comment pin saved on preview-only geometry. Prepare it as an editable single-user mesh before applying a direct edit.",
  };
}
export function failedValidationEntries(validation) {
  if (!validation) return [];
  return Object.entries(validation).filter(([, value]) => value === "FAIL");
}
export function objectInventoryKey(objects) {
  return objects
    .filter((o) => !o.marker && !o.hidden)
    .map((o) => `${o.id}:${o.vertices.length}:${o.triangles.length}`)
    .join("|");
}
export function shouldResetCamera(previousKey, nextObjects, preserveCamera) {
  const nextKey = objectInventoryKey(nextObjects);
  return {
    key: nextKey,
    reset: Boolean(previousKey && previousKey !== nextKey && !preserveCamera),
  };
}
export function fittedCamera(objects, width = 900, height = 520) {
  const vertices = objects
    .filter((o) => !o.marker && !o.hidden)
    .flatMap((o) => o.vertices);
  const low = [0, 1, 2].map((a) => Math.min(...vertices.map((v) => v[a])));
  const high = [0, 1, 2].map((a) => Math.max(...vertices.map((v) => v[a])));
  const size = vertices.length
    ? Math.max(...high.map((v, i) => v - low[i]), 1)
    : 1;
  return {
    width,
    height,
    center: vertices.length ? low.map((v, i) => (v + high[i]) / 2) : [0, 0, 0],
    scale: (Math.min(width, height) * 0.7) / size,
    yaw: 0.55,
    pitch: 0.45,
    pan: [0, 0],
  };
}
export function objText(scene) {
  let index = 1,
    text = "# Blender Core evaluated geometry; millimetres; Z up\n";
  for (const obj of scene.objects) {
    text += `o ${obj.name.replace(/[^a-zA-Z0-9_-]/g, "_")}\n`;
    text += obj.vertices.map((v) => `v ${v.join(" ")}\n`).join("");
    text += obj.triangles
      .map((t) => `f ${t.map((i) => i + index).join(" ")}\n`)
      .join("");
    index += obj.vertices.length;
  }
  return text;
}
// A response only belongs to the latest request in a mounted view.
export function requestGuard() {
  let generation = 0;
  return {
    next: () => ++generation,
    valid: (id) => id === generation,
    invalidate: () => ++generation,
  };
}
