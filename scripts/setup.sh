#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.nvm/versions/node/v24.21.0/bin:$HOME/.local/bin:$PATH"

echo "==> Setting up HawaSaathi in $ROOT_DIR"
mkdir -p "$ROOT_DIR/data"

if [ ! -f "$ROOT_DIR/.env" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "Created .env from .env.example (edit to add optional Gemini/Cloudflare keys)."
fi

echo "==> Installing Python backend dependencies..."
cd "$ROOT_DIR/backend"
if [ ! -d ".venv" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv .venv --python 3.13
  else
    python3 -m venv .venv
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python .venv/bin/python -r requirements.txt
else
  .venv/bin/pip install -r requirements.txt
fi

echo "==> Initializing SQLite database..."
.venv/bin/python -c "from app.database.session import SessionLocal, init_db; from app.services.seed import seed_initial_data; init_db(); db=SessionLocal(); seed_initial_data(db); db.close()"

echo "==> Installing frontend dependencies..."
cd "$ROOT_DIR/frontend"
npm install

echo "==> Setup complete."
