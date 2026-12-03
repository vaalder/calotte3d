#!/usr/bin/env bash
# Opens Blender on one time step of a NetCDF file; navigate with the mouse, F12 renders the view.
# Examples:
#   ./explore.sh --file run.nc --year -12000
#   ./explore.sh --file run.nc --index 30 --zoom --exag 20
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
BLENDER="${BLENDER:-blender}"
FILE=""; YEAR=0; INDEX=""; ZOOM=""; EXAG=50

while [ $# -gt 0 ]; do
  case "$1" in
    --file)  FILE="$2"; shift 2 ;;
    --year)  YEAR="$2"; shift 2 ;;
    --index) INDEX="$2"; shift 2 ;;
    --exag)  EXAG="$2"; shift 2 ;;
    --zoom)  ZOOM="--zoom"; shift ;;
    -h|--help) sed -n '2,5p' "$0"; exit 0 ;;
    *) echo "unknown option: $1"; exit 1 ;;
  esac
done
[ -n "$FILE" ] || { echo "--file is required"; exit 1; }

ARGS=(--nc "$(realpath "$FILE")" --year "$YEAR" --exag "$EXAG" --crop -1)
[ -n "$INDEX" ] && ARGS+=(--index "$INDEX")
[ -n "$ZOOM" ] && ARGS+=("$ZOOM")

"$BLENDER" -P "$DIR/render_frame.py" -- "${ARGS[@]}"
