#!/bin/bash
# Render every picture of the cards, then pack them. Usage: PYTHON=<python with bpy, numpy and pillow> art/render.sh <empty folder>
set -euo pipefail
cd "$(dirname "$0")"
OUT=$1; mkdir -p "$OUT"/{full,road,lab}
for l in day dusk night; do
  "$PYTHON" block.py $l:block,$l:water,$l:treeA,$l:treeB,$l:post 1600 40 "$OUT/full"
  "$PYTHON" riders.py $l:ahead,$l:behind,$l:pace,$l:grey 32 1600 16 "$OUT/road"
  "$PYTHON" lab.py $l:room,$l:tubes,$l:medal,$l:rider,$l:champion 16 1600 "$OUT/lab"
done
"$PYTHON" pack.py "$OUT"
