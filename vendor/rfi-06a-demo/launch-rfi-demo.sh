#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
PORT="${RFI_DEMO_PORT:-8765}"

find_python() {
  if command -v python3 >/dev/null 2>&1; then
    echo python3
    return
  fi
  echo "Python 3.12 or newer is required. Install it from https://www.python.org/downloads/ and try again." >&2
  exit 1
}

PYTHON="$(find_python)"
if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo "Python 3.12 or newer is required. This computer has $("$PYTHON" -c 'import sys; print(sys.version.split()[0])')." >&2
  exit 1
fi

if ! "$PYTHON" -c 'import pydantic' >/dev/null 2>&1; then
  echo "Installing the pinned Pydantic requirement..."
  "$PYTHON" -m pip install 'pydantic>=2.10,<2.15'
fi

echo "Starting the Rocket Financial Integrity demonstration."
echo "Synthetic data only. Eligibility is not approval. Nothing is paid."
if "$PYTHON" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT}/api/health', timeout=1)" >/dev/null 2>&1; then
  echo "Port ${PORT} is already in use. Close the other demonstration, or set RFI_DEMO_PORT to a free port, then launch again." >&2
  exit 1
fi
export PYTHONPATH="$PWD/src${PYTHONPATH:+:$PYTHONPATH}"
"$PYTHON" -m rfi_demo --host 127.0.0.1 --port "$PORT" &
SERVER_PID=$!

cleanup() {
  if kill -0 "$SERVER_PID" >/dev/null 2>&1; then
    kill "$SERVER_PID" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

for _ in $(seq 1 40); do
  if "$PYTHON" -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${PORT}/api/health', timeout=1)" >/dev/null 2>&1; then
    break
  fi
  if ! kill -0 "$SERVER_PID" >/dev/null 2>&1; then
    echo "The demonstration could not start. If the port is already in use, close the other copy and try again." >&2
    exit 1
  fi
  sleep 0.25
done

URL="http://127.0.0.1:${PORT}/"
if command -v open >/dev/null 2>&1; then
  open "$URL"
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open "$URL" >/dev/null 2>&1 || true

fi
echo "Open $URL"
echo "Press Ctrl+C to stop."
wait "$SERVER_PID"
