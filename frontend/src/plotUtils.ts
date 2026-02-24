export type Point = { x: number; y: number };
export type Bounds = { minX: number; maxX: number; minY: number; maxY: number };

export function parseDatPoints(text: string): Point[] {
  const points: Point[] = [];
  let sawPoints = false;

  for (const rawLine of text.split(/\r?\n/)) {
    const line = rawLine.trim();
    if (!line) {
      continue;
    }
    const cleaned = line.replace(/,/g, " ");
    const parts = cleaned.split(/\s+/);
    if (parts.length < 2) {
      continue;
    }
    const x = Number(parts[0]);
    const y = Number(parts[1]);
    if (Number.isNaN(x) || Number.isNaN(y)) {
      continue;
    }
    if (
      !sawPoints &&
      parts.length === 2 &&
      Number.isInteger(x) &&
      Number.isInteger(y) &&
      Math.max(x, y) > 2
    ) {
      continue;
    }
    sawPoints = true;
    points.push({ x, y });
  }

  return points;
}

export function computeBounds(pointSets: Point[][]): Bounds {
  const xs: number[] = [];
  const ys: number[] = [];
  for (const points of pointSets) {
    for (const point of points) {
      xs.push(point.x);
      ys.push(point.y);
    }
  }
  if (!xs.length || !ys.length) {
    return { minX: 0, maxX: 1, minY: -0.5, maxY: 0.5 };
  }
  return {
    minX: Math.min(...xs),
    maxX: Math.max(...xs),
    minY: Math.min(...ys),
    maxY: Math.max(...ys)
  };
}

function dedupeConsecutive(points: Point[], tol = 1e-9): Point[] {
  if (!points.length) {
    return [];
  }
  const cleaned: Point[] = [points[0]];
  for (let i = 1; i < points.length; i += 1) {
    const prev = cleaned[cleaned.length - 1];
    const next = points[i];
    if (Math.hypot(next.x - prev.x, next.y - prev.y) > tol) {
      cleaned.push(next);
    }
  }
  return cleaned;
}

function normalizeUnitChord(points: Point[]): Point[] {
  const xs = points.map((point) => point.x);
  const minX = Math.min(...xs);
  const maxX = Math.max(...xs);
  const chord = maxX - minX;
  if (chord <= 0) {
    throw new Error("Invalid chord length.");
  }
  return points.map((point) => ({ x: (point.x - minX) / chord, y: point.y / chord }));
}

function averageTeY(points: Point[]): number {
  if (!points.length) {
    return 0;
  }
  const maxX = Math.max(...points.map((point) => point.x));
  const tePoints = points.filter((point) => Math.abs(point.x - maxX) <= 1e-6);
  if (!tePoints.length) {
    return 0;
  }
  const sumY = tePoints.reduce((sum, point) => sum + point.y, 0);
  return sumY / tePoints.length;
}

function cosineSpacing(n: number): number[] {
  if (n < 2) {
    return [0, 1];
  }
  const values: number[] = [];
  for (let i = 0; i < n; i += 1) {
    values.push(0.5 * (1 - Math.cos((Math.PI * i) / (n - 1))));
  }
  return values;
}

function prepareSurface(surface: Point[]): { xs: number[]; ys: number[] } {
  const sorted = surface.slice().sort((a, b) => a.x - b.x);
  const xs: number[] = [];
  const ys: number[] = [];
  for (const point of sorted) {
    if (xs.length && Math.abs(point.x - xs[xs.length - 1]) < 1e-12) {
      ys[ys.length - 1] = point.y;
    } else {
      xs.push(point.x);
      ys.push(point.y);
    }
  }
  return { xs, ys };
}

function interpolateSurface(surface: Point[], xGrid: number[]): Point[] {
  const { xs, ys } = prepareSurface(surface);
  if (!xs.length) {
    return xGrid.map((x) => ({ x, y: 0 }));
  }
  if (xs.length === 1) {
    return xGrid.map((x) => ({ x, y: ys[0] }));
  }

  let cursor = 0;
  return xGrid.map((x) => {
    if (x <= xs[0]) {
      return { x, y: ys[0] };
    }
    const lastIndex = xs.length - 1;
    if (x >= xs[lastIndex]) {
      return { x, y: ys[lastIndex] };
    }
    while (cursor + 1 < xs.length && xs[cursor + 1] < x) {
      cursor += 1;
    }
    const x0 = xs[cursor];
    const x1 = xs[cursor + 1];
    const y0 = ys[cursor];
    const y1 = ys[cursor + 1];
    const t = Math.abs(x1 - x0) < 1e-12 ? 0 : (x - x0) / (x1 - x0);
    return { x, y: y0 + (y1 - y0) * t };
  });
}

