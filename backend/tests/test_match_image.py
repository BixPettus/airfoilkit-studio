import sqlite3
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from airfoilkit.image_extract import (
    extract_outline_from_plot,
    normalize_contour_to_unit_chord,
    reconstruct_surfaces,
)
from airfoilkit.match import match_airfoil
from airfoilkit.naca import naca4, naca4_dat_text
from airfoilkit.resolver import normalize_key
from app.main import app


def _render_airfoil(points: np.ndarray, width: int = 640, height: int = 360) -> bytes:
    image = np.full((height, width, 3), 255, dtype=np.uint8)
    margin = 40
    xs = points[:, 0]
    ys = points[:, 1]
    min_x, max_x = float(xs.min()), float(xs.max())
    min_y, max_y = float(ys.min()), float(ys.max())
    range_x = max(max_x - min_x, 1e-6)
    range_y = max(max_y - min_y, 1e-6)
    scale = min((width - 2 * margin) / range_x, (height - 2 * margin) / range_y)
    offset_x = margin - min_x * scale
    offset_y = margin + max_y * scale

    poly = []
    for x, y in points:
        px = int(round(x * scale + offset_x))
        py = int(round(offset_y - y * scale))
        poly.append([px, py])

    poly = np.array(poly, dtype=np.int32)
    cv2.polylines(image, [poly], isClosed=False, color=(0, 0, 0), thickness=2)

    # Add light axis lines to simulate plot background.
    cv2.line(image, (margin, height - margin), (width - margin, height - margin), (200, 200, 200), 1)
    cv2.line(image, (margin, margin), (margin, height - margin), (200, 200, 200), 1)

    success, encoded = cv2.imencode(".png", image)
    assert success
    return encoded.tobytes()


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


def test_match_airfoil_from_image(tmp_path):
    db_path = _build_temp_db(tmp_path)
    points = naca4("4412", n_per_surface=200, closed_te=True)
    image_bytes = _render_airfoil(points)

    contour = extract_outline_from_plot(image_bytes)
    contour_unit = normalize_contour_to_unit_chord(contour)
    xu, yu, xl, yl = reconstruct_surfaces(contour_unit, n=200)

    result = match_airfoil((xu, yu, xl, yl), top_k=3, db_path=Path(db_path), cache_path=tmp_path / "cache.npz")
    assert result["matches"]
    assert result["matches"][0]["key"] == normalize_key("NACA 4412")
    assert result["naca_fit"]["code"].isdigit()
    assert len(result["naca_fit"]["code"]) == 4


def test_match_airfoil_from_mirrored_image(tmp_path):
    db_path = _build_temp_db(tmp_path)
    points = naca4("4412", n_per_surface=200, closed_te=True)
    image_bytes = _render_airfoil(points)
    image = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    mirrored = cv2.flip(image, 1)
    success, encoded = cv2.imencode(".png", mirrored)
    assert success

    contour = extract_outline_from_plot(encoded.tobytes())
    contour_unit = normalize_contour_to_unit_chord(contour)
    xu, yu, xl, yl = reconstruct_surfaces(contour_unit, n=200)

    max_thickness_x = float(xu[int(np.argmax(yu - yl))])
    assert max_thickness_x <= 0.55

    result = match_airfoil((xu, yu, xl, yl), top_k=3, db_path=Path(db_path), cache_path=tmp_path / "cache.npz")
    assert result["matches"]
    assert result["matches"][0]["key"] == normalize_key("NACA 4412")


def test_match_invariant_to_vertical_shift(tmp_path):
    db_path = _build_temp_db(tmp_path)
    points = naca4("4412", n_per_surface=200, closed_te=True)
    shifted = points.copy()
    shifted[:, 1] += 0.05

    result = match_airfoil(
        [(float(x), float(y)) for x, y in shifted],
        top_k=3,
        db_path=Path(db_path),
        cache_path=tmp_path / "cache.npz",
    )

    assert result["matches"][0]["key"] == normalize_key("NACA 4412")
    assert abs(result["matches"][0]["alpha_y"] - 0.05) < 0.01


def test_normalize_contour_sets_te_y_zero():
    pts = naca4("0012", n_per_surface=50, closed_te=True)
    pts[:, 1] += 0.2
    contour = normalize_contour_to_unit_chord(pts)
    max_x = float(np.max(contour[:, 0]))
    te_mask = contour[:, 0] >= max_x - 1e-3
    te_y = float(np.mean(contour[te_mask, 1]))
    assert abs(te_y) < 1e-6


def test_match_endpoint_blank_image_returns_400(tmp_path, monkeypatch):
    db_path = _build_temp_db(tmp_path)
    monkeypatch.setenv("AIRFOIL_DB_PATH", db_path)

    blank = np.full((200, 400, 3), 255, dtype=np.uint8)
    success, encoded = cv2.imencode(".png", blank)
    assert success

    client = TestClient(app)
    response = client.post(
        "/api/airfoil/match",
        files={"image": ("blank.png", encoded.tobytes(), "image/png")},
    )
    assert response.status_code == 400
