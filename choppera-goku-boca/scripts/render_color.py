"""Renders de la version por color (three.js + Playwright).
Uso: python3 -I render_color.py PIEZAS_PKL OUT_PREFIX
PIEZAS_PKL: dict con 'piezas': lista de dict(nombre, V, F, color, salida(vector unitario), explota(mm)), 'pernos': lista de puntos."""
import sys, os, pickle, subprocess, json, numpy as np, trimesh
here = os.path.dirname(os.path.abspath(__file__))
D = pickle.load(open(sys.argv[1], 'rb')); pre = os.path.abspath(sys.argv[2])
PAL = {1: [250, 250, 250], 2: [247, 193, 174], 3: [40, 74, 130], 4: [233, 182, 42], 5: [30, 30, 33], 6: [53, 86, 168], 7: [24, 42, 78]}   # muestreados de referencias


def glb(parts, name, cut=None):
    """GLB con color por cara y normales suaves (por vertice de la malla soldada; los colores no se mezclan)."""
    Vs, Fs, Cs, Ns = [], [], [], []; off = 0
    lut = np.array([PAL.get(i, [128, 128, 128]) + [255] for i in range(8)], np.uint8)
    for V, F, k, *V0 in parts:
        V = np.asarray(V, float); F = np.asarray(F)
        if cut is not None:                       # recorte (caja, sobre la posicion armada) para vistas de detalle
            lo, hi = cut; cc = np.asarray(V0[0] if V0 else V)[F].mean(1)
            keep = np.all((cc >= lo) & (cc <= hi), axis=1)
            if not keep.any(): continue
            F = F[keep]
            if np.ndim(k): k = np.asarray(k)[keep]
        m = trimesh.Trimesh(V, F, process=False)
        vn = m.vertex_normals[F]                   # normales suaves salvo en aristas vivas (> 35 grados): ahi, la de la cara
        fn = m.face_normals[:, None, :]
        viva = ((vn * fn).sum(-1) < np.cos(np.radians(35))) & (m.area_faces[:, None] > 1e-4)   # astillas: su normal no es confiable
        vn = np.where(viva[..., None], fn, vn)
        if np.ndim(k) and set(np.unique(k)) <= {4, 7}:     # escudo: pieza poliedrica (extrusion plana): normales de cara puras
            vn = np.repeat(fn, 3, axis=1)
        vn = vn.reshape(-1, 3)
        fc = lut[np.asarray(k, int)] if np.ndim(k) else np.tile(lut[k], (len(F), 1))
        Vs.append(V[F].reshape(-1, 3)); Fs.append(np.arange(3 * len(F)).reshape(-1, 3) + off); off += 3 * len(F)
        Cs.append(np.repeat(fc, 3, axis=0)); Ns.append(vn)
    out = trimesh.Trimesh(np.concatenate(Vs), np.concatenate(Fs), vertex_normals=np.concatenate(Ns), process=False)
    out.visual = trimesh.visual.ColorVisuals(out, vertex_colors=np.concatenate(Cs))
    out.export(os.path.join(here, name), include_normals=True)


P = D['piezas']
LUZ = float(os.environ.get('RENDER_LUZ', D.get('luz', 1.0)))
PROD = os.environ.get('RENDER_PROD') == '1'; PX = 1600 if PROD else 900
if PROD:                                           # COLOR_0 de glTF es lineal: se pasa la paleta sRGB a lineal
    lin = lambda c: [int(round(255 * ((x / 255) / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4))) for x in c]
    PAL = {k_: lin(v_) for k_, v_ in PAL.items()}
jobs, files = [], []
def job(fname, parts, views, cut=None):
    glb(parts, fname, cut); files.append(fname)
    for nm, (a, el, z, ty) in views.items():
        jobs.append([pre + '_' + nm + '.png', f'f={fname}&zup=1&a={a}&el={el}&z={z}&ty={ty}&luz={LUZ}&px={PX}&prod={int(PROD)}'])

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
if not det and 'cuerpo' in byname and 'cara' in byname:
    Vb = np.asarray(byname['cuerpo']['V']); bl, bh = Vb.min(0), Vb.max(0); cx, cy = (bl[:2] + bh[:2]) / 2
    Vc = np.asarray(byname['cara']['V']); cl, ch = Vc.min(0), Vc.max(0)
    det['primer_plano_cara'] = ((cl[0] - 25, cl[1] - 30, cl[2] - 5), (ch[0] + 25, (cl[1] + ch[1]) / 2, ch[2] - 10), [], (0, 4, 1, 0))
    det['primer_plano_pecho'] = ((cx - 60, bl[1] - 30, bl[2] + 35), (cx + 60, cy, bl[2] + 120), [], (12, 6, 1, 0))
    det['primer_plano_espalda'] = ((cx - 60, cy, bl[2] + 35), (cx + 60, bh[1] + 30, bl[2] + 130), [], (180, 6, 1, 0))
    if 'pelo' in byname:   # mechon trasero izquierdo que asoma sobre el borde de la cavidad (antes cortado en recta)
        det['primer_plano_punta_pelo'] = ((-85, 5, 190), (10, 95, 255), [], (200, 30, 1, 0))
if 'escudo' in byname:
    Ve = np.asarray(byname['escudo']['V']); ec = (Ve.min(0) + Ve.max(0)) / 2
    det['primer_plano_escudo'] = (tuple(ec - [30, 30, 30]), tuple(ec + [30, 12, 30]), [], (27, 4, 1, 0))
    # vista cenital del parche solo, apoyado plano (como sale de la impresora), para comparar con el PNG
    pe = byname['escudo']; Vp_ = np.asarray(pe['V']); Fp_ = np.asarray(pe['F']); cp_ = np.asarray(pe['color'])
    n_ = np.linalg.svd(Vp_ - Vp_.mean(0), full_matrices=False)[2][2]; fc_ = Vp_[Fp_].mean(1)
    if ((fc_[cp_ == 4].mean(0) - fc_.mean(0)) @ n_) < 0: n_ = -n_          # la cara amarilla (relieve) hacia arriba
    ev_ = np.array([0, 0, 1.0]) - n_[2] * n_; ev_ /= np.linalg.norm(ev_); eu_ = np.cross(ev_, n_)
    Rl = np.stack([eu_, ev_, n_]); Vl = (Vp_ - ec) @ Rl.T
    job('_esc.glb', [(Vl, pe['F'], pe['color'])], {'escudo_cenital': (0, 89.9, 1, 0)})
for nm, (lo, hi, sal, view) in det.items():
    parts = [(p['V'] + off(p, set(sal)), p['F'], p['color'], p['V']) for p in P]
    job('_d_%s.glb' % nm, parts, {nm: view}, cut=(np.array(lo), np.array(hi)))
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8768'], cwd=here, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    subprocess.run(['node', os.path.join(here, 'shot.js'), json.dumps(jobs), '8768', str(PX)], cwd=here, check=True)
finally:
    srv.kill()
    for f in files: os.remove(os.path.join(here, f))
