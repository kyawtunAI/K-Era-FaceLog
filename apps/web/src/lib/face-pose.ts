/** Yaw in degrees from a column-major 4x4 face transform. Positive is one turn direction. */
export function yawDegreesFromMatrix(matrix: number[]): number | null {
  if (matrix.length < 11) {
    return null;
  }
  const r00 = matrix[0] ?? 0;
  const r10 = matrix[1] ?? 0;
  const r20 = matrix[2] ?? 0;
  const sy = Math.hypot(r00, r10);
  const yaw = Math.atan2(-r20, sy);
  return (yaw * 180) / Math.PI;
}
