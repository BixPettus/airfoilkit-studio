"""Airfoil matching utilities."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np

from .features import (
    compute_features_from_surfaces,
    compute_thickness_camber,
    cosine_spacing,
    surfaces_from_points,
)
from .geom import normalize_unit_chord, resample
from .io import parse_dat
from .naca import naca4
from .points_normalize import normalize_and_resample
from .metrics import compute_metrics

Point = Tuple[float, float]


@dataclass
class LibraryCache:
    keys: List[str]
    names: List[str]
    vectors: np.ndarray
    thickness: np.ndarray
    camber: np.ndarray
    x_grid: np.ndarray


_LIB_CACHE: Optional[LibraryCache] = None
_LIB_CACHE_KEY: Optional[Tuple[str, int]] = None


def _cache_paths(db_path: Path, cache_path: Optional[Path]) -> Tuple[Path, Path]:
    cache = cache_path or db_path.with_name("airfoil_features.npz")
    mapping = cache.with_suffix(".json")
    return cache, mapping


def _save_cache(cache: LibraryCache, cache_path: Path, mapping_path: Path) -> None:
    np.savez(
        cache_path,
        vectors=cache.vectors,
        thickness=cache.thickness,
        camber=cache.camber,
        keys=np.asarray(cache.keys),
        names=np.asarray(cache.names),
        x_grid=cache.x_grid,
    )
    mapping = {key: name for key, name in zip(cache.keys, cache.names)}
    mapping_path.write_text(json.dumps(mapping, indent=2, sort_keys=True))


def _load_cache(cache_path: Path, mapping_path: Path) -> LibraryCache:
    with np.load(cache_path, allow_pickle=False) as data:
        if "thickness" not in data or "camber" not in data:
            raise ValueError("Cache missing thickness/camber arrays.")
        keys = [str(k) for k in data["keys"].tolist()]
        names = [str(n) for n in data["names"].tolist()] if "names" in data else []
        if not names and mapping_path.exists():
            mapping = json.loads(mapping_path.read_text())
            names = [mapping.get(key, key) for key in keys]
        vectors = np.asarray(data["vectors"], dtype=float)
        thickness = np.asarray(data["thickness"], dtype=float)
        camber = np.asarray(data["camber"], dtype=float)
        x_grid = np.asarray(data["x_grid"], dtype=float)
    return LibraryCache(
        keys=keys,
        names=names,
        vectors=vectors,
        thickness=thickness,
        camber=camber,
        x_grid=x_grid,
    )


def build_or_load_library_cache(
    db_path: Path,
    cache_path: Optional[Path] = None,
    *,
    n_points: int = 200,
) -> LibraryCache:
    if not db_path.exists():
        raise FileNotFoundError(str(db_path))

    cache_key = (str(db_path), int(n_points))
    global _LIB_CACHE, _LIB_CACHE_KEY
    if _LIB_CACHE is not None and _LIB_CACHE_KEY == cache_key:
        return _LIB_CACHE

    cache_path, mapping_path = _cache_paths(db_path, cache_path)
    if cache_path.exists() and mapping_path.exists():
        try:
            cache = _load_cache(cache_path, mapping_path)
            _LIB_CACHE = cache
            _LIB_CACHE_KEY = cache_key
            return cache
        except ValueError:
            try:
                cache_path.unlink(missing_ok=True)
            except PermissionError:
                pass
            try:
                mapping_path.unlink(missing_ok=True)
            except PermissionError:
                pass

    x_grid = cosine_spacing(int(n_points))
    keys: List[str] = []
    names: List[str] = []
    vectors: List[np.ndarray] = []
    thickness_rows: List[np.ndarray] = []
    camber_rows: List[np.ndarray] = []

    with sqlite3.connect(db_path) as conn:
        rows = conn.execute(
            "SELECT key, name, dat_text FROM airfoils ORDER BY key",
        ).fetchall()

    for key, name, dat_text in rows:
        if not dat_text:
            continue
        try:
            _, points = parse_dat(dat_text)
            points = normalize_unit_chord(points)
            points = resample(points, int(n_points), int(n_points))
            yu, yl = surfaces_from_points(points, x_grid)
            thickness, camber = compute_thickness_camber(yu, yl, x_grid)
            vector = compute_features_from_surfaces(yu, yl, x_grid)
        except Exception:
            continue
        keys.append(str(key))
        names.append(str(name) if name else str(key))
        vectors.append(vector)
        thickness_rows.append(thickness)
        camber_rows.append(camber)

    if not vectors:
        raise ValueError("Library not initialized (run bootstrap_uiuc.py).")

    vector_matrix = np.vstack(vectors)
    thickness_matrix = np.vstack(thickness_rows)
    camber_matrix = np.vstack(camber_rows)
    cache = LibraryCache(
        keys=keys,
        names=names,
        vectors=vector_matrix,
        thickness=thickness_matrix,
        camber=camber_matrix,
        x_grid=x_grid,
    )
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        _save_cache(cache, cache_path, mapping_path)
    except PermissionError:
        pass
    _LIB_CACHE = cache
    _LIB_CACHE_KEY = cache_key
    return cache


def _score_with_alpha(
    thickness_q: np.ndarray,
    camber_q: np.ndarray,
    thickness_i: np.ndarray,
    camber_i: np.ndarray,
    w_thickness: float,
    w_camber: float,
) -> Tuple[float, float]:
    alpha = float(np.mean(camber_q - camber_i))
    diff_t = thickness_q - thickness_i
    diff_c = camber_q - (camber_i + alpha)
    score = float(w_thickness * np.linalg.norm(diff_t) + w_camber * np.linalg.norm(diff_c))
    return score, alpha


def _naca_fit(
    thickness_q: np.ndarray,
    camber_q: np.ndarray,
    x_grid: np.ndarray,
    *,
    w_thickness: float,
    w_camber: float,
) -> Tuple[str, float, float]:
    best_code = "0000"
    best_score = float("inf")
    best_alpha = 0.0
    n_per_surface = len(x_grid)
    for m in range(0, 10):
        for p in range(1, 10):
            for t in range(6, 19):
                code = f"{m}{p}{t:02d}"
                points = naca4(code, n_per_surface=n_per_surface, closed_te=True)
                yu, yl = surfaces_from_points(points, x_grid)
                thickness_i, camber_i = compute_thickness_camber(yu, yl, x_grid)
                score, alpha = _score_with_alpha(thickness_q, camber_q, thickness_i, camber_i, w_thickness, w_camber)
                if score < best_score:
                    best_score = score
                    best_code = code
                    best_alpha = alpha
    return best_code, best_score, best_alpha


def match_airfoil(
    extracted_pts: Sequence[Point] | Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray],
    *,
    top_k: int = 10,
    db_path: Path,
    cache_path: Optional[Path] = None,
    w_thickness: float = 1.0,
    w_camber: float = 0.5,
    n_points: int = 200,
) -> Dict[str, object]:
    cache = build_or_load_library_cache(db_path, cache_path, n_points=n_points)
    x_grid = cache.x_grid

    if isinstance(extracted_pts, tuple) and len(extracted_pts) == 4:
        _, y_upper, _, y_lower = extracted_pts
        thickness_q, camber_q = compute_thickness_camber(y_upper, y_lower, x_grid)
    else:
        yu, yl = surfaces_from_points(extracted_pts, x_grid)
        thickness_q, camber_q = compute_thickness_camber(yu, yl, x_grid)

    diff_t = cache.thickness - thickness_q[None, :]
    l2_t = np.linalg.norm(diff_t, axis=1)
    alpha = np.mean(camber_q[None, :] - cache.camber, axis=1)
    diff_c = camber_q[None, :] - (cache.camber + alpha[:, None])
    l2_c = np.linalg.norm(diff_c, axis=1)
    scores = w_thickness * l2_t + w_camber * l2_c

    order = np.argsort(scores)
    top_k = max(1, min(int(top_k), len(order)))
    matches = []
    for idx in order[:top_k]:
        matches.append(
            {
                "key": cache.keys[int(idx)],
                "name": cache.names[int(idx)],
                "score": float(scores[int(idx)]),
                "alpha_y": float(alpha[int(idx)]),
                "source": "uiuc",
            }
        )

    naca_code, naca_score, naca_alpha = _naca_fit(
        thickness_q,
        camber_q,
        x_grid,
        w_thickness=w_thickness,
        w_camber=w_camber,
    )

    confidence = 0.0
    if len(order) >= 2:
        score1 = float(scores[int(order[0])])
        score2 = float(scores[int(order[1])])
        if score2 > 0:
            confidence = 1.0 - min(1.0, score1 / score2)
            confidence = max(0.0, min(1.0, confidence))

    return {
        "matches": matches,
        "naca_fit": {
            "code": naca_code,
            "score": float(naca_score),
            "alpha_y": float(naca_alpha),
            "key": f"naca{naca_code}",
            "name": f"NACA {naca_code}",
            "source": "generated:naca4fit",
        },
        "confidence": float(confidence),
        "x_grid": x_grid,
    }


def match_from_pts(
    query_pts: Sequence[Point],
    *,
    top_k: int = 10,
    db_path: Path,
    cache_path: Optional[Path] = None,
    n_points: int = 200,
    w_thickness: float = 1.0,
    w_camber: float = 0.5,
) -> Dict[str, object]:
    pts = normalize_and_resample(query_pts, n_points)
    metrics = compute_metrics(pts)

    x_grid = cosine_spacing(int(n_points))
    yu, yl = surfaces_from_points(pts, x_grid)

    result = match_airfoil(
        (x_grid, yu, x_grid, yl),
        top_k=top_k,
        db_path=db_path,
        cache_path=cache_path,
        w_thickness=w_thickness,
        w_camber=w_camber,
        n_points=n_points,
    )

    query_out = {"pts": [[float(x), float(y)] for x, y in pts], "metrics": metrics}

    return {
        "query": query_out,
        "matches": result.get("matches", []),
        "confidence": result.get("confidence", 0.0),
        "naca_fit": result.get("naca_fit"),
    }
