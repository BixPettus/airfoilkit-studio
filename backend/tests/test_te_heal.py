from pathlib import Path

from airfoilkit.geom import normalize_unit_chord, te_heal
from airfoilkit.io import parse_dat


def test_te_heal_closes_gap_with_pinch_blend():
    dat_text = Path(__file__).resolve().parent / "fixtures" / "te_gap_example.dat"
    name, points = parse_dat(dat_text.read_text())
    points = normalize_unit_chord(points)
    healed = te_heal(points, strategy="pinch_blend", blend_chord=0.1)
    dx = healed[0][0] - healed[-1][0]
    dy = healed[0][1] - healed[-1][1]
    gap = (dx * dx + dy * dy) ** 0.5
    assert gap <= 1e-6
