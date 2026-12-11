"""Version de cortes limpios: piezas separadas por superficies lisas (no por regiones de voxeles).
Uso: python3 -I cortes_limpios.py DENSO_PINTADO.pkl PARCHE.pkl SALIDA_3MF
  DENSO_PINTADO.pkl: el de camiseta.py (malla densa con hueco del vaso, pintada por cara, + ax, ay, z_top, z_bot)
  PARCHE.pkl: el escudo de camiseta.py (pieza, asiento y rebaje)

Piezas:
- cuerpo: todo lo que queda debajo del plano del cuello (con zapatillas y suelas pintadas). Imprime parado sobre las suelas.
- cara y pelo: arriba del plano del cuello. Se separan mirando la cabeza desde afuera, columna por columna (angulo
  alrededor del vaso): abajo se ve la cara, arriba el pelo, con un solo cambio. La junta es la linea del pelo
  (con las puntas del flequillo), llevada en linea recta hacia el eje: paredes lisas y radiales. El pelo baja desde
  arriba y calza sobre la cara.
- manos: tapones radiales (lo que se ve de piel en cada bolsillo), que entran desde afuera.
- escudo: el parche vectorial.
Juntas con juego; pernos entre el cuerpo y la cabeza."""
import sys, os, json, pickle, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import piezas_color as pc
import manifold3d as M, trimesh
from scipy import ndimage
from scipy.spatial import cKDTree

T0 = time.time()
def log(*a): print('[%4.0fs]' % (time.time() - T0), *a, flush=True)

S, a = pickle.load(open(sys.argv[1], 'rb'))
import argparse
A = argparse.Namespace(**a)
PZ = pickle.load(open(sys.argv[2], 'rb')); out = sys.argv[3]
V, F, COL = S['V'].astype(float), S['F'], S['c']
ax, ay, zt = S['ax'], S['ay'], S['z_top']
JUEGO = float(os.environ.get('CL_JUEGO', 0.12))          # por lado, en cada junta
R_CAV = A.boca / 2 + A.holgura
R0 = 60.0                                               # radio de referencia: 1 grado = R0*pi/180 mm en el mapa
DTH, DZ = 0.5, 0.5                                      # celdas del mapa (grados, mm)

# ---- puntas de pelo dobladas: Taubin (igual que hibrida.py)
if 'z_top' in S:
    import scipy.sparse as sp
    rho_ = np.hypot(V[:, 0] - ax, V[:, 1] - ay)
    fc_ = V[F].mean(1); fr_ = np.hypot(fc_[:, 0] - ax, fc_[:, 1] - ay)
    rcav_ = np.percentile(fr_[(fc_[:, 2] > zt - 5) & (fc_[:, 2] < zt - 1)], 1)
    mk_ = (V[:, 2] > zt + 2) & (rho_ > rcav_ + 4)
    fx_ = np.zeros(len(V), bool); fx_[F[fr_ < rcav_ + 3].ravel()] = True; mk_ &= ~fx_
    e_ = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    Ad = sp.coo_matrix((np.ones(len(e_)), (e_[:, 0], e_[:, 1])), shape=(len(V),) * 2).tocsr(); Ad = ((Ad + Ad.T) > 0).astype(float)
    W_ = sp.diags(1 / np.maximum(np.asarray(Ad.sum(1)).ravel(), 1)) @ Ad
    w_ = (mk_ * np.clip((V[:, 2] - zt - 2) / 4, 0, 1))[:, None]
    for _ in range(12):
        for lam in (0.5, -0.53): V = V + lam * w_ * (W_ @ V - V)
    # bordes de color con picos (pupilas, cejas, rayas): Taubin solo cerca de los cambios de color, lejos del hueco
    e2 = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    fe = np.tile(np.arange(len(F)), 3)
    tmp = trimesh.Trimesh(V, F, process=False); adj_ = tmp.face_adjacency
    fb = np.zeros(len(F), bool); dif = COL[adj_[:, 0]] != COL[adj_[:, 1]]; fb[adj_[dif].ravel()] = True
    vb = np.zeros(len(V), bool); vb[F[fb].ravel()] = True
    for _ in range(2): vb = vb | (Ad @ vb.astype(float) > 0)
    vb &= ~fx_
    wb_ = vb[:, None] * 1.0
    for _ in range(int(os.environ.get('CL_SUAVE_BORDE', 15))):
        for lam in (0.5, -0.53): V = V + lam * wb_ * (W_ @ V - V)
    log('bordes de color suavizados: %d vertices' % vb.sum())
