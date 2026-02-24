import { describe, expect, it } from "vitest";

import {
  buildPath,
  normalizeAndResampleForOverlay,
  orientAirfoilForDisplay,
  parseDatPoints,
  splitUpperLower
} from "../plotUtils";

describe("plotUtils", () => {
  it("buildPath returns open polyline segments", () => {
    const points = [
      { x: 1, y: 0 },
      { x: 0.5, y: 0.1 },
      { x: 0, y: 0 },
      { x: 0.5, y: -0.1 },
      { x: 1, y: 0 }
    ];
    const path = buildPath(points, 100, 50);
    expect(path.startsWith("M")).toBe(true);
    expect(path.includes("Z")).toBe(false);
    expect(path.includes("z")).toBe(false);
  });

  it("parseDatPoints skips header lines", () => {
    const text = "NACA 0012\n1.0 0.0\n0.0 0.0\n";
    const points = parseDatPoints(text);
    expect(points.length).toBe(2);
  });

  it("normalizeAndResampleForOverlay returns normalized monotonic surfaces", () => {
    const text = [
      "ExampleFoil",
      "1.5000 0.0200",
      "0.9000 0.1000",
      "0.2500 0.0600",
      "-0.1000 0.0000",
      "0.2500 -0.0500",
      "0.9000 -0.0300",
      "1.5000 0.0100"
    ].join("\n");
    const parsed = parseDatPoints(text);
    const normalized = normalizeAndResampleForOverlay(parsed, 60);
    const { upper, lower } = splitUpperLower(normalized);

    expect(upper.length).toBe(60);
    expect(lower.length).toBe(60);

    const xs = normalized.map((point) => point.x);
    expect(Math.min(...xs)).toBeCloseTo(0, 6);
    expect(Math.max(...xs)).toBeCloseTo(1, 6);

    const maxX = Math.max(...xs);
    const tePoints = normalized.filter((point) => Math.abs(point.x - maxX) <= 1e-6);
    const teY = tePoints.reduce((sum, point) => sum + point.y, 0) / tePoints.length;
    expect(teY).toBeCloseTo(0, 6);

    for (let i = 0; i < upper.length - 1; i += 1) {
      expect(upper[i].x).toBeGreaterThanOrEqual(upper[i + 1].x - 1e-12);
      expect(Math.hypot(upper[i + 1].x - upper[i].x, upper[i + 1].y - upper[i].y)).toBeGreaterThan(0);
    }
    for (let i = 0; i < lower.length - 1; i += 1) {
      expect(lower[i].x).toBeLessThanOrEqual(lower[i + 1].x + 1e-12);
      expect(Math.hypot(lower[i + 1].x - lower[i].x, lower[i + 1].y - lower[i].y)).toBeGreaterThan(0);
    }
  });

  it("orientAirfoilForDisplay flips upside-down preview data", () => {
    const points = [
      { x: 1, y: 0 },
      { x: 0.5, y: -0.1 },
      { x: 0, y: 0 },
      { x: 0.5, y: 0.1 },
      { x: 1, y: 0 }
    ];

    const oriented = orientAirfoilForDisplay(points);
    const { upper, lower } = splitUpperLower(oriented);
    const meanUpper = upper.reduce((sum, point) => sum + point.y, 0) / upper.length;
    const meanLower = lower.reduce((sum, point) => sum + point.y, 0) / lower.length;

    expect(meanUpper).toBeGreaterThan(meanLower);
  });
});
