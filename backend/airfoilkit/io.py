"""DAT format parsing and export helpers."""

from __future__ import annotations

import math
from typing import Iterable, List, Tuple

Point = Tuple[float, float]


def _floats_from_line(line: str) -> List[float]:
    cleaned = line.replace(",", " ").strip()
    if not cleaned:
        return []
    values: List[float] = []
    for token in cleaned.split():
        try:
            values.append(float(token))
        except ValueError:
            return []
    return values


def _looks_like_counts(values: List[float]) -> bool:
    if len(values) != 2:
        return False
    if any(v < 0 for v in values):
        return False
    if not all(float(v).is_integer() for v in values):
        return False
    if max(values) <= 1.5:
        return False
    return True


def _ensure_upper_order(upper: List[Point]) -> List[Point]:
    if len(upper) >= 2 and upper[0][0] < upper[-1][0]:
        return list(reversed(upper))
    return upper


def _ensure_lower_order(lower: List[Point]) -> List[Point]:
    if len(lower) >= 2 and lower[0][0] > lower[-1][0]:
        return list(reversed(lower))
    return lower


def _join_selig(upper: List[Point], lower: List[Point], tol: float = 1e-12) -> List[Point]:
    if not upper:
        return list(lower)
    if not lower:
        return list(upper)
    dx = upper[-1][0] - lower[0][0]
    dy = upper[-1][1] - lower[0][1]
    if (dx * dx + dy * dy) ** 0.5 <= tol:
        return upper + lower[1:]
    return upper + lower


def parse_dat(dat_text: str) -> Tuple[str, List[Point]]:
    """Parse Selig or Lednicer-ish DAT text into a name and point list."""
    if dat_text is None:
        raise ValueError("dat_text is required")

    lines = dat_text.splitlines()
    name = None
    points: List[Point] = []
    i = 0

    while i < len(lines):
        line = lines[i].strip()
        if not line:
            i += 1
            continue
        values = _floats_from_line(line)
        if len(values) >= 2:
            if not points and _looks_like_counts(values):
                n_upper, n_lower = int(values[0]), int(values[1])
                upper: List[Point] = []
                lower: List[Point] = []
                i += 1
                while i < len(lines) and len(upper) < n_upper:
                    values = _floats_from_line(lines[i])
                    if len(values) >= 2:
                        upper.append((values[0], values[1]))
                    i += 1
                while i < len(lines) and len(lower) < n_lower:
                    values = _floats_from_line(lines[i])
                    if len(values) >= 2:
                        lower.append((values[0], values[1]))
                    i += 1
                upper = _ensure_upper_order(upper)
                lower = _ensure_lower_order(lower)
                points = _join_selig(upper, lower)
                break
            points.append((values[0], values[1]))
            i += 1
            continue
        if name is None:
            name = line
        i += 1

    if name is None:
        name = "airfoil"
    if not points:
        raise ValueError("No coordinate data found in DAT")
    return name, points


def export_dat(name: str, points: Iterable[Point]) -> str:
    """Export airfoil coordinates to DAT text."""
    header = (name or "airfoil").strip() or "airfoil"
    lines = [header]
    for x, y in points:
        lines.append(f"{x:.6f} {y:.6f}")
    return "\n".join(lines) + "\n"


def export_polyline_txt(
    points: Iterable[Point],
    *,
    close_loop: bool = True,
    tol: float = 1e-9,
) -> str:
    """Export airfoil coordinates to ANSYS polyline text format."""
    pts = [(float(x), float(y)) for x, y in points]
    if close_loop and pts:
        first = pts[0]
        last = pts[-1]
        if math.hypot(first[0] - last[0], first[1] - last[1]) > tol:
            pts.append(first)

    lines = ["polyline=true"]
    for x, y in pts:
        lines.append(f"1 {x:.6f} {y:.6f}")
    return "\n".join(lines) + "\n"
