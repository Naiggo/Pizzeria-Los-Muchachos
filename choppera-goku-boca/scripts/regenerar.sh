#!/usr/bin/env bash
# Regenera la choppera con otras medidas de vaso. Ejemplo:
#   scripts/regenerar.sh --boca 85 --base 70 --alto 140 --alto-max 245 -o choppera_goku_boca_vaso.3mf
# Opciones de vaso: --boca --base --alto --sobresale(8) --holgura(0.75) --piso(4) --pared(2.5)
# Escala: --alto-max MM (fija el alto e infla el cuerpo si falta pared) | --escala S | --proporcion uniforme
#         --solo-calculo (solo informa escala y medidas)
# Una pieza por color (sin cambios de filamento):
#   scripts/regenerar.sh --alto-max 245 --por-color --suavizado 1.0 -o choppera_goku_boca_por_color.3mf
#   (unos 13 min con 4 nucleos; para iterar, PC_STAGE=etapa.pkl guarda la etapa estructural y
#    PC_RESUME=etapa.pkl la retoma: unos 7 min)
#   opciones: --pared-color(4.8) --voxel(0.5) --suavizado(0.8) --inlay-prof(2) --juego(0.12 por lado)
#             --ancho-min(2) --area-min(3) --perno-d(3.5) --perno-holgura(0.2) --perno-largo(4)
#             --parche-prof(2.5) --parche-relieve(0.6) --isla-min(15 mm2) --unir-mm(5) --cono(50)
#             --unir-zapa(20) --cono-zapa(60) --lado-min(4) --puente-alto(0.8) --puente-ancho(2.5)
#   sale: el 3MF de proyecto (placas por color), una carpeta con un 3MF por pieza, reporte.json y armado.pkl;
#   renders: python3 -I scripts/render_color.py choppera_goku_boca_por_color/armado.pkl renders/por_color
#   guia:    python3 -I scripts/guia_color.py choppera_goku_boca_por_color/reporte.json GUIA_ARMADO.md \
#              choppera_goku_boca_por_color.3mf choppera_goku_boca_por_color renders/por_color
#   --caras N  simplifica la malla a ~N caras antes de armar (default 300000; 0 = malla densa)
# Requisitos extra: pip install scikit-image pymeshlab (pymeshlab necesita libopengl0)
# Requisitos: pip install trimesh manifold3d shapely scipy pillow rtree numpy
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(dirname "$HERE")"
SRC="$ROOT/20261207_204632_choppera-goku-boca_dd6b"
OUT="$ROOT/choppera_goku_boca_vaso.3mf"; ARGS=(); CARAS=300000
while [ $# -gt 0 ]; do case "$1" in -o) OUT="$2"; shift 2;; --caras) CARAS="$2"; shift 2;; *) ARGS+=("$1"); shift;; esac; done
CACHE="${TMPDIR:-/tmp}/choppera_cache"; mkdir -p "$CACHE"
if [ ! -f "$CACHE/mesh_final.pkl" ]; then
  rm -rf "$CACHE/meta" && mkdir -p "$CACHE/meta" && (cd "$CACHE/meta" && unzip -q -o "$SRC/multicolor/model.3mf")
  python3 -I "$HERE/load3mf.py" "$CACHE/meta/3D/Objects/object_1.model" "$CACHE/mesh.pkl"
  python3 -I "$HERE/facetex.py" "$SRC/textured/model.glb" "$CACHE/facetex.pkl"
  python3 -I "$HERE/paint_final.py" "$CACHE/mesh.pkl" "$CACHE/facetex.pkl" "$HERE/crest.png" "$CACHE/mesh_final.pkl"
  rm -f "$CACHE/meta/3D/Objects/object_1.model"
fi
MESH="$CACHE/mesh_final.pkl"
if [ "$CARAS" != "0" ]; then   # malla simplificada (bordes de color intactos); --caras 0 usa la malla densa
  [ -f "$CACHE/mesh_final_$CARAS.pkl" ] || python3 -I "$HERE/decimar.py" "$MESH" "$CACHE/mesh_final_$CARAS.pkl" "$CARAS"
  MESH="$CACHE/mesh_final_$CARAS.pkl"
fi
python3 -I "$HERE/build_choppera.py" "$MESH" "$CACHE/meta" "$OUT" "${ARGS[@]}"
rm -f "${OUT%.3mf}.pkl"
