from pathlib import Path

from airfoilkit.geom import normalize_unit_chord, resample, split_upper_lower_selig
from airfoilkit.io import parse_dat


def _is_monotonic(values, increasing=True):
    if increasing:
        return all(values[i] <= values[i + 1] + 1e-12 for i in range(len(values) - 1))
    return all(values[i] >= values[i + 1] - 1e-12 for i in range(len(values) - 1))


def test_resample_surface_counts_and_ordering():
    dat_text = Path(__file__).resolve().parent / "fixtures" / "te_gap_example.dat"
    _, points = parse_dat(dat_text.read_text())
    points = normalize_unit_chord(points)
    resampled = resample(points, 40, 40)
    upper, lower = split_upper_lower_selig(resampled)

    assert len(upper) == 40
    assert len(lower) == 40

    upper_x = [p[0] for p in upper]
    lower_x = [p[0] for p in lower]

    assert _is_monotonic(upper_x, increasing=False)
    assert _is_monotonic(lower_x, increasing=True)

    for surface in (upper, lower):
        for i in range(len(surface) - 1):
            assert surface[i] != surface[i + 1]