mk = lambda V_, F_:M.Manifold(M.Mesh(vert_properties=np.asarray(V_, np.float32), tri_verts=np.asarray(F_, np.uint32)))
Smf = mk(V, F); assert Smf.status() == M.Error.NoError
log('solido: %d caras, %.0f cm3' % (len(F), Smf.volume() / 1000))

# ---- asiento y rebaje del escudo (el asiento no entra en el hueco del vaso)
plat = mk(PZ['plataforma_V'], PZ['plataforma_F']); reb = mk(PZ['rebaje_V'], PZ['rebaje_F'])
rb_ = A.base / 2 + A.holgura; rm_ = A.boca / 2 + A.holgura
cono = M.Manifold.cylinder(A.alto + 40, rb_, rb_ + (rm_ - rb_) * (A.alto + 40) / A.alto, 256).translate((ax, ay, S['z_bot']))
Smf = (Smf + (plat - cono)) - reb
log('escudo: asiento y rebaje aplicados')

# ---- mapa exterior: color de la superficie mas externa en cada (angulo, altura)
C = V[F].mean(1); r = np.hypot(C[:, 0] - ax, C[:, 1] - ay)
TH0 = 90.0                                              # el mapa empieza en la espalda: la cara queda en el medio
th = np.mod(np.degrees(np.arctan2(C[:, 1] - ay, C[:, 0] - ax)) - TH0, 360)
z0m = 30.0; NT = int(360 / DTH); NZ = int((zt + 60 - z0m) / DZ)
k = (r > R_CAV + 1) & (C[:, 2] > z0m) & (C[:, 2] < z0m + NZ * DZ)
ti = (th[k] / DTH).astype(int) % NT; zi = ((C[k, 2] - z0m) / DZ).astype(int)
cell = zi * NT + ti; o = np.lexsort((r[k], cell)); last = np.r_[cell[o][1:] != cell[o][:-1], True]
G = np.zeros(NZ * NT, np.int8); G[cell[o][last]] = COL[k][o][last]; G = G.reshape(NZ, NT)
RO = np.zeros(NZ * NT); RO[cell[o][last]] = r[k][o][last]; RO = RO.reshape(NZ, NT)
# celdas vacias: vecino mas cercano
vac = G == 0
if vac.any():
    _, (iz, it) = ndimage.distance_transform_edt(vac, return_indices=True); G = G[iz, it]; RO = RO[iz, it]
zc = z0m + (np.arange(NZ) + 0.5) * DZ

# ---- plano del cuello: el borde superior del cuello de la campera (campera abajo, cabeza arriba)
cuerpo_c = np.isin(G, (3, 4, 6, 1))
top = np.full(NT, np.nan)
for j in range(NT):
    col = cuerpo_c[:, j] & (zc < 150)
    lab, n = ndimage.label(col)
    if n: top[j] = zc[np.nonzero(lab == lab[np.nonzero(col)[0][0]])[0].max()]
ZN = float(os.environ.get('CL_CUELLO', np.nanpercentile(top, 10)))
log('plano del cuello z=%.1f (borde de la campera: p10 %.1f, mediana %.1f, p90 %.1f)' % (ZN, *np.nanpercentile(top, [10, 50, 90])))

# ---- linea del pelo: por columna, bajando desde arriba, donde termina el negro continuo del pelo
neg = G == 5
pelo = np.zeros_like(neg)
h = np.full(NT, ZN)
itop = np.nonzero(zc > zt - 3)[0][0]
for j in range(NT):
    i = itop
    while i > 0 and zc[i - 1] > ZN and (neg[i - 1, j] or G[i - 1, j] == 3 and zc[i - 1] > ZN + 12):
        i -= 1
    h[j] = zc[i] - DZ / 2
