@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo.
echo  Everafter - Family Photo Finder
echo  ================================
echo.

rem --- Python ---------------------------------------------------------------
where python >nul 2>nul
if errorlevel 1 (
  echo [X] Python was not found on PATH.
  echo     Install Python 3.11 or newer from https://www.python.org/downloads/
  echo     and tick "Add python.exe to PATH".
  pause
  exit /b 1
)

python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
if errorlevel 1 (
  echo [X] Python 3.11 or newer is required.
  python --version
  pause
  exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
  echo [1/5] Creating the Python environment...
  python -m venv backend\.venv
  if errorlevel 1 goto :fail
) else (
  echo [1/5] Python environment found.
)

echo [2/5] Installing backend packages...
backend\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r backend\requirements.txt
if errorlevel 1 goto :fail

rem --- Node -----------------------------------------------------------------
where node >nul 2>nul
if errorlevel 1 (
  echo [X] Node.js was not found on PATH.
  echo     Angular 22 needs Node 22.22.3+ or Node 24.15+.
  echo     Download the LTS from https://nodejs.org/
  pause
  exit /b 1
)

node -e "const v=process.versions.node.split('.').map(Number); const ok=(v[0]>24)||(v[0]===24&&v[1]>=15)||(v[0]===22&&(v[1]>22||(v[1]===22&&v[2]>=3))); process.exit(ok?0:1)"
if errorlevel 1 (
  echo [X] This Node version is too old for Angular 22:
  node --version
  echo     Install Node 24.15+ or 22.22.3+ from https://nodejs.org/
  pause
  exit /b 1
)

if not exist "frontend\node_modules" (
  echo [3/5] Installing the Angular UI packages - this can take a minute...
  pushd frontend
  call npm ci
  if errorlevel 1 (
    popd
    goto :fail
  )
  popd
) else (
  echo [3/5] Angular packages found.
)

if not exist "frontend\dist\frontend\browser\index.html" goto :build
if /I "%~1"=="rebuild" goto :build
echo [4/5] UI build found. Run "run.bat rebuild" after changing the UI.
goto :start

:build
echo [4/5] Building the Angular UI...
pushd frontend
call npm run build
if errorlevel 1 (
  popd
  goto :fail
)
popd

:start
echo [5/5] Starting Everafter at http://localhost:8000
echo       Press Ctrl+C to stop. Keep this window open.
echo.
start "" http://localhost:8000
cd backend
.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --log-level info
goto :eof

:fail
echo.
echo [!] Setup did not finish. Read the error above, then run this file again.
pause
exit /b 1
