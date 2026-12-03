#!/usr/bin/env bash
# Installs netCDF4 into ./pylibs for Blender's bundled Python.
# Usage: ./install.sh        (Blender must be on the PATH, or set BLENDER=/path/to/blender)
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
BLENDER="${BLENDER:-blender}"

command -v "$BLENDER" >/dev/null || { echo "Blender not found ($BLENDER). Install it: sudo snap install blender --classic"; exit 1; }

PY="$("$BLENDER" -b --factory-startup --python-expr "import sys; print('PY=' + sys.executable)" 2>/dev/null | sed -n 's/^PY=//p')"
echo "Blender's Python: $PY"
"$PY" -m ensurepip --upgrade >/dev/null 2>&1 || true
"$PY" -m pip install --no-deps --target "$DIR/pylibs" netCDF4 cftime certifi
echo "OK: netCDF4 installed in $DIR/pylibs"
