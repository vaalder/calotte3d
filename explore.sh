#!/usr/bin/env bash
# Opens a NetCDF file in Blender with an ncview-like side panel (variable, time step, range, colour map).
# Examples:
#   ./explore.sh run.nc
#   ./explore.sh run.nc --zoom --year -12000 --var Hdot
# Any option of render_frame.py can be added (see: blender -b -P render_frame.py -- --nc x --help).
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
BLENDER="${BLENDER:-blender}"
FILE=""; ARGS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --file) FILE="$2"; shift 2 ;;
    -h|--help) sed -n '2,6p' "$0"; exit 0 ;;
    *) if [ -z "$FILE" ] && [ -f "$1" ]; then FILE="$1"; else ARGS+=("$1"); fi; shift ;;
  esac
done
[ -n "$FILE" ] || { echo "usage: ./explore.sh run.nc [options]"; exit 1; }

"$BLENDER" -P "$DIR/render_frame.py" -- --nc "$(realpath "$FILE")" --crop -1 "${ARGS[@]}"
