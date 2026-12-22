@echo off
setlocal EnableExtensions
cd /d "%~dp0"
if "%RFI_DEMO_PORT%"=="" (set "PORT=8765") else (set "PORT=%RFI_DEMO_PORT%")

set "PYLAUNCH="
where py >nul 2>&1 && set "PYLAUNCH=py"
if not defined PYLAUNCH (
  where python >nul 2>&1 && set "PYLAUNCH=python"
)
if not defined PYLAUNCH (
  echo Python 3.12 or newer is required. Install it from https://www.python.org/downloads/ and try again.
  exit /b 1
)

if "%PYLAUNCH%"=="py" (
  py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)"
) else (
  python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)"
)
if errorlevel 1 (
  echo Python 3.12 or newer is required.
  exit /b 1
)

if "%PYLAUNCH%"=="py" (
  py -3 -c "import pydantic" >nul 2>&1
) else (
  python -c "import pydantic" >nul 2>&1
)
if errorlevel 1 (
  echo Installing the pinned Pydantic requirement...
  if "%PYLAUNCH%"=="py" (
    py -3 -m pip install "pydantic>=2.10,<2.15"
  ) else (
    python -m pip install "pydantic>=2.10,<2.15"
  )
  if errorlevel 1 exit /b 1
)

echo Starting the Rocket Financial Integrity demonstration.
echo Synthetic data only. Eligibility is not approval. Nothing is paid.
if "%PYLAUNCH%"=="py" (
  py -3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:%PORT%/api/health', timeout=1)" >nul 2>&1
) else (
  python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:%PORT%/api/health', timeout=1)" >nul 2>&1
)
if not errorlevel 1 (
  echo Port %PORT% is already in use. Close the other demonstration, or set RFI_DEMO_PORT to a free port, then launch again.
  exit /b 1
)
set "PYTHONPATH=%CD%\src"
if "%PYLAUNCH%"=="py" (
  start "RFI Demo Server" /min py -3 -m rfi_demo --host 127.0.0.1 --port %PORT%
) else (
  start "RFI Demo Server" /min python -m rfi_demo --host 127.0.0.1 --port %PORT%
)

set "READY="
for /l %%I in (1,1,40) do (
  if "%PYLAUNCH%"=="py" (
    py -3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:%PORT%/api/health', timeout=1)" >nul 2>&1
  ) else (
    python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:%PORT%/api/health', timeout=1)" >nul 2>&1
  )
  if not errorlevel 1 (
    set "READY=1"
    goto :opened
  )
  timeout /t 1 /nobreak >nul
)

:opened
if not defined READY (
  echo The demonstration could not start. If the port is already in use, close the other copy and try again.
  exit /b 1
)
start "" "http://127.0.0.1:%PORT%/"
echo Open http://127.0.0.1:%PORT%/
echo Close the minimized server window to stop the demonstration.
endlocal
