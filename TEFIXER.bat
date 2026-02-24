@echo off
setlocal

set "VENV_PY=.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
  where python >nul 2>nul
  if errorlevel 1 (
    where py >nul 2>nul
    if errorlevel 1 (
      echo [run] Python not found. Install Python 3.11+ and retry.
      exit /b 1
    ) else (
      set "PY=py -3"
    )
  ) else (
    set "PY=python"
  )
  echo [run] Creating virtual environment...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [run] Failed to create virtual environment.
    exit /b 1
  )
)

echo [run] Ensuring backend dependencies...
"%VENV_PY%" -m pip install -r backend\requirements-dev.txt
if errorlevel 1 (
  echo [run] Backend dependency install failed.
  exit /b 1
)

if not exist "frontend\node_modules" (
  echo [run] Installing frontend dependencies...
  pushd frontend
  npm install
  if errorlevel 1 (
    popd
    echo [run] Frontend dependency install failed.
    exit /b 1
  )
  popd
)

start "AirfoilKit Backend" cmd /k "cd /d backend && ..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
start "AirfoilKit Frontend" cmd /k "cd /d frontend && npm run dev"

echo [run] Started backend and frontend servers.
