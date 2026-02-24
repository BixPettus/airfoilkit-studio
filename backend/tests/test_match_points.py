from pathlib import Path
import sqlite3

import numpy as np

from airfoilkit.match import match_from_pts
from airfoilkit.naca import naca4, naca4_dat_text
from airfoilkit.resolver import normalize_key


def _build_temp_db(tmp_path) -> str:
    db_path = tmp_path / "airfoils.sqlite"
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS airfoils (key TEXT PRIMARY KEY, name TEXT, dat_text TEXT, source TEXT)"
        )
        for code in ("4412", "0012", "2412"):
            dat_text = naca4_dat_text(code, n_per_surface=200, closed_te=True)
            conn.execute(
                "INSERT OR REPLACE INTO airfoils (key, name, dat_text, source) VALUES (?, ?, ?, ?)",
                (normalize_key(f"NACA {code}"), f"NACA {code}", dat_text, "uiuc"),
            )
        conn.commit()
    return str(db_path)


def test_match_points_shift_invariant(tmp_path):
    db_path = _build_temp_db(tmp_path)
    points = naca4("4412", n_per_surface=200, closed_te=True)
    shifted = points.copy()
    shifted[:, 1] += 0.05

    result = match_from_pts(
        [(float(x), float(y)) for x, y in shifted],
        top_k=3,
        db_path=Path(db_path),
        cache_path=tmp_path / "cache.npz",
    )

    assert result["matches"][0]["key"] == normalize_key("NACA 4412")
    assert abs(result["matches"][0]["alpha_y"]) < 0.01


def test_match_points_different_airfoil(tmp_path):
    db_path = _build_temp_db(tmp_path)
    points = naca4("0012", n_per_surface=200, closed_te=True)
    result = match_from_pts(
        [(float(x), float(y)) for x, y in points],
        top_k=3,
        db_path=Path(db_path),
        cache_path=tmp_path / "cache.npz",
    )

    assert result["matches"][0]["key"] == normalize_key("NACA 0012")
