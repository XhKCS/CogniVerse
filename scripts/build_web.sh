#!/usr/bin/env bash
# Build the production frontend with the project-local Node 22.22.1.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export NVM_DIR="$ROOT/.cache/nvm"
mkdir -p "$ROOT/.cache"
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  git clone --depth 1 --branch v0.40.4 https://github.com/nvm-sh/nvm.git "$NVM_DIR"
fi
# shellcheck disable=SC1091
. "$NVM_DIR/nvm.sh"
nvm install 22.22.1 >/dev/null
nvm use 22.22.1 >/dev/null
if [ "$(node -v)" != "v22.22.1" ]; then
  echo "error: expected Node v22.22.1, got $(node -v)" >&2
  exit 1
fi
if [ ! -d app/frontend/node_modules ]; then
  if [ -f app/frontend/package-lock.json ]; then
    npm --prefix app/frontend ci --ignore-scripts --no-audit --no-fund --cache "$ROOT/.cache/npm"
  else
    npm --prefix app/frontend install --ignore-scripts --no-audit --no-fund --cache "$ROOT/.cache/npm"
  fi
fi
npm --prefix app/frontend run build
echo "built: $ROOT/app/frontend/dist/index.html"
