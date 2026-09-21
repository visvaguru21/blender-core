import test from "node:test";
import assert from "node:assert/strict";
import {
  pickSurface,
  project,
  objText,
  requestGuard,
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
