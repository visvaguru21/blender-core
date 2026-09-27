import test from "node:test";
import assert from "node:assert/strict";
import {
  editableModelObjects,
  failedValidationEntries,
  objectInventoryKey,
  pickSurface,
  project,
  objText,
  requestGuard,
  selectableSurfaceHit,
  shouldResetCamera,
  visibleModelObjects,
} from "../src/modelGeometry.js";
const camera = {
  width: 100,
  height: 100,
  center: [0, 0, 0],
  pan: [0, 0],
  scale: 10,
  yaw: 0,
  pitch: 0,
};
const front = {
  id: "front",
  name: "front",
  vertices: [
    [-1, -2, -1],
    [1, -2, -1],
    [0, -2, 1],
  ],
  triangles: [[0, 1, 2]],
};
const back = {
  ...front,
  id: "back",
  vertices: front.vertices.map(([x, y, z]) => [x, y + 5, z]),
};
const painterTop = {
  ...front,
  id: "painter-top",
  vertices: front.vertices.map(([x, , z]) => [x, 10, z]),
};
const interpolatedTop = {
  ...front,
  id: "interpolated-top",
  vertices: [
    [-1, 100, -1],
    [1, 100, -1],
    [0, -100, 1],
  ],
};
const tiedMeanTrueNearest = {
  ...front,
  id: "tied-mean-true-nearest",
  vertices: [
    [-1, 30, -1],
    [1, 30, -1],
    [0, -30, 1],
  ],
};
const tiedMeanPainterTop = {
  ...front,
  id: "tied-mean-painter-top",
  vertices: [
    [-1, 0, -1],
    [1, 0, -1],
    [0, 30, 1],
  ],
};
const scene = {
  objects: [
    { ...front, editable: false },
    { ...back, editable: true },
    { ...back, id: "guide", marker: "box", editable: false },
  ],
};
test("nearest visible surface wins regardless of object order", () => {
  for (const objects of [
    [front, back],
    [back, front],
  ]) {
    const hit = pickSurface(objects, camera, [50, 50]);
    assert.equal(hit.object_id, "front");
    assert.deepEqual(hit.barycentric, [0.25, 0.25, 0.5]);
    assert.deepEqual(hit.point_mm, [0, -2, 0]);
  }
});
test("surface picking preserves true nearest depth for simple overlap", () => {
  const hit = pickSurface([painterTop, back], camera, [50, 50]);
  assert.equal(hit.object_id, "back");
  assert.equal(hit.depth, 3);
  assert.equal(hit.ambiguous, false);
});
test("crossing triangle disagreement is rejected instead of returning a pin", () => {
  const hit = pickSurface([painterTop, interpolatedTop], camera, [50, 50]);
  assert.equal(hit.object_id, "interpolated-top");
  assert.equal(hit.depth, 0);
  assert.equal(hit.ambiguous, true);
  const result = selectableSurfaceHit(
    {
      objects: [
        { ...painterTop, editable: true },
        { ...interpolatedTop, editable: true },
      ],
    },
    hit,
  );
  assert.equal(result.hit, null);
  assert.match(result.message, /rotate to isolate/);
});
test("coincident editable objects are rejected instead of returning a pin", () => {
  const duplicate = { ...front, id: "duplicate", editable: true };
  const hit = pickSurface(
    [{ ...front, editable: true }, duplicate],
    camera,
    [50, 50],
  );
  assert.equal(hit.ambiguous, true);
  const result = selectableSurfaceHit(
    { objects: [{ ...front, editable: true }, duplicate] },
    hit,
  );
  assert.equal(result.hit, null);
  assert.match(result.message, /Overlapping surfaces/);
});
test("painter-depth ties use later painted face when checking ambiguity", () => {
  const hit = pickSurface(
    [tiedMeanTrueNearest, tiedMeanPainterTop],
    camera,
    [50, 50],
  );
  assert.equal(hit.object_id, "tied-mean-true-nearest");
  assert.equal(hit.ambiguous, true);
  const result = selectableSurfaceHit(
    {
      objects: [
        { ...tiedMeanTrueNearest, editable: true },
        { ...tiedMeanPainterTop, editable: true },
      ],
    },
    hit,
  );
  assert.equal(result.hit, null);
  assert.match(result.message, /rotate to isolate/);
});
test("noneditable visible surfaces block selection without picking behind them", () => {
  const hit = pickSurface(scene.objects, camera, [50, 50]);
  assert.equal(hit.object_id, "front");
  const result = selectableSurfaceHit(scene, hit);
  assert.equal(result.hit, null);
  assert.match(result.message, /preview-only/);
});
test("comment mode can pin preview-only geometry without claiming it is editable", () => {
  const hit = pickSurface(scene.objects, camera, [50, 50]);
  const result = selectableSurfaceHit(scene, hit, false);
  assert.equal(result.hit.object_id, "front");
  assert.match(result.message, /Comment pin saved/);
});
test("editable target helpers keep renderable objects separate from edit targets", () => {
  assert.deepEqual(
    visibleModelObjects(scene).map((o) => o.id),
    ["front", "back"],
  );
  assert.deepEqual(
    editableModelObjects(scene).map((o) => o.id),
    ["back"],
  );
  assert.deepEqual(
    selectableSurfaceHit(scene, { ...pickSurface([back], camera, [50, 50]) })
      .hit.object_id,
    "back",
  );
});
test("camera reset helper refits only on replacement unless comparison is preserved", () => {
  const key = objectInventoryKey([front]);
  assert.deepEqual(shouldResetCamera(key, [front], false), {
    key,
    reset: false,
  });
  const changed = shouldResetCamera(key, [front, back], false);
  assert.equal(changed.key, objectInventoryKey([front, back]));
  assert.equal(changed.reset, true);
  assert.equal(shouldResetCamera(key, [front, back], true).reset, false);
});
test("failed validation entries identify blocking FAIL gates", () => {
  assert.deepEqual(failedValidationEntries(null), []);
  assert.deepEqual(failedValidationEntries({ preservation: "PASS" }), []);
  assert.deepEqual(failedValidationEntries({ dimensions: "FAIL" }), [
    ["dimensions", "FAIL"],
  ]);
});
test("projection and picking preserve world coordinates with pan and zoom", () => {
  const c = { ...camera, pan: [10, 20], scale: 5 };
  assert.deepEqual(project([0, -2, 0], c), [60, 70, -2]);
  assert.deepEqual(pickSurface([front], c, [60, 70]).point_mm, [0, -2, 0]);
});
test("guides and hidden objects cannot become surface targets", () => {
  assert.equal(
    pickSurface(
      [
        { ...front, marker: "box" },
        { ...back, hidden: true },
      ],
      camera,
      [50, 50],
    ),
    null,
  );
});
test("stale and unmounted async responses are rejected", () => {
  const g = requestGuard(),
    first = g.next(),
    second = g.next();
  assert.equal(g.valid(first), false);
  assert.equal(g.valid(second), true);
  g.invalidate();
  assert.equal(g.valid(second), false);
});
test("export uses actual vertices and offsets face indices across objects", () => {
  const text = objText({ objects: [front, back] });
  assert.match(text, /v -1 -2 -1/);
  assert.match(text, /f 4 5 6/);
});

import { modelingRequest } from "../src/modelingRequest.js";
test("request remains pending while backend is loading, then returns evidence", async () => {
  let resolve,
    completed = false;
  const pending = modelingRequest(
    "snapshot",
    {},
    () =>
      new Promise((r) => {
        resolve = r;
      }),
  ).then((data) => {
    completed = true;
    return data;
  });
  await Promise.resolve();
  assert.equal(completed, false);
  resolve({
    ok: true,
    status: 200,
    json: async () => ({ revision: "real-revision", objects: [] }),
  });
  assert.equal((await pending).revision, "real-revision");
});
test("failed or malformed responses never become successful modeling results", async () => {
  await assert.rejects(
    modelingRequest("snapshot", {}, async () => ({
      ok: false,
      status: 503,
      json: async () => ({ error: "Blender disconnected" }),
    })),
    /disconnected/,
  );
  await assert.rejects(
    modelingRequest("apply", {}, async () => ({
      ok: false,
      status: 504,
      json: async () => {
        throw Error("invalid JSON");
      },
    })),
    /refresh the scene/,
  );
  await assert.rejects(
    modelingRequest("plan", {}, async () => {
      throw Error("Network unavailable");
    }),
    /Network unavailable/,
  );
});
