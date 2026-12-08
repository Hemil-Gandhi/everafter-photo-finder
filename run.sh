#!/usr/bin/env bash
# Everafter — start the whole app on one machine.
set -euo pipefail
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
PORT="${PORT:-8000}"

echo
echo " Everafter - Family Photo Finder"
echo " ==============================="
echo

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "[X] Python 3 was not found. Install Python 3.11+ first." >&2
  exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)'; then
  echo "[X] Python 3.11 or newer is required." >&2
  "$PYTHON" --version
  exit 1
fi

if [ ! -x "backend/.venv/bin/python" ]; then
  echo "[1/5] Creating the Python environment..."
  "$PYTHON" -m venv backend/.venv
else
  echo "[1/5] Python environment found."
fi

echo "[2/5] Installing backend packages..."
backend/.venv/bin/python -m pip install --disable-pip-version-check -q -r backend/requirements.txt

if ! command -v node >/dev/null 2>&1; then
  echo "[X] Node.js was not found. Angular 22 needs Node 22.22.3+ or 24.15+." >&2
  echo "    Download it from https://nodejs.org/" >&2
  exit 1
fi

if ! node -e 'const v=process.versions.node.split(".").map(Number); const ok=(v[0]>24)||(v[0]===24&&v[1]>=15)||(v[0]===22&&(v[1]>22||(v[1]===22&&v[2]>=3))); process.exit(ok?0:1)'; then
  echo "[X] This Node version is too old for Angular 22: $(node --version)" >&2
  echo "    Install Node 24.15+ or 22.22.3+." >&2
  exit 1
fi

if [ ! -d "frontend/node_modules" ]; then
  echo "[3/5] Installing the Angular UI packages - this can take a minute..."
  (cd frontend && npm ci)
else
  echo "[3/5] Angular packages found."
fi

if [ ! -f "frontend/dist/frontend/browser/index.html" ] || [ "${1:-}" = "rebuild" ]; then
  echo "[4/5] Building the Angular UI..."
  (cd frontend && npm run build)
else
  echo "[4/5] UI build found. Run './run.sh rebuild' after changing the UI."
fi

echo "[5/5] Starting Everafter at http://localhost:${PORT}"
echo "      Press Ctrl+C to stop."
echo
if command -v xdg-open >/dev/null 2>&1; then
  (sleep 2 && xdg-open "http://localhost:${PORT}") >/dev/null 2>&1 &
elif command -v open >/dev/null 2>&1; then
  (sleep 2 && open "http://localhost:${PORT}") >/dev/null 2>&1 &
fi

cd backend
exec .venv/bin/python -m uvicorn main:app --host 0.0.0.0 --port "${PORT}" --log-level info
