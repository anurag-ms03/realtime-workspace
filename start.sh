#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$PROJECT_ROOT/backend"
FRONTEND_DIR="$PROJECT_ROOT/frontend"
PYTHON="$BACKEND_DIR/.venv/Scripts/python.exe"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker was not found. Install Docker Desktop, make sure it is running, and retry." >&2
  exit 1
fi

if ! command -v code >/dev/null 2>&1; then
  echo "The VS Code 'code' command was not found in PATH. Enable the VS Code shell command, then retry." >&2
  exit 1
fi

if [[ ! -x "$PYTHON" ]]; then
  echo "Backend Python environment not found at: $PYTHON" >&2
  echo "Create backend/.venv and install backend/requirements.txt, then retry." >&2
  exit 1
fi

if [[ ! -d "$FRONTEND_DIR/node_modules" ]]; then
  echo "Frontend dependencies are missing. Run 'npm install' in the frontend folder, then retry." >&2
  exit 1
fi

echo "Starting Docker services..."
cd "$PROJECT_ROOT"
docker compose up -d

echo "Opening the project in VS Code. Startup tasks will open integrated terminals."
code --new-window "$PROJECT_ROOT"

echo
echo "Frontend:   http://localhost:5173"
echo "API docs:   http://localhost:8000/docs"
echo "Flower:     http://localhost:5555"
echo "Prometheus: http://localhost:9090"
echo "Grafana:    http://localhost:3001 (admin / admin)"