import math

from airfoilkit.geom import normalize_unit_chord, resample, split_upper_lower_selig, te_heal
from airfoilkit.naca import naca4


def _max_turning_angle(points):
    max_angle = 0.0
    for i in range(1, len(points) - 1):
        x0, y0 = points[i - 1]
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        v1x, v1y = x1 - x0, y1 - y0
        v2x, v2y = x2 - x1, y2 - y1
        n1 = math.hypot(v1x, v1y)
        n2 = math.hypot(v2x, v2y)
        if n1 == 0.0 or n2 == 0.0:
            continue
        dot = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (n1 * n2)))
        angle = math.degrees(math.acos(dot))
        max_angle = max(max_angle, angle)
    return max_angle


def test_pinch_blend_keeps_te_smooth():
    coords = naca4("4412", n_per_surface=120)
    pts = [(float(x), float(y)) for x, y in coords]
    pts = normalize_unit_chord(pts)
    pts = te_heal(pts, strategy="pinch_blend", blend_chord=0.05)
    pts = resample(pts, 200, 200)

    upper, _ = split_upper_lower_selig(pts)
    te_zone = [p for p in upper if p[0] >= 0.95]
    max_angle = _max_turning_angle(te_zone)

    assert max_angle < 0.5