function joinSelig(upper: Point[], lower: Point[], tol = 1e-9): Point[] {
  if (!upper.length) {
    return lower.slice();
  }
  if (!lower.length) {
    return upper.slice();
  }
  const dx = upper[upper.length - 1].x - lower[0].x;
  const dy = upper[upper.length - 1].y - lower[0].y;
  if (Math.hypot(dx, dy) <= tol) {
    return upper.concat(lower.slice(1));
  }
  return upper.concat(lower);
}

export function normalizeAndResampleForOverlay(points: Point[], nPerSurface = 200): Point[] {
  const cleaned = dedupeConsecutive(points);
  if (cleaned.length < 2) {
    return cleaned;
  }

  let normalized: Point[];
  try {
    normalized = normalizeUnitChord(cleaned);
  } catch {
    return cleaned;
  }

  const split = splitUpperLower(normalized);
  if (split.upper.length < 2 || split.lower.length < 2) {
    const teY = averageTeY(normalized);
    return normalized.map((point) => ({ x: point.x, y: point.y - teY }));
  }

  const count = Math.max(2, Math.floor(nPerSurface));
  const xGrid = cosineSpacing(count);
  const upperAsc = split.upper.slice().reverse();
  const lowerAsc = split.lower.slice();
  const upperResampled = interpolateSurface(upperAsc, xGrid).slice().reverse();
  const lowerResampled = interpolateSurface(lowerAsc, xGrid);
  const joined = joinSelig(upperResampled, lowerResampled);
  const teY = averageTeY(joined);
  return dedupeConsecutive(joined.map((point) => ({ x: point.x, y: point.y - teY })));
}

export function buildPath(points: Point[], width: number, height: number, bounds?: Bounds): string {
  if (points.length < 2) {
    return "";
  }
  const padding = 24;
  const localBounds = bounds ?? computeBounds([points]);
  const minX = localBounds.minX;
  const maxX = localBounds.maxX;
  const minY = localBounds.minY;
  const maxY = localBounds.maxY;
  const rangeX = maxX - minX || 1;
  const rangeY = maxY - minY || 1;
  const scaleX = (width - padding * 2) / rangeX;
  const scaleY = (height - padding * 2) / rangeY;
  const scale = Math.min(scaleX, scaleY);
  const offsetX = padding + (width - padding * 2 - rangeX * scale) / 2;
  const offsetY = padding + (height - padding * 2 - rangeY * scale) / 2;

  return points
    .map((p, index) => {
      const x = offsetX + (p.x - minX) * scale;
      const y = offsetY + (maxY - p.y) * scale;
      return `${index === 0 ? "M" : "L"}${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
}

export function splitUpperLower(points: Point[]): { upper: Point[]; lower: Point[] } {
  if (points.length < 2) {
    return { upper: points.slice(), lower: [] };
  }
  let minX = points[0].x;
  let minIndex = 0;
  for (let i = 1; i < points.length; i += 1) {
    if (points[i].x < minX) {
      minX = points[i].x;
      minIndex = i;
    }
  }
  const upper = points.slice(0, minIndex + 1);
  const lower = points.slice(minIndex);
  const upperOrdered =
    upper.length >= 2 && upper[0].x < upper[upper.length - 1].x ? upper.slice().reverse() : upper;
  const lowerOrdered =
    lower.length >= 2 && lower[0].x > lower[lower.length - 1].x ? lower.slice().reverse() : lower;
  return { upper: upperOrdered, lower: lowerOrdered };
}

export function orientAirfoilForDisplay(points: Point[]): Point[] {
  if (points.length < 3) {
    return points.slice();
  }

  const { upper, lower } = splitUpperLower(points);
  if (upper.length < 2 || lower.length < 2) {
    return points.slice();
  }

  const meanUpper = upper.reduce((sum, point) => sum + point.y, 0) / upper.length;
  const meanLower = lower.reduce((sum, point) => sum + point.y, 0) / lower.length;

  // If the parsed \"upper\" surface sits below the parsed lower surface, flip for preview only.
  if (meanUpper < meanLower) {
    return points.map((point) => ({ x: point.x, y: -point.y }));
  }

  return points.slice();
}
