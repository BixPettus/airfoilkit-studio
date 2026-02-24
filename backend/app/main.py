"""FastAPI app for airfoil transformations."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Literal, Optional

from fastapi import FastAPI, HTTPException, File, Form, UploadFile
from pydantic import BaseModel

from airfoilkit import (
    compute_metrics,
    export_dat,
    export_polyline_txt,
    normalize_unit_chord,
    parse_dat,
    resample,
    te_heal,
)
from airfoilkit.naca import naca4_dat_text
from airfoilkit.image_extract import (
    extract_outline_from_plot,
    normalize_contour_to_unit_chord,
    reconstruct_surfaces,
    selig_points_from_surfaces,
)
from airfoilkit.match import match_airfoil, match_from_pts
from airfoilkit.resolver import lookup_airfoil, parse_naca4_query

app = FastAPI()


class TransformOptions(BaseModel):
    te_strategy: Optional[Literal["none", "snap", "pinch_blend"]] = None
    snap_tol: Optional[float] = None
    blend_chord: Optional[float] = None
    points_upper: Optional[int] = None
    points_lower: Optional[int] = None
    cosine_spacing: Optional[bool] = None


class TransformRequest(BaseModel):
    name: Optional[str] = None
    dat_text: str
    preset: Optional[str] = None
    options: Optional[TransformOptions] = None


class MatchPointsRequest(BaseModel):
    dat_text: str
    top_k: Optional[int] = 10


DEFAULTS: Dict[str, object] = {
    "te_strategy": "none",
    "snap_tol": 1e-4,
    "blend_chord": 0.05,
    "points_upper": 200,
    "points_lower": 200,
    "cosine_spacing": True,
    "export_format": "dat",
    "export_ext": "dat",
    "close_loop": False,
}

PRESETS: Dict[str, Dict[str, object]] = {
    "CFD (ANSYS/Fluent)": {
        "te_strategy": "pinch_blend",
        "blend_chord": 0.05,
        "points_upper": 300,
        "points_lower": 300,
        "cosine_spacing": True,
        "export_format": "polyline_txt",
        "export_ext": "txt",
        "close_loop": True,
    },
    "CAD (Fusion 360)": {
        "te_strategy": "pinch_blend",
        "blend_chord": 0.05,
        "points_upper": 80,
        "points_lower": 80,
        "cosine_spacing": True,
        "export_format": "dat",
        "export_ext": "dat",
        "close_loop": False,
    },
    "XFOIL/XFLR5": {
        "te_strategy": "snap",
        "snap_tol": 1e-4,
        "points_upper": 200,
        "points_lower": 200,
        "cosine_spacing": True,
        "export_format": "dat",
        "export_ext": "dat",
        "close_loop": False,
    },
}


def get_db_path() -> Path:
    override = os.environ.get("AIRFOIL_DB_PATH")
    if override:
        return Path(override)
    repo_root = Path(__file__).resolve().parents[2]
    return repo_root / "backend" / "data" / "airfoils.sqlite"


def ensure_library_initialized(db_path: Path) -> None:
    if db_path.exists():
        return
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "bootstrap_uiuc.py"
    result = subprocess.run(
        [sys.executable, str(script_path), "--out", str(db_path)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 or not db_path.exists():
        detail = "Library not initialized (run bootstrap_uiuc.py)."
        if result.stderr:
            detail = f"{detail} {result.stderr.strip()}"
        raise RuntimeError(detail)


def resolve_options(preset: Optional[str], options: Optional[TransformOptions]) -> Dict[str, object]:
    resolved = dict(DEFAULTS)
    if preset:
        preset_values = PRESETS.get(preset)
        if preset_values:
            resolved.update(preset_values)
    if options:
        resolved.update(options.model_dump(exclude_none=True))
    points_upper = int(resolved["points_upper"])
    points_lower = int(resolved["points_lower"])
    if points_upper < 2 or points_lower < 2:
        raise ValueError("points per surface must be >= 2")
    resolved["points_upper"] = points_upper
    resolved["points_lower"] = points_lower
    return resolved


@app.get("/api/health")
async def health() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/api/airfoil/resolve")
async def resolve_airfoil(q: str) -> Dict[str, object]:
    if not q or not q.strip():
        raise HTTPException(status_code=400, detail="Query is required.")

    naca_code = parse_naca4_query(q)
    if naca_code:
        dat_text = naca4_dat_text(naca_code, n_per_surface=120, closed_te=True)
        return {"name": f"NACA {naca_code}", "dat_text": dat_text, "source": "generated:naca4"}

    db_path = get_db_path()
    try:
        result = lookup_airfoil(db_path, q)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=503,
            detail="Airfoil library not found. Run `python backend/scripts/bootstrap_uiuc.py`.",
        ) from exc

    if not result:
        raise HTTPException(status_code=404, detail="Airfoil not found.")

    name, dat_text, source = result
    return {"name": name, "dat_text": dat_text, "source": source or "uiuc"}


@app.post("/api/airfoil/transform")
async def transform(payload: TransformRequest) -> Dict[str, object]:
    try:
        name, points = parse_dat(payload.dat_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.name:
        name = payload.name

    points = normalize_unit_chord(points)

    try:
        opts = resolve_options(payload.preset, payload.options)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    points = te_heal(
        points,
        strategy=str(opts["te_strategy"]),
        snap_tol=float(opts["snap_tol"]),
        blend_chord=float(opts["blend_chord"]),
    )

    points = resample(points, int(opts["points_upper"]), int(opts["points_lower"]))
    metrics = compute_metrics(points)
    dat_text_out = export_dat(name, points)

    export_format = str(opts["export_format"])
    export_ext = str(opts["export_ext"])
    close_loop = bool(opts["close_loop"])

    if export_format == "polyline_txt":
        export_text_out = export_polyline_txt(points, close_loop=close_loop)
    elif export_format == "dat":
        export_text_out = dat_text_out
    else:
        raise HTTPException(status_code=400, detail="Unsupported export format.")

    return {
        "dat_text_out": dat_text_out,
        "metrics": metrics,
        "export_text_out": export_text_out,
        "export_ext": export_ext,
        "export_mime": "text/plain",
    }


@app.post("/api/airfoil/match")
async def match_from_image(
    image: UploadFile = File(...),
    top_k: int = Form(10),
) -> Dict[str, object]:
    if top_k < 1:
        raise HTTPException(status_code=400, detail="top_k must be >= 1.")

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Image file is required.")

    try:
        contour = extract_outline_from_plot(image_bytes)
        contour_unit = normalize_contour_to_unit_chord(contour)
        xu, yu, xl, yl = reconstruct_surfaces(contour_unit, n=200)
        points = selig_points_from_surfaces(xu, yu, xl, yl)
        metrics = compute_metrics(points)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db_path = get_db_path()
    try:
        ensure_library_initialized(db_path)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    try:
        result = match_airfoil((xu, yu, xl, yl), top_k=top_k, db_path=db_path)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=400,
            detail="Library not initialized (run bootstrap_uiuc.py).",
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    naca_fit = result.get("naca_fit")

    extracted_pts = [[float(x), float(y)] for x, y in points]

    return {
        "extracted": {"name": "extracted", "pts": extracted_pts, "metrics": metrics},
        "matches": result.get("matches", []),
        "naca_fit": naca_fit,
        "confidence": result.get("confidence", 0.0),
    }


@app.post("/api/airfoil/match_points")
async def match_from_points(payload: MatchPointsRequest) -> Dict[str, object]:
    if not payload.dat_text or not payload.dat_text.strip():
        raise HTTPException(status_code=400, detail="dat_text is required.")
    top_k = int(payload.top_k or 10)
    if top_k < 1:
        raise HTTPException(status_code=400, detail="top_k must be >= 1.")

    try:
        _, points = parse_dat(payload.dat_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db_path = get_db_path()
    try:
        ensure_library_initialized(db_path)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        result = match_from_pts(points, top_k=top_k, db_path=db_path)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    query = result.get("query", {})
    return {
        "extracted": {"name": "query", "pts": query.get("pts", []), "metrics": query.get("metrics", {})},
        "matches": result.get("matches", []),
        "naca_fit": result.get("naca_fit"),
        "confidence": result.get("confidence", 0.0),
    }
