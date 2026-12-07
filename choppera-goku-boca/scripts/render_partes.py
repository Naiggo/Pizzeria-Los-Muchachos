"""Renders de piezas: armado, explotado y detalle de encastre.
Uso: python3 -I render_partes.py ARMADO_PKL OUT_PREFIX [explosion_mm]"""
import sys, os, pickle, subprocess, json, numpy as np, trimesh
here = os.path.dirname(os.path.abspath(__file__))
P = pickle.load(open(sys.argv[1], 'rb')); pre = os.path.abspath(sys.argv[2]); ex = float(sys.argv[3]) if len(sys.argv) > 3 else 45
pal = {1: [245, 245, 245], 2: [247, 193, 174], 3: [14, 70, 128], 4: [241, 192, 44], 5: [25, 25, 28]}
def glb(parts, name):
    ms = []
    for V, F, col in parts:
        c = np.zeros((len(F), 4), np.uint8)
        for k, p in pal.items(): c[col == k] = p + [255]
        m = trimesh.Trimesh(V, F, process=False); m.visual = trimesh.visual.ColorVisuals(m, face_colors=c); m.unmerge_vertices(); ms.append(m)
    trimesh.util.concatenate(ms).export(os.path.join(here, name))
order = ['base', 'torso', 'cabeza']
glb([P[k] for k in order], '_armado.glb')
exp = []
for i, k in enumerate(order):
    V, F, c = P[k]; V = V.copy(); V[:, 2] += i * ex; exp.append((V, F, c))
glb(exp, '_explotado.glb')
# detalle: torso (con bolsillo y nervios) + cabeza levantada, vistos desde arriba en angulo
V, F, c = P['cabeza']; V = V.copy(); V[:, 2] += 60
Vt, Ft, ct = P['torso']; zc = Vt[:, 2].max()
glb([(Vt, Ft, ct)], '_detalle_torso.glb')
Vh, Fh, ch = P['cabeza']; Vh = Vh.copy(); Vh[:, 2] = -Vh[:, 2]; Fh = Fh[:, ::-1]   # cabeza dada vuelta: se ve el macho
glb([(Vh, Fh, ch)], '_detalle_cabeza.glb')
jobs = [[pre + '_armado.png', 'f=_armado.glb&zup=1&a=30&el=12&z=1&ty=0'],
        [pre + '_explotado.png', 'f=_explotado.glb&zup=1&a=30&el=12&z=1&ty=0'],
        [pre + '_encastre_torso.png', 'f=_detalle_torso.glb&zup=1&a=20&el=60&z=1.6&ty=0.2'],
        [pre + '_encastre_cabeza.png', 'f=_detalle_cabeza.glb&zup=1&a=200&el=55&z=1.4&ty=0.25']]
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8767'], cwd=here, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    subprocess.run(['node', os.path.join(here, 'shot.js'), json.dumps(jobs), '8767'], cwd=here, check=True)
finally:
    srv.kill()
    for f in ('_armado.glb', '_explotado.glb', '_detalle_torso.glb', '_detalle_cabeza.glb'): os.remove(os.path.join(here, f))
