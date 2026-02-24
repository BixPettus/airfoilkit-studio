import numpy as np

from airfoilkit.naca import naca4


def test_naca4_generator_basic():
    coords = naca4("4412", n_per_surface=50)

    assert coords.shape == (99, 2)
    assert abs(coords[0, 0] - 1.0) < 1e-6
    assert abs(coords[-1, 0] - 1.0) < 1e-6
    assert coords[:, 0].min() <= 1e-6
