#!/usr/bin/env bash
# Regenera la choppera con otras medidas de vaso. Ejemplo:
#   scripts/regenerar.sh --boca 85 --base 70 --alto 140 --alto-max 245 -o choppera_goku_boca_vaso.3mf
# Opciones de vaso: --boca --base --alto --sobresale(8) --holgura(0.75) --piso(4) --pared(2.5)
# Escala: --alto-max MM (fija el alto e infla el cuerpo si falta pared) | --escala S | --proporcion uniforme
#         --solo-calculo (solo informa escala y medidas)
# Requisitos: pip install trimesh manifold3d shapely scipy pillow rtree numpy
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
SRC="$ROOT/20261207_204632_choppera-goku-boca_dd6b"
OUT="$ROOT/choppera_goku_boca_vaso.3mf"; ARGS=()
while [ $# -gt 0 ]; do case "$1" in -o) OUT="$2"; shift 2;; *) ARGS+=("$1"); shift;; esac; done
CACHE="${TMPDIR:-/tmp}/choppera_cache"; mkdir -p "$CACHE"
if [ ! -f "$CACHE/mesh_final.pkl" ]; then
  rm -rf "$CACHE/meta" && mkdir -p "$CACHE/meta" && (cd "$CACHE/meta" && unzip -q -o "$SRC/multicolor/model.3mf")
  python3 -I "$HERE/load3mf.py" "$CACHE/meta/3D/Objects/object_1.model" "$CACHE/mesh.pkl"
  python3 -I "$HERE/facetex.py" "$SRC/textured/model.glb" "$CACHE/facetex.pkl"
  python3 -I "$HERE/paint_final.py" "$CACHE/mesh.pkl" "$CACHE/facetex.pkl" "$HERE/crest.png" "$CACHE/mesh_final.pkl"
  rm -f "$CACHE/meta/3D/Objects/object_1.model"
fi
python3 -I "$HERE/build_choppera.py" "$CACHE/mesh_final.pkl" "$CACHE/meta" "$OUT" "${ARGS[@]}"
rm -f "${OUT%.3mf}.pkl"
