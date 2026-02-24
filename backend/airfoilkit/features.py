"""Feature extraction for airfoil matching."""

from __future__ import annotations

from typing import Iterable, List, Sequence, Tuple

import numpy as np

from .geom import split_upper_lower_selig

Point = Tuple[float, float]


def cosine_spacing(n: int) -> np.ndarray:
    if n < 2:
        raise ValueError("n must be >= 2")
    theta = np.linspace(0.0, np.pi, n)
    return 0.5 * (1.0 - np.cos(theta))


def _prepare_surface(surface: Iterable[Point]) -> Tuple[np.ndarray, np.ndarray]:
    pts = sorted(surface, key=lambda p: p[0])
    xs: List[float] = []
    ys: List[float] = []
    for x, y in pts:
        if xs and abs(x - xs[-1]) < 1e-12:
            ys[-1] = y
        else:
            xs.append(x)
            ys.append(y)
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def interpolate_surface(surface: Iterable[Point], x_grid: Sequence[float]) -> np.ndarray:
    xs, ys = _prepare_surface(surface)
    if xs.size < 2:
        fill_y = float(ys[0]) if ys.size else 0.0
        return np.full(len(x_grid), fill_y, dtype=float)
    return np.interp(np.asarray(x_grid, dtype=float), xs, ys)


def _y_from_surface(surface: Sequence[Point] | Sequence[float], x_grid: Sequence[float]) -> np.ndarray:
    arr = np.asarray(surface, dtype=float)
    if arr.ndim == 1:
        if arr.size != len(x_grid):
            raise ValueError("surface length does not match x_grid")
        return arr
    if arr.ndim == 2 and arr.shape[1] >= 2:
        points = [(float(x), float(y)) for x, y in arr[:, :2]]
        return interpolate_surface(points, x_grid)
    raise ValueError("surface must be y-values or Nx2 points")


def surfaces_from_points(points: Iterable[Point], x_grid: Sequence[float]) -> Tuple[np.ndarray, np.ndarray]:
    upper, lower = split_upper_lower_selig(points)
    upper_asc = list(reversed(upper))
    lower_asc = list(lower)
    yu = interpolate_surface(upper_asc, x_grid)
    yl = interpolate_surface(lower_asc, x_grid)
    return yu, yl


def compute_thickness_camber(
    upper: Sequence[Point] | Sequence[float],
    lower: Sequence[Point] | Sequence[float],
    x_grid: Sequence[float],
) -> Tuple[np.ndarray, np.ndarray]:
    y_upper = _y_from_surface(upper, x_grid)
    y_lower = _y_from_surface(lower, x_grid)
    thickness = y_upper - y_lower
    camber = 0.5 * (y_upper + y_lower)
    return thickness.astype(float), camber.astype(float)


def compute_features_from_surfaces(
    upper: Sequence[Point] | Sequence[float],
    lower: Sequence[Point] | Sequence[float],
    x_grid: Sequence[float],
) -> np.ndarray:
    thickness, camber = compute_thickness_camber(upper, lower, x_grid)
    camber_centered = camber - float(np.mean(camber))
    return np.concatenate([thickness, camber_centered]).astype(float)
