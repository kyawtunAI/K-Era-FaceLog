import assert from "node:assert/strict";
import { test } from "node:test";

import { yawDegreesFromMatrix } from "./face-pose.ts";

test("identity matrix has yaw 0", () => {
  const matrix = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  assert.ok(Math.abs(yawDegreesFromMatrix(matrix) ?? 99) < 0.001);
});

test("a 30 degree yaw is recovered", () => {
  const yaw = (30 * Math.PI) / 180;
  const cos = Math.cos(yaw);
  const sin = Math.sin(yaw);
  const matrix = [cos, 0, -sin, 0, 0, 1, 0, 0, sin, 0, cos, 0, 0, 0, 0, 1];
  const degrees = yawDegreesFromMatrix(matrix);
  assert.ok(degrees !== null);
  assert.ok(Math.abs(degrees - 30) < 0.01);
});

test("a short matrix is not a pose", () => {
  assert.equal(yawDegreesFromMatrix([1, 0, 0]), null);
});