# donde el contacto de una punta del flequillo con una ceja hace un pozo angosto: filtro de mediana (3 mm)
h = ndimage.median_filter(h, int(3.0 / (DTH * np.pi / 180 * R0)) | 1, mode='wrap')
# la cara existe donde hay piel/blanco entre el cuello y el pelo
piel = np.isin(G, (2, 1))
cara_cols = np.array([(piel[:, j] & (zc > ZN) & (zc < h[j])).sum() * DZ > 6 for j in range(NT)])
cara_cols = ndimage.binary_closing(cara_cols, iterations=4); cara_cols = ndimage.binary_opening(cara_cols, iterations=4)
labc, nc = ndimage.label(cara_cols); szc = ndimage.sum(cara_cols, labc, range(1, nc + 1))
cara_cols = labc == (int(np.argmax(szc)) + 1)
h = np.where(cara_cols, h, ZN)
# suavizado leve (sin borrar las puntas del flequillo) y ancho minimo de puntas/huecos de 1.5 mm
hs = ndimage.median_filter(h, 3, mode='wrap')
hs = np.where(cara_cols, hs, ZN)
# rampa suave en los costados de la cara (sin escalones verticales de mas de 45 grados en el mapa)
log('cara: de %.0f a %.0f grados (desde la espalda), linea del pelo z %.0f..%.0f' % (np.nonzero(cara_cols)[0].min() * DTH, np.nonzero(cara_cols)[0].max() * DTH, hs[cara_cols].min(), hs[cara_cols].max()))

if os.environ.get('CL_DEBUG'):
    from PIL import Image
    pal = np.array([[255, 0, 255], [250, 250, 250], [247, 193, 174], [40, 74, 130], [233, 182, 42], [20, 20, 20], [53, 86, 168], [24, 42, 78]], np.uint8)
    img = pal[G].copy()
    for j in range(NT):
        if cara_cols[j]:
            sel = (zc > ZN) & (zc < hs[j]); img[sel, j] = (img[sel, j] * 0.6 + np.array([0, 160, 0]) * 0.4).astype(np.uint8)
    img[np.argmin(np.abs(zc - ZN)), :] = (0, 255, 0)
    Image.fromarray(img[::-1]).resize((NT, NZ * 2), Image.NEAREST).save(os.environ['CL_DEBUG'])
    if os.environ.get('CL_SOLO_MAPA'): sys.exit(0)

# ---- cortador de la cara: region {ZN-5 < z < h(angulo)} llevada en linea recta del radio 40 al 260
def cortador_mapa(polys_uz, r_in, r_out, refine=1.5):
    """polys_uz: poligonos en (u = angulo en mm a R0, z). Se extruye en r y se envuelve en cilindro."""
    cs = M.CrossSection([np.asarray(p, float) for p in polys_uz], M.FillRule.NonZero)
    m = M.Manifold.extrude(cs, r_out - r_in).refine_to_length(refine)
    def w(p):
        u, z, rr = p[0], p[1], p[2] + r_in
        t = np.radians(TH0) + u / R0
        return [ax + rr * np.cos(t), ay + rr * np.sin(t), z]
    def wb(P):
        P = np.asarray(P); t = np.radians(TH0) + P[:, 0] / R0; rr = P[:, 2] + r_in
        return np.stack([ax + rr * np.cos(t), ay + rr * np.sin(t), P[:, 1]], 1)
    return m.warp_batch(wb)

