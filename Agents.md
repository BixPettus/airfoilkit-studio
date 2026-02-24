# Codex Instructions (AirfoilKit Studio)

You are operating in a fresh repo. Create the full project scaffold.

## Non-negotiables
- Do NOT implement scraping/crawling that bypasses any site interface or terms.
- Use only:
  1) user-provided .dat text/files
  2) open datasets bundled into repo as fixtures or downloaded via user-approved manual steps
- Keep everything deterministic and testable. Add automated tests for geometry functions.

## Target architecture
Monorepo:
- backend/ (Python package + FastAPI)
- frontend/ (React/Vite/TS UI)
- shared/ (optional docs/specs)

## Backend requirements
- Python package `airfoilkit` with:
  - parse_dat() for Selig/Lednicer-ish .dat
  - normalize_unit_chord()
  - split upper/lower
  - trailing edge heal strategies:
    - none
    - snap (only if small gap)
    - pinch_blend (blend last N% chord to close smoothly)
  - resample surfaces (cosine spacing)
  - export .dat
- FastAPI endpoints:
  - POST /api/airfoil/transform  {name?, dat_text, preset, options} -> {dat_text_out, metrics}
  - GET  /api/health
- Metrics returned: point_count, te_gap, te_thickness, max_thickness_pct (approx), max_camber_pct (approx)

## Frontend requirements
- Single-page UI:
  - left: paste/upload .dat
  - center: plot preview (2D)
  - right: preset dropdown + sliders (TE closure, blend chord %, points per surface)
  - export button downloads .dat result
- No heavy chart libs unless needed; keep it simple.

## Presets
- "CFD (ANSYS/Fluent)": TE=pinch_blend, points=300/300, cosine spacing
- "CAD (Fusion 360)": TE=pinch_blend, points=80/80, optional simplification note (future)
- "XFOIL/XFLR5": TE=snap (if tiny), points=200/200

## Tests (must pass)
- Provide a fixture .dat with intentional TE gap; assert TE is closed within tolerance after heal.
- Assert resample returns exact N points per surface, monotonic x per surface, and no duplicate consecutive points.
- Assert export produces correct header + coordinate lines.

## Process rules
- Start with Ask Mode: propose tree + milestones + test plan. Then implement. :contentReference[oaicite:3]{index=3}
- Write prompts/issues like a GitHub issue: file paths, acceptance criteria, commands to run. :contentReference[oaicite:4]{index=4}
