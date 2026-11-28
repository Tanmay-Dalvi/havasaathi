#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$HOME/.nvm/versions/node/v24.21.0/bin:$HOME/.local/bin:$PATH"

echo "==> Running backend Ruff lint & Pytest with coverage..."
cd "$ROOT_DIR/backend"
.venv/bin/ruff check app tests
.venv/bin/pytest --cov=app --cov-report=term-missing

echo "==> Running frontend typecheck, ESLint, Vitest, and production build..."
cd "$ROOT_DIR/frontend"
npm run typecheck
npm run lint
npm run test
npm run build

echo "==> All automated unit/integration/build checks passed."