u_of = lambda j: (j * DTH) * np.pi / 180 * R0
js = np.nonzero(cara_cols)[0]; j0, j1 = js.min(), js.max() + 1
def poly_cara(off):
    """poligono de la cara en (u, z), desplazado off mm hacia afuera (+) o adentro (-)"""
    us = [u_of(j0)]; zs_ = [ZN - 8]
    for j in range(j0, j1):
        us += [u_of(j), u_of(j + 1)]; zs_ += [hs[j], hs[j]]
    us += [u_of(j1)]; zs_ += [ZN - 8]
    P = np.stack([us, zs_], 1)
    if 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1]) < 0: P = P[::-1].copy()
    cs = M.CrossSection([P], M.FillRule.Positive).offset(off, M.JoinType.Miter, 2.0) if off else M.CrossSection([P], M.FillRule.Positive)
    return cs.to_polygons()

# ---- piezas de la cabeza y el cuerpo
BIG = 600
arriba_de = lambda z: M.Manifold.cube((BIG, BIG, BIG)).translate((ax - BIG / 2, ay - BIG / 2, z))
debajo_de = lambda z: M.Manifold.cube((BIG, BIG, BIG)).translate((ax - BIG / 2, ay - BIG / 2, z - BIG))
cabeza = Smf ^ arriba_de(ZN + JUEGO)
cuerpo = Smf ^ debajo_de(ZN - JUEGO)
cut_cara_in = cortador_mapa(poly_cara(-JUEGO), 40, 260)
cut_cara_out = cortador_mapa(poly_cara(+JUEGO), 40, 260)
cara = cabeza ^ cut_cara_in
pelo_m = cabeza - cut_cara_out
log('cabeza: cara %.0f cm3, pelo %.0f cm3' % (cara.volume() / 1000, pelo_m.volume() / 1000))

# ---- manos: piel visible debajo del cuello -> tapones radiales
manos = []
pielb = (G == 2) & (zc[:, None] < ZN - 3)
pielb = ndimage.binary_opening(ndimage.binary_closing(pielb, iterations=3), iterations=2)
labm, nm = ndimage.label(pielb); szm = ndimage.sum(pielb, labm, range(1, nm + 1))
for kk in np.argsort(-szm)[:2]:
    if szm[kk] < 60: continue
    mm_ = ndimage.binary_fill_holes(labm == kk + 1)
    mm_ = ndimage.binary_dilation(mm_, iterations=1)
    from skimage import measure
    cs_ = measure.find_contours(np.pad(mm_, 1).astype(float), 0.5)
    polys = []
    for cc in cs_:
        cc = measure.approximate_polygon(cc, 0.6) - 1
        if len(cc) < 4: continue
        P = np.stack([u_of(cc[:, 1]), z0m + cc[:, 0] * DZ], 1)
        polys.append(P)
    cs0 = M.CrossSection(polys, M.FillRule.EvenOdd)
    rin = float(np.percentile(RO[mm_], 5)) - 7.0
    rin = max(rin, R_CAV + 3.0)
    def mano_cut(off, rin_):
        pp = (cs0.offset(off, M.JoinType.Round, 2.0, 16) if off else cs0).to_polygons()
        return cortador_mapa(pp, rin_, 260)
    m_in = Smf ^ mano_cut(-JUEGO, rin + JUEGO)
    m_out = mano_cut(+JUEGO, rin - JUEGO)
    jc = np.nonzero(mm_.any(0))[0]; tc = np.radians(TH0 + jc.mean() * DTH)
    manos.append(dict(m=m_in, hueco=m_out, sal=np.array([np.cos(tc), np.sin(tc), 0.0]), x=np.cos(tc)))
    log('mano: %.1f cm3, tapon desde r=%.1f' % (m_in.volume() / 1000, rin))
manos.sort(key=lambda d_: d_['x'])                     # x negativa = mano derecha del personaje (mirando de frente)
for d_ in manos: cuerpo = cuerpo - d_['hueco']

