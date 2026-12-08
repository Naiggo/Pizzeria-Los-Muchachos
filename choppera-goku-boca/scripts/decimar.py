"""Decima la malla pintada conservando exactos los bordes de color.
Uso: python3 -I decimar.py MESH_PKL OUT_PKL [caras=300000]
Las caras que tocan un borde de color no se tocan (los bordes de letras, escudo, ojos y cierre quedan identicos);
el resto se simplifica con colapso de aristas cuadrico (pymeshlab). El color de cada cara se toma de la cara
densa mas cercana."""
import sys, pickle, numpy as np
import pymeshlab as ml, trimesh
from scipy.spatial import cKDTree

src, out = sys.argv[1], sys.argv[2]; target = int(sys.argv[3]) if len(sys.argv) > 3 else 300000
v, f, col = pickle.load(open(src, 'rb'))
nv = len(v)
# vertices en borde de color: los que tienen caras de mas de un color
vmin = np.full(nv, 99, np.int16); vmax = np.zeros(nv, np.int16)
for k in range(3):
    np.minimum.at(vmin, f[:, k], col); np.maximum.at(vmax, f[:, k], col)
bvert = vmin != vmax
lock = bvert[f].any(1)
print('caras %d, en borde de color %d (quedan intactas)' % (len(f), lock.sum()))
q = np.where(lock, 0.0, 1.0)
ms2 = ml.MeshSet(); ms2.add_mesh(ml.Mesh(vertex_matrix=v.astype(np.float64), face_matrix=f.astype(np.int32), f_scalar_array=q))
ms2.compute_selection_by_condition_per_face(condselect='fq > 0.5')
ms2.meshing_decimation_quadric_edge_collapse(targetfacenum=max(target - int(lock.sum()), 20000), selected=True, preservetopology=True, preservenormal=True,
                                             preserveboundary=True, optimalplacement=True, planarquadric=True, qualitythr=0.4)
r = ms2.current_mesh()
V2 = r.vertex_matrix(); F2 = r.face_matrix().astype(np.int64)
tm = trimesh.Trimesh(V2, F2, process=False)
C2 = tm.triangles_center
dense_c = v[f].mean(1)
_, j = cKDTree(dense_c).query(C2, workers=-1)
col2 = col[j].astype(col.dtype)
print('resultado: %d caras, estanca %s, colores %s' % (len(F2), tm.is_watertight, np.bincount(col2)))
pickle.dump((V2, F2, col2), open(out, 'wb'))
