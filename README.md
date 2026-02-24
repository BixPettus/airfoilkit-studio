# AirfoilKit Studio

Local-first airfoil geometry tooling for normalization, trailing-edge repair, matching, and export.

## What It Does

- Parses user-provided `.dat` airfoil coordinates (Selig/Lednicer-ish formats).
- Normalizes to unit chord and heals trailing edge gaps (`none`, `snap`, `pinch_blend`).
- Resamples upper/lower surfaces with cosine spacing.
- Exports transformed output as `.dat` or ANSYS polyline `.txt`.
- Resolves airfoil IDs from a local library (UIUC archive indexed into SQLite).
- Matches unknown airfoils from:
  - image screenshots (`/api/airfoil/match`)
  - pasted/uploaded points (`/api/airfoil/match_points`)

## Repository Layout

- `backend/` Python package (`airfoilkit`) + FastAPI service (`app/main.py`)
- `frontend/` React + Vite + TypeScript SPA
- `backend/tests/` backend regression and API tests
- `frontend/src/__tests__/` frontend utility tests

## Prerequisites

- Python 3.11+
- Node.js 18+
- npm

## Quick Start (Windows)

Use the launcher:

```bat
TEFIXER.bat
```

This bootstraps the virtualenv, installs backend/frontend deps, and opens:

- backend: `http://127.0.0.1:8000`
- frontend: `http://127.0.0.1:5173`

## Manual Setup

### 1) Install backend deps

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

### 2) Install frontend deps

```powershell
cd frontend
npm install
cd ..
```

### 3) Run backend

```powershell
cd backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### 4) Run frontend

```powershell
cd frontend
npm run dev
```

## API Endpoints

- `GET /api/health`
- `GET /api/airfoil/resolve?q=<id|naca-code>`
- `POST /api/airfoil/transform`
- `POST /api/airfoil/match`
- `POST /api/airfoil/match_points`

## Tests and Build

### Backend tests

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest
```

### Frontend tests

```powershell
cd frontend
npm test
```

### Frontend production build

```powershell
cd frontend
npm run build
```

## Data Policy

- No scraping/crawling bypass behavior is implemented.
- Inputs are user-provided files/text and open datasets loaded through explicit bootstrap/manual steps.
