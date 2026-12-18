#!/usr/bin/env bash
# Prepare the official CROHME SymLG converter and LgEval toolchain in .cache.
# Requirements: git, uv, pandoc and Perl XML::LibXML.
# Ubuntu example: sudo apt-get update && sudo apt-get install -y pandoc libxml-libxml-perl
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
OFFICIAL="$ROOT/.cache/phase1/official"
LGEVAL="$OFFICIAL/lgeval"

if ! command -v pandoc >/dev/null 2>&1; then
  echo "error: pandoc not found. Install pandoc first (e.g. sudo apt-get install -y pandoc libxml-libxml-perl)." >&2
  exit 1
fi
if ! perl -MXML::LibXML -e 1 >/dev/null 2>&1; then
  echo "error: Perl XML::LibXML not found. Install it first (e.g. sudo apt-get install -y libxml-libxml-perl)." >&2
  exit 1
fi

mkdir -p "$OFFICIAL"
if [ ! -d "$LGEVAL/.git" ]; then
  git clone https://gitlab.com/dprl/lgeval.git "$LGEVAL"
fi
git -C "$LGEVAL" checkout c94f6dd2d965bb8faabf0680d1a4fde7761d76cc
if [ ! -d "$LGEVAL/msg_debug/.git" ]; then
  git clone https://gitlab.com/dprl/msg_debug.git "$LGEVAL/msg_debug"
fi
git -C "$LGEVAL/msg_debug" checkout dbadd74ef1f6c06129e0361be03d47a7ceab7c43
python3 scripts/fetch_convert2symlg.py

UV="${UV_BIN:-uv}"
if [ ! -x "$OFFICIAL/.venv/bin/python" ]; then
  "$UV" venv --python 3.12 "$OFFICIAL/.venv"
fi
"$UV" pip install --python "$OFFICIAL/.venv/bin/python" -r "$LGEVAL/requirements.txt"
echo "Official SymLG tools ready in $OFFICIAL"
