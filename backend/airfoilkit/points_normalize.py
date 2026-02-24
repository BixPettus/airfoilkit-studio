"""Normalize user-provided airfoil points for matching."""

from __future__ import annotations

import math
from typing import Iterable, List, Tuple

from .geom import normalize_unit_chord, resample

Point = Tuple[float, float]


def _dedupe(points: Iterable[Point], tol: float = 1e-9) -> List[Point]:
    cleaned: List[Point] = []
    last = None
    for x, y in points:
        if last is None:
            cleaned.append((float(x), float(y)))
            last = cleaned[-1]
            continue
        if math.hypot(x - last[0], y - last[1]) > tol:
            cleaned.append((float(x), float(y)))
            last = cleaned[-1]
    return cleaned


def _te_y(points: List[Point]) -> float:
    if not points:
        return 0.0
    max_x = max(p[0] for p in points)
    te_points = [p for p in points if abs(p[0] - max_x) <= 1e-6]
    if not te_points:
        return 0.0
    return sum(p[1] for p in te_points) / len(te_points)


def normalize_points(points: Iterable[Point]) -> List[Point]:
    pts = _dedupe(points)
    if not pts:
        raise ValueError("No points provided.")
    pts = normalize_unit_chord(pts)
    te_y = _te_y(pts)
    return [(x, y - te_y) for x, y in pts]


def normalize_and_resample(points: Iterable[Point], n_points: int) -> List[Point]:
    pts = normalize_points(points)
    return resample(pts, int(n_points), int(n_points))
