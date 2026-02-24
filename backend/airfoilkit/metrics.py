"""Metric calculations for airfoil data."""

from __future__ import annotations

import math
from typing import Iterable, Dict, Tuple

from .geom import resample, split_upper_lower_selig

Point = Tuple[float, float]


def compute_metrics(points: Iterable[Point], sample_count: int = 200) -> Dict[str, float]:
    pts = list(points)
    if not pts:
        raise ValueError("points are required")
    first = pts[0]
    last = pts[-1]
    te_gap = float(math.hypot(first[0] - last[0], first[1] - last[1]))
    te_thickness = float(abs(first[1] - last[1]))

    samples = max(2, int(sample_count))
    resampled = resample(pts, samples, samples)
    upper, lower = split_upper_lower_selig(resampled)

    upper_asc = list(reversed(upper))
    lower_asc = lower

    max_thickness = 0.0
    max_camber = 0.0
    for u, l in zip(upper_asc, lower_asc):
        thickness = u[1] - l[1]
        camber = 0.5 * (u[1] + l[1])
        max_thickness = max(max_thickness, abs(thickness))
        max_camber = max(max_camber, abs(camber))

    return {
        "point_count": int(len(pts)),
        "te_gap": float(te_gap),
        "te_thickness": float(te_thickness),
        "max_thickness_pct": float(max_thickness) * 100.0,
        "max_camber_pct": float(max_camber) * 100.0,
    }
