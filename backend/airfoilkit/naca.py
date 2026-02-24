"""NACA 4-digit airfoil generator."""

from __future__ import annotations

import math
import re
from typing import List, Tuple

import numpy as np

from .io import export_dat

Point = Tuple[float, float]

_NACA4_RE = re.compile(r"^\s*(?:naca\s*)?(\d{4})\s*$", re.IGNORECASE)


def _parse_naca4_code(code: str) -> str:
    if not code:
        raise ValueError("code is required")
    match = _NACA4_RE.match(code)
    if match:
        return match.group(1)
    digits = re.sub(r"[^0-9]", "", code)
    if len(digits) == 4:
        return digits
    raise ValueError("Invalid NACA 4-digit code")


def naca4(code: str, n_per_surface: int, closed_te: bool = True) -> np.ndarray:
    digits = _parse_naca4_code(code)
    n = int(n_per_surface)
    if n < 2:
        raise ValueError("n_per_surface must be >= 2")

    m = int(digits[0]) / 100.0
    p = int(digits[1]) / 10.0
    t = int(digits[2:]) / 100.0

    theta = np.linspace(0.0, math.pi, n)
    x = 0.5 * (1.0 - np.cos(theta))

    a0 = 0.2969
    a1 = -0.1260
    a2 = -0.3516
    a3 = 0.2843
    a4 = -0.1036 if closed_te else -0.1015

    yt = 5.0 * t * (a0 * np.sqrt(x) + a1 * x + a2 * x**2 + a3 * x**3 + a4 * x**4)

    yc = np.zeros_like(x)
    dyc_dx = np.zeros_like(x)

    if m > 0.0 and p > 0.0:
        mask = x < p
        yc[mask] = m / (p**2) * (2.0 * p * x[mask] - x[mask] ** 2)
        dyc_dx[mask] = 2.0 * m / (p**2) * (p - x[mask])

        yc[~mask] = m / ((1.0 - p) ** 2) * (
            (1.0 - 2.0 * p) + 2.0 * p * x[~mask] - x[~mask] ** 2
        )
        dyc_dx[~mask] = 2.0 * m / ((1.0 - p) ** 2) * (p - x[~mask])

    theta_c = np.arctan(dyc_dx)

    xu = x - yt * np.sin(theta_c)
    yu = yc + yt * np.cos(theta_c)
    xl = x + yt * np.sin(theta_c)
    yl = yc - yt * np.cos(theta_c)

    upper = np.column_stack((xu, yu))[::-1]
    lower = np.column_stack((xl, yl))

    return np.vstack((upper, lower[1:]))


def naca4_dat_text(code: str, n_per_surface: int, closed_te: bool = True) -> str:
    digits = _parse_naca4_code(code)
    coords = naca4(digits, n_per_surface=n_per_surface, closed_te=closed_te)
    points: List[Point] = [(float(x), float(y)) for x, y in coords]
    return export_dat(f"NACA {digits}", points)
