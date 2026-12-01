#!/usr/bin/env bash
# Build the production frontend with the project-local Node 22.22.1.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export NVM_DIR="$ROOT/.cache/nvm"
if [ -s "$NVM_DIR/nvm.sh" ]; then
  # shellcheck disable=SC1091
  . "$NVM_DIR/nvm.sh"
  nvm use >/dev/null
else
  echo "error: project nvm not found at $NVM_DIR" >&2
  exit 1
fi
if [ "$(node -v)" != "v22.22.1" ]; then
  echo "error: expected Node v22.22.1, got $(node -v)" >&2
  exit 1
fi
if [ ! -d app/frontend/node_modules ]; then
  npm --prefix app/frontend ci --ignore-scripts --no-audit --no-fund --cache "$ROOT/.cache/npm"
fi
npm --prefix app/frontend run build
echo "built: $ROOT/app/frontend/dist/index.html"
