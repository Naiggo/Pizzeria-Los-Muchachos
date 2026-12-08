"""Renders de la version por color (three.js + Playwright).
Uso: python3 -I render_color.py PIEZAS_PKL OUT_PREFIX
PIEZAS_PKL: dict con 'piezas': lista de dict(nombre, V, F, color, salida(vector unitario), explota(mm)), 'pernos': lista de puntos."""
import sys, os, pickle, subprocess, json, numpy as np, trimesh
here = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(sys.argv[1], 'rb')); pre = os.path.abspath(sys.argv[2])
PAL = {1: [240, 240, 240], 2: [247, 193, 174], 3: [14, 70, 128], 4: [241, 192, 44], 5: [30, 30, 33]}


def glb(parts, name, cut=None):
    ms = []
    for V, F, k in parts:
        m = trimesh.Trimesh(V, F, process=False)
        if cut is not None:                       # recorte (caja) para vistas de detalle
            lo, hi = cut; cc = m.triangles_center
            keep = np.all((cc >= lo) & (cc <= hi), axis=1)
            if not keep.any(): continue
            m = trimesh.Trimesh(V, F[keep], process=False)
        m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile(PAL[k] + [255], (len(m.faces), 1)).astype(np.uint8))
        m.unmerge_vertices(); ms.append(m)
    trimesh.util.concatenate(ms).export(os.path.join(here, name))


P = D['piezas']
jobs, files = [], []
def job(fname, parts, views, cut=None):
    glb(parts, fname, cut); files.append(fname)
    for nm, (a, el, z, ty) in views.items():
        jobs.append([pre + '_' + nm + '.png', f'f={fname}&zup=1&a={a}&el={el}&z={z}&ty={ty}'])

arm = [(p['V'], p['F'], p['color']) for p in P]
job('_a.glb', arm, {'armado_frente': (0, 8, 1, 0), 'armado_tres_cuartos': (35, 15, 1, 0), 'armado_espalda': (180, 8, 1, 0)})
exp = [(p['V'] + np.asarray(p['salida']) * p['explota'], p['F'], p['color']) for p in P]
job('_e.glb', exp, {'explotado_frente': (25, 12, 1, 0), 'explotado_espalda': (205, 12, 1, 0)})
# solo estructurales, explotadas (se ven los pernos y los rebajes)
st = [(p['V'] + np.asarray(p['salida']) * p['explota'], p['F'], p['color']) for p in P if p['tipo'] == 'estructural']
job('_s.glb', st, {'estructurales_explotado': (30, 20, 1, 0), 'estructurales_explotado_atras': (210, 25, 1, 0)})
for nm, (lo, hi, sal, view) in D.get('detalles', {}).items():
    parts = [(p['V'] + (np.asarray(p['salida']) * p['explota'] if p['nombre'] in sal else 0), p['F'], p['color']) for p in P]
    job('_d_%s.glb' % nm, parts, {nm: view}, cut=(np.array(lo), np.array(hi)))
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8768'], cwd=here, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    subprocess.run(['node', os.path.join(here, 'shot.js'), json.dumps(jobs), '8768'], cwd=here, check=True)
finally:
    srv.kill()
    for f in files: os.remove(os.path.join(here, f))
