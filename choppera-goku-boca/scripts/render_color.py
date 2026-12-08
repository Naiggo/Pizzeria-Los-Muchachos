"""Renders de la version por color (three.js + Playwright).
Uso: python3 -I render_color.py PIEZAS_PKL OUT_PREFIX
PIEZAS_PKL: dict con 'piezas': lista de dict(nombre, V, F, color, salida(vector unitario), explota(mm)), 'pernos': lista de puntos."""
import sys, os, pickle, subprocess, json, numpy as np, trimesh
here = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(sys.argv[1], 'rb')); pre = os.path.abspath(sys.argv[2])
PAL = {1: [240, 240, 240], 2: [247, 193, 174], 3: [14, 70, 128], 4: [241, 192, 44], 5: [30, 30, 33]}


def glb(parts, name, cut=None):
    ms = []
    for V, F, k, *V0 in parts:
        m = trimesh.Trimesh(V, F, process=False)
        if cut is not None:                       # recorte (caja, sobre la posicion armada) para vistas de detalle
            lo, hi = cut; cc = (V0[0] if V0 else V)[F].mean(1)
            keep = np.all((cc >= lo) & (cc <= hi), axis=1)
            if not keep.any(): continue
            m = trimesh.Trimesh(V, F[keep], process=False)
            if np.ndim(k): k = np.asarray(k)[keep]
        if np.ndim(k):                            # color por cara (version hibrida, pintada)
            fc = np.array([PAL.get(int(x), [128, 128, 128]) + [255] for x in k], np.uint8)
        else:
            fc = np.tile(PAL[k] + [255], (len(m.faces), 1)).astype(np.uint8)
        m.visual = trimesh.visual.ColorVisuals(m, face_colors=fc)
        m.unmerge_vertices(); ms.append(m)
    trimesh.util.concatenate(ms).export(os.path.join(here, name))


P = D['piezas']
LUZ = float(os.environ.get('RENDER_LUZ', D.get('luz', 1.0)))
jobs, files = [], []
def job(fname, parts, views, cut=None):
    glb(parts, fname, cut); files.append(fname)
    for nm, (a, el, z, ty) in views.items():
        jobs.append([pre + '_' + nm + '.png', f'f={fname}&zup=1&a={a}&el={el}&z={z}&ty={ty}&luz={LUZ}'])

# desplazamiento al explotar: el propio mas el de la pieza estructural que lo aloja (ojos con la cara, etc.)
byname = {p['nombre']: p for p in P}
def off(p, only=None):
    if only is not None and p['nombre'] not in only and p.get('anfitrion') not in only: return np.zeros(3)
    o = np.asarray(p['salida'], float) * p['explota']
    h = byname.get(p.get('anfitrion') or '')
    if h is not None and (only is None or h['nombre'] in only): o = o + np.asarray(h['salida'], float) * h['explota']
    return o
arm = [(p['V'], p['F'], p['color']) for p in P]
job('_a.glb', arm, {'armado_frente': (0, 8, 1, 0), 'armado_tres_cuartos': (35, 15, 1, 0), 'armado_espalda': (180, 8, 1, 0)})
exp = [(p['V'] + off(p), p['F'], p['color']) for p in P]
job('_e.glb', exp, {'explotado_frente': (25, 12, 1, 0), 'explotado_espalda': (205, 12, 1, 0)})
# solo estructurales, explotadas (se ven los pernos y los rebajes)
st = [(p['V'] + off(p), p['F'], p['color']) for p in P if p['tipo'] == 'estructural']
job('_s.glb', st, {'estructurales_explotado': (30, 20, 1, 0), 'estructurales_explotado_atras': (210, 25, 1, 0)})
# detalles: incrustaciones y pernos de cerca (recorte sobre la posicion armada)
det = dict(D.get('detalles', {}))
if not det and 'cuerpo' in byname and any(p['tipo'] != 'estructural' for p in P):
    Vb = np.asarray(byname['cuerpo']['V']); bl, bh = Vb.min(0), Vb.max(0); cx, cy = (bl[:2] + bh[:2]) / 2; zb = bl[2]
    inl = [p['nombre'] for p in P if p['tipo'] != 'estructural']
    det['detalle_incrustaciones_pecho'] = ((cx - 60, bl[1] - 20, zb + 35), (cx + 60, cy, zb + 128), inl, (20, 10, 1, 0))
    det['detalle_incrustaciones_espalda'] = ((cx - 60, cy, zb + 35), (cx + 60, bh[1] + 20, zb + 128), inl, (200, 10, 1, 0))
    sue = [n for n in byname if n.startswith('suela')]
    det['detalle_pernos_suelas'] = ((cx - 80, bl[1] - 20, zb - 1), (cx + 80, bh[1] + 20, zb + 22), sue, (25, 18, 1, 0))
    if 'mano_derecha' in byname:
        Vh = np.asarray(byname['mano_derecha']['V']); hl, hh = Vh.min(0) - 12, Vh.max(0) + 12
        det['detalle_pernos_mano'] = (tuple(hl), tuple(hh), ['mano_derecha'], (35, 15, 1, 0))
for nm, (lo, hi, sal, view) in det.items():
    parts = [(p['V'] + off(p, set(sal)), p['F'], p['color'], p['V']) for p in P]
    job('_d_%s.glb' % nm, parts, {nm: view}, cut=(np.array(lo), np.array(hi)))
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8768'], cwd=here, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    subprocess.run(['node', os.path.join(here, 'shot.js'), json.dumps(jobs), '8768'], cwd=here, check=True)
finally:
    srv.kill()
    for f in files: os.remove(os.path.join(here, f))