# ---- pernos cuerpo -> cabeza (2 bajo la cara, 2 bajo el pelo), donde la pared del cuello es gruesa
PD, PH, PL = 3.5, 0.2, 4.0
pins = []
ring = RO[np.argmin(np.abs(zc - (ZN - 2)))]
def pared(j): return ring[j] - R_CAV
jc_ = (j0 + j1) // 2
cands = [jc_ - int(35 / DTH), jc_ + int(35 / DTH), (jc_ + NT // 2 - int(35 / DTH)) % NT, (jc_ + NT // 2 + int(35 / DTH)) % NT]
for j in cands:
    jj = max(range(j - 20, j + 21), key=lambda q: pared(q % NT)) % NT
    if pared(jj) < 6.5: log('perno omitido: pared %.1f mm' % pared(jj)); continue
    t = np.radians(TH0 + jj * DTH); rr = R_CAV + pared(jj) / 2
    pins.append((ax + rr * np.cos(t), ay + rr * np.sin(t), jj))
for x_, y_, jj in pins:
    pin = M.Manifold.cylinder(PL + JUEGO + 1.0, PD / 2, PD / 2, 32).translate((x_, y_, ZN - JUEGO - 1.0))
    hole = M.Manifold.cylinder(PL + 0.6, PD / 2 + PH, PD / 2 + PH, 32).translate((x_, y_, ZN))
    cuerpo = cuerpo + pin
    cara = cara - hole; pelo_m = pelo_m - hole
log('pernos: %d (diam %.1f, holgura radial %.1f)' % (len(pins), PD, PH))

def mayor(m):
    parts = m.decompose(); vols = [p_.volume() for p_ in parts]; j = int(np.argmax(vols))
    return parts[j], round(sum(vols) - vols[j], 2)
lost = {}
cuerpo, lost['cuerpo'] = mayor(cuerpo); cara, lost['cara'] = mayor(cara); pelo_m, lost['pelo'] = mayor(pelo_m)
for i_, d_ in enumerate(manos): d_['m'], lost['mano_%d' % i_] = mayor(d_['m'])
log('astillas descartadas (mm3)', lost)

# ---- pintura por cara desde la malla densa
ALLOWED = {'cuerpo': (3, 4, 1, 6), 'cara': (2, 1, 5, 3), 'pelo': (5, 2, 3), 'mano_derecha': (2,), 'mano_izquierda': (2,)}
MAIN = {'cuerpo': 3, 'cara': 2, 'pelo': 5, 'mano_derecha': 2, 'mano_izquierda': 2}
TS = V[F]; treeS = cKDTree(TS.mean(1))
def paint(nombre, Vp, Fp):
    cen = Vp[Fp].mean(1); n = len(Fp)
    dd, ii = treeS.query(cen, k=6)
    best = np.full(n, np.inf); bi = ii[:, 0].copy()
    for j in range(ii.shape[1]):
        cp = trimesh.triangles.closest_point(TS[ii[:, j]], cen)
        dj = np.linalg.norm(cp - cen, axis=1); better = dj < best; best[better] = dj[better]; bi[better] = ii[better, j]
    col = COL[bi].astype(int)
    col[(best > 0.05) | (col == 0)] = MAIN[nombre]
    col[~np.isin(col, ALLOWED[nombre])] = MAIN[nombre]
    return col

def limpiar_colores(Vp, Fp, col, main, area_min=0.3):
    """islas de color chicas (< area_min mm2) -> color vecino dominante"""
    tm = trimesh.Trimesh(Vp, Fp, process=False); adj = tm.face_adjacency; ar = tm.area_faces
    same = col[adj[:, 0]] == col[adj[:, 1]]
    import scipy.sparse as sp
    g = sp.coo_matrix((np.ones(same.sum()), (adj[same, 0], adj[same, 1])), shape=(len(Fp),) * 2)
    ncomp, labc = sp.csgraph.connected_components(g, directed=False)
    area = np.bincount(labc, ar, ncomp)
    small = area[labc] < area_min
    for _ in range(30):
        if not small.any(): break
        a0, a1 = adj[:, 0], adj[:, 1]
        m0 = small[a0] & ~small[a1]; m1 = small[a1] & ~small[a0]
        col[a0[m0]] = col[a1[m0]]; col[a1[m1]] = col[a0[m1]]
        fixed = np.zeros(len(Fp), bool); fixed[a0[m0]] = True; fixed[a1[m1]] = True; small &= ~fixed
    # bordes dentados: un triangulo cambia al color de la mayoria de sus vecinos (filtro de moda, varias pasadas)
    nb = np.full((len(Fp), 3), -1); cnt = np.zeros(len(Fp), int)
    for x_, y_ in ((adj[:, 0], adj[:, 1]), (adj[:, 1], adj[:, 0])):
        o_ = np.argsort(x_, kind='stable'); xs, ys = x_[o_], y_[o_]
        first = np.r_[0, np.nonzero(np.diff(xs))[0] + 1]; pos = np.arange(len(xs)) - np.repeat(first, np.diff(np.r_[first, len(xs)]))
        ok = pos + cnt[xs] < 3
        nb[xs[ok], pos[ok] + cnt[xs[ok]]] = ys[ok]
        cnt += np.bincount(xs[ok], minlength=len(Fp))
    for _ in range(int(os.environ.get('CL_SUAVE', 0))):
        cn = np.where(nb >= 0, col[np.maximum(nb, 0)], -1)
        cambia = np.zeros(len(Fp), bool); nuevo = col.copy()
        for a_, b_ in ((0, 1), (0, 2), (1, 2)):
            m_ = (cn[:, a_] == cn[:, b_]) & (cn[:, a_] >= 0) & (cn[:, a_] != col) & ~cambia
            nuevo[m_] = cn[m_, a_]; cambia |= m_
        if not cambia.any(): break
        col = nuevo
    return col

piezas = []
def agregar(nombre, m, sal, explota):
    Vp, Fp = pc.mesh_arrays(m)
    col = limpiar_colores(Vp, Fp, paint(nombre, Vp, Fp), MAIN[nombre])
    tm = trimesh.Trimesh(Vp, Fp, process=False)
    used = {pc.FIL.get(c_, str(c_)): round(float(tm.area_faces[col == c_].sum()), 1) for c_ in np.unique(col)}
    piezas.append(dict(nombre=nombre, mf=m, V=Vp, F=Fp, col=col, main=MAIN[nombre], colores_mm2=used, salida=sal, explota=explota))
    log('%s: %d caras, %.0f cm3, colores (mm2) %s' % (nombre, len(Fp), m.volume() / 1000, used))
pc.FIL = dict(pc.FIL); pc.FIL.update({6: 'azul claro', 7: 'marino'})
agregar('cuerpo', cuerpo, np.zeros(3), 0)
agregar('cara', cara, np.array([0, -1.0, 0.4]), 70)
agregar('pelo', pelo_m, np.array([0, 0, 1.0]), 120)
for nombre, d_ in zip(['mano_derecha', 'mano_izquierda'], manos): agregar(nombre, d_['m'], d_['sal'], 40)
mfp = mk(PZ['V'], PZ['F'])
tmp_ = trimesh.Trimesh(PZ['V'], PZ['F'], process=False)
piezas.append(dict(nombre='escudo', mf=mfp, V=PZ['V'], F=PZ['F'], col=PZ['col'], main=7, R=PZ['R'], salida=PZ['salida'], explota=30,
                   colores_mm2={pc.FIL[c_]: round(float(tmp_.area_faces[PZ['col'] == c_].sum()), 1) for c_ in np.unique(PZ['col'])}))

# ---- validacion
val = dict(piezas_no_estancas=[], interferencias=[], juego_por_lado_mm=JUEGO, cuello_z=round(ZN, 1), astillas_mm3=lost)
for p in piezas:
    tm = trimesh.Trimesh(p['V'], p['F'], process=False)
    p['estanca'] = bool(tm.is_watertight); p['volumen_cm3'] = round(p['mf'].volume() / 1000, 1)
    if not p['estanca']: val['piezas_no_estancas'].append(p['nombre'])
gaps = []
for i in range(len(piezas)):
    for j in range(i + 1, len(piezas)):
        inter = (piezas[i]['mf'] ^ piezas[j]['mf']).volume()
        if inter > 0.005: val['interferencias'].append([piezas[i]['nombre'], piezas[j]['nombre'], round(inter, 3)])
        g = piezas[i]['mf'].min_gap(piezas[j]['mf'], 1.0)
        if g < 1.0: gaps.append((round(g, 3), piezas[i]['nombre'], piezas[j]['nombre']))
gaps.sort(); val['juego_min_mm'] = gaps[:4]
# el hueco del vaso: radio minimo en la altura del vaso
rmin = {}
for p in piezas:
    Vv = np.asarray(p['V']); kk = (Vv[:, 2] > S['z_bot'] + 1) & (Vv[:, 2] < zt - 2)
    if kk.any(): rmin[p['nombre']] = round(float(np.hypot(Vv[kk, 0] - ax, Vv[kk, 1] - ay).min()), 2)
val['radio_min_en_el_hueco_mm'] = rmin; val['radio_hueco_diseno_mm'] = R_CAV
union = M.Manifold.batch_boolean([p['mf'] for p in piezas], M.OpType.Add)
val['volumen_figura_cm3'] = round(Smf.volume() / 1000, 1); val['volumen_piezas_cm3'] = round(union.volume() / 1000, 1)
log('validacion', json.dumps(val, ensure_ascii=False))

outdir = os.path.splitext(out)[0]; os.makedirs(outdir, exist_ok=True)
# colores muestreados de las referencias (camiseta y escudo): ver GUIA_ARMADO.md
FILAMENTOS = ['#FFFFFF', '#F7C1AE', '#284A82', '#E9B62A', '#0B0C0D', '#3556A8', '#182A4E']
CODE = {1: '4', 2: '8', 3: '0C', 4: '1C', 5: '2C', 6: '3C', 7: '4C'}
def obj_xml(VO, FO, colo, ext):
    import io
    b = io.StringIO()
    b.write('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n <resources>\n'
            '  <object id="1" type="model">\n   <mesh>\n    <vertices>\n')
    b.write(''.join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>\n' % tuple(p) for p in VO))
    b.write('    </vertices>\n    <triangles>\n')
    b.write(''.join(('     <triangle v1="%d" v2="%d" v3="%d" paint_color="%s"/>\n' % (x, y, z, CODE[k])) if k != ext else
                    ('     <triangle v1="%d" v2="%d" v3="%d"/>\n' % (x, y, z)) for (x, y, z), k in zip(FO, colo)))
    b.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
    return b.getvalue()

def write_3mf(path, items):
    import zipfile
    n = len(items); cols_ = int(np.ceil(np.sqrt(n))); stride = A.cama * 1.2
    objs, builds, rels, cfg_objs, cfg_plates = [], [], [], [], []
    for i, (nm, VO, FO, colo, ext) in enumerate(items):
        oid = 2 * i + 2; path_i = '/3D/Objects/object_%d.model' % (i + 1)
        px = (i % cols_) * stride + A.cama / 2; py = -(i // cols_) * stride + A.cama / 2
        objs.append(f'  <object id="{oid}" type="model">\n   <components>\n    <component p:path="{path_i}" objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>\n')
        builds.append(f'  <item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {px:.2f} {py:.2f} 0" printable="1"/>\n')
        rels.append(f' <Relationship Target="{path_i}" Id="rel-{i + 1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
        cfg_objs.append(f'''  <object id="{oid}">
    <metadata key="name" value="{nm}"/>
    <metadata key="extruder" value="{ext}"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value="{nm}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <metadata key="extruder" value="{ext}"/>
      <mesh_stat face_count="{len(FO)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>
''')
        cfg_plates.append(f'''  <plate>
    <metadata key="plater_id" value="{i + 1}"/>
    <metadata key="plater_name" value="{nm}"/>
    <metadata key="locked" value="false"/>
    <model_instance>
      <metadata key="object_id" value="{oid}"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="{i + 1}"/>
    </model_instance>
  </plate>
''')
    main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="Application">BambuStudio-02.03.01.00</metadata>\n'
            ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n'
            ' <metadata name="BambuStudio:MmPaintingVersion">1</metadata>\n'
            ' <metadata name="Title">Choppera Goku Boca</metadata>\n <resources>\n'
            + ''.join(objs) + ' </resources>\n <build>\n' + ''.join(builds) + ' </build>\n</model>\n')
    cfg = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + ''.join(cfg_objs) + ''.join(cfg_plates) + '  <assemble>\n  </assemble>\n</config>\n'
    ps = json.load(open(os.path.join(A.meta, 'Metadata/project_settings.config')))
    for k_, v_ in list(ps.items()):                                      # listas por filamento: de 5 a 7
        if isinstance(v_, list) and len(v_) == 5: ps[k_] = v_ + [v_[-1]] * 2
    ps['filament_colour'] = [c_ + 'FF' for c_ in FILAMENTOS]
    ps['printer_model'] = 'Bambu Lab P2S'; ps['wipe_tower_x'] = ['15']; ps['wipe_tower_y'] = ['220']
    rd = lambda p: open(os.path.join(A.meta, p)).read()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('[Content_Types].xml', rd('[Content_Types].xml'))
        z.writestr('_rels/.rels', rd('_rels/.rels'))
        z.writestr('3D/_rels/3dmodel.model.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + ''.join(rels) + '</Relationships>\n')
        z.writestr('3D/3dmodel.model', main)
        for i, (nm, VO, FO, colo, ext) in enumerate(items):
            z.writestr('3D/Objects/object_%d.model' % (i + 1), obj_xml(VO, FO, colo, ext))
        z.writestr('Metadata/model_settings.config', cfg)
        z.writestr('Metadata/project_settings.config', json.dumps(ps, indent=4))

AX6 = list(pc.AXES.items())
items = []; rep = []
for i, p in enumerate(piezas, 1):
    R, onm, ov, ar = (p['R'], 'plano, cara del escudo arriba', 0.0, 1.0) if 'R' in p else pc.orient_print(p['mf'], AX6)
    Vp = p['V'] @ R.T; Vp[:, :2] -= (Vp[:, :2].max(0) + Vp[:, :2].min(0)) / 2; Vp[:, 2] -= Vp[:, 2].min()
    bb = Vp.max(0) - Vp.min(0)
    nm = '%d_%s' % (i, p['nombre'])
    items.append((nm, Vp, p['F'], p['col'], p['main']))
    write_3mf(os.path.join(outdir, '%02d_%s.3mf' % (i, p['nombre'])), [items[-1]])
    rep.append(dict(num=i, nombre=p['nombre'], filamento_base=pc.FIL[p['main']], colores_mm2=p['colores_mm2'],
                    medidas_mm=[round(x, 1) for x in bb], orientacion=onm, voladizo_mm2=round(ov, 1),
                    soportes='no' if ov < max(15, 0.01 * ar) else ('minimos (arbol, solo en voladizos)' if ov < 0.06 * ar else 'si (arbol)'),
                    estanca=p['estanca'], volumen_cm3=p['volumen_cm3'], entra_en_cama=bool(bb.max() <= A.cama)))
    log('%2d %-16s %s  %s  %s  %s' % (i, p['nombre'], [round(x) for x in bb], onm, rep[-1]['soportes'], p['colores_mm2']))
write_3mf(out, items)
json.dump(dict(piezas=rep, validacion=val, pernos=[[round(x_, 2), round(y_, 2), round(ZN, 2)] for x_, y_, _ in pins]),
          open(os.path.join(outdir, 'reporte.json'), 'w'), indent=1, ensure_ascii=False, default=float)
pickle.dump(dict(piezas=[dict(nombre=p['nombre'], tipo='estructural', color=p['col'], V=p['V'], F=p['F'], salida=p['salida'], explota=p['explota'])
                         for p in piezas], pernos=[(x_, y_, ZN) for x_, y_, _ in pins]), open(os.path.join(outdir, 'armado.pkl'), 'wb'), protocol=4)
log('listo', out)
