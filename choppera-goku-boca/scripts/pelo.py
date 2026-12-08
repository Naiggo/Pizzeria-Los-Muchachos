# Se ejecuta desde partes.py (exec): separa la cabeza en PELO (negro) y CARA con un corte no plano
# z = h(x, y) que sigue la linea del pelo. Todo lo que queda arriba de h es pelo y se calza bajando en vertical.
# Usa: pieces, piece_mesh_raw, tool, prism, ax, ay, z_top, r_at, c2, A, M, np, trimesh, SPoly, unary_union, to_cs.
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components

G = A.pelo_grilla                 # resolucion de la grilla (mm)
CLB = 0.3                         # margen de la superficie respecto de la linea de color
GAP = A.pelo_holgura              # holgura pelo/cara (normal a la superficie)
head = pieces['cabeza']
Vh, Fh, ch, toolm = piece_mesh_raw('cabeza', head)
tm_h = trimesh.Trimesh(Vh, Fh, process=False)

# 1) clases: pelo = componentes negros grandes (no herramientas); el resto (piel, blanco, azul, cejas, pupilas) = cara
blk = (ch == 5) & ~toolm
adj = tm_h.face_adjacency; area = tm_h.area_faces
a_ = adj[blk[adj[:, 0]] & blk[adj[:, 1]]]
Gm = sparse.coo_matrix((np.ones(len(a_)), (a_[:, 0], a_[:, 1])), shape=(len(Fh), len(Fh)))
_, lab = connected_components(Gm, directed=False)
ar = np.bincount(lab[blk], weights=area[blk], minlength=lab.max() + 1)
hair_f = blk & (ar[lab] > 2000)
face_f = ~toolm & ~hair_f
print('pelo/cara: caras de pelo %d, de cara %d (cejas y pupilas quedan en la cara)' % (hair_f.sum(), face_f.sum()))

# 2) grilla y cotas por columna
x0, y0 = Vh[:, 0].min() - 2, Vh[:, 1].min() - 2
nx = int((Vh[:, 0].max() + 2 - x0) / G) + 1; ny = int((Vh[:, 1].max() + 2 - y0) / G) + 1
def samples(mask):
    T = Vh[Fh[mask]]
    pts = [T.mean(1)] + [T[:, i] for i in range(3)] + [(T[:, i] + T[:, (i + 1) % 3]) / 2 for i in range(3)]
    return np.concatenate(pts)
def cell(p):
    return (np.clip(((p[:, 0] - x0) / G).astype(int), 0, nx - 1), np.clip(((p[:, 1] - y0) / G).astype(int), 0, ny - 1))
ph = samples(hair_f); pf = samples(face_f)
hi = np.full((nx, ny), np.inf); lo = np.full((nx, ny), -np.inf)
ix, iy = cell(ph); np.minimum.at(hi, (ix, iy), ph[:, 2])
ix, iy = cell(pf); np.maximum.at(lo, (ix, iy), pf[:, 2])
# dominio: proyeccion en XY de la cabeza (union de secciones)
zz = np.arange(Vh[:, 2].min() + 0.5, Vh[:, 2].max(), 1.5)
proj = unary_union([to_shapely(head.slice(z)) for z in zz]).buffer(0)
from shapely import vectorized as SV
gx = x0 + (np.arange(nx) + 0.5) * G; gy = y0 + (np.arange(ny) + 0.5) * G
GX, GY = np.meshgrid(gx, gy, indexing='ij')
dom = SV.contains(proj, GX, GY)
zmin_head = Vh[:, 2].min()
L = np.maximum(lo + CLB, zmin_head + A.encastre_alto + 3.0)    # la cara conserva el cuello y su macho
U = hi - CLB
conf = dom & (L > U)
print('columnas en conflicto (cara por encima de pelo): %d de %d; gana la cara' % (conf.sum(), dom.sum()))
U = np.where(conf, L, U)
# 3) relleno suave acotado (difusion con proyeccion a [L, U])
hfield = np.where(np.isfinite(lo) & np.isfinite(hi), (L + U) / 2, np.where(np.isfinite(lo), L, np.where(np.isfinite(hi), U, np.nan)))
known = np.isfinite(hfield)
idx = ndimage.distance_transform_edt(~known, return_distances=False, return_indices=True)
hfield = hfield[tuple(idx)]
Lc = np.where(np.isfinite(L), L, -1e9); Uc = np.where(np.isfinite(U), U, 1e9)
for sig in (12, 8, 5, 3, 2, 1.2, 0.8):
    for _ in range(40 if sig > 1 else 200):
        hfield = ndimage.gaussian_filter(hfield, sig, mode='nearest')
        hfield = np.clip(hfield, Lc, Uc)
viol = dom & ((hfield < Lc - 1e-6) | (hfield > Uc + 1e-6))
print('h(x,y): %.1f..%.1f mm, violaciones %d' % (hfield[dom].min(), hfield[dom].max(), viol.sum()))
# holgura: corrimiento vertical = GAP / cos(pendiente), tope 1.0 mm
gyy, gxx = np.gradient(hfield, G)
cosang = 1 / np.sqrt(1 + gxx ** 2 + gyy ** 2)
gfield = hfield - np.clip(GAP / cosang, GAP, 1.0)


def heightfield_solid(hf, ztop):
    """Solido {z >= hf(x,y)} sobre la grilla (caja cerrada)."""
    X = x0 + np.arange(nx) * G + G / 2; Y = y0 + np.arange(ny) * G + G / 2
    XX, YY = np.meshgrid(X, Y, indexing='ij')
    n = nx * ny
    vb = np.stack([XX.ravel(), YY.ravel(), hf.ravel()], 1); vt = vb.copy(); vt[:, 2] = ztop
    verts = np.concatenate([vb, vt]).astype(np.float32)
    I = np.arange(n).reshape(nx, ny)
    a, b, c, d = I[:-1, :-1].ravel(), I[1:, :-1].ravel(), I[1:, 1:].ravel(), I[:-1, 1:].ravel()
    bot = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])        # normal hacia abajo
    top = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]) + n
    sides = []
    def wall(e):    # e: indices del borde en orden
        for i in range(len(e) - 1):
            p, q = e[i], e[i + 1]
            sides.append([p, q, q + n]); sides.append([p, q + n, p + n])
    wall(I[:, 0]); wall(I[-1, :]); wall(I[::-1, -1]); wall(I[0, ::-1])
    tris = np.concatenate([bot, top, np.array(sides)]).astype(np.uint32)
    m = M.Manifold(M.Mesh(vert_properties=verts, tri_verts=tris))
    if m.status() != M.Error.NoError or m.volume() <= 0:
        tris = tris[:, ::-1].copy(); m = M.Manifold(M.Mesh(vert_properties=verts, tri_verts=tris))
    assert m.status() == M.Error.NoError, m.status()
    return tool(m)


ZT = Vh[:, 2].max() + 10
Uh = heightfield_solid(hfield, ZT); Ug = heightfield_solid(gfield, ZT)
hair = head ^ Uh
face = head - Ug


def keep_main(m, nm):
    ps = m.decompose()
    if len(ps) == 1: return m, []
    vols = [p.volume() for p in ps]; k = int(np.argmax(vols))
    print('%s: %d astillas sueltas descartadas (mm3: %s)' % (nm, len(ps) - 1, ', '.join('%.1f' % v for i, v in enumerate(vols) if i != k)))
    return ps[k], [v for i, v in enumerate(vols) if i != k]


hair, lost_h = keep_main(hair, 'pelo'); face, lost_f = keep_main(face, 'cara')

# 4) pernos: 3 (izquierda, derecha, atras) donde hay espesor de sobra
hs = ph[:, 2]; ixh, iyh = cell(ph)
above = np.full((nx, ny), np.inf)            # primera superficie de pelo por encima del corte
sel = hs > hfield[ixh, iyh] + 0.2
np.minimum.at(above, (ixh[sel], iyh[sel]), hs[sel])
fs = pf[:, 2]; ixf, iyf = cell(pf)
below = np.full((nx, ny), -np.inf)           # primera superficie de cara por debajo del corte
sel = fs < hfield[ixf, iyf] - 0.2
np.maximum.at(below, (ixf[sel], iyf[sel]), fs[sel])
below = np.maximum(below, zmin_head)
PR = 2.0; PH = A.perno_alto
rad = int(np.ceil((PR + 0.2 + 1.6) / G))
disk = np.hypot(*np.meshgrid(np.arange(-rad, rad + 1), np.arange(-rad, rad + 1))) <= rad
dt = ndimage.distance_transform_edt(dom) * G
thick_up = ndimage.minimum_filter(np.where(dom, above - hfield, -1), footprint=disk)
thick_dn = ndimage.minimum_filter(np.where(dom, hfield - below, -1), footprint=disk)
hmax_d = ndimage.maximum_filter(hfield, footprint=disk); hmin_d = ndimage.minimum_filter(hfield, footprint=disk)
ok = dom & (dt >= PR + 0.2 + 1.6 + G) & (thick_up - (hmax_d - hfield) >= PH + 0.3 + 1.6) & (thick_dn - (hfield - hmin_d) >= 3.0) \
     & (hmax_d - hmin_d <= 2.5 * rad * G)
ang = np.degrees(np.arctan2(GY - ay, GX - ax))
pins = []
for name, a0 in (('izquierda', 180), ('derecha', 0), ('atras', 90)):
    da = np.abs((ang - a0 + 180) % 360 - 180)
    score = np.where(ok & (da < 50), np.minimum(dt, 8) + np.minimum(thick_up, 20) * 0.2 - (hmax_d - hmin_d) - da * 0.02, -1e9)
    i, j = np.unravel_index(np.argmax(score), score.shape)
    if score[i, j] < -1e8: print('  sin lugar para perno', name); continue
    px, py = gx[i], gy[j]; zb = hmin_d[i, j] - 1.5; zt_ = hmax_d[i, j] + PH
    pin = tool(M.Manifold.cylinder(zt_ - zb, PR, PR, 48).translate((px, py, zb)))
    hole = tool(M.Manifold.cylinder(zt_ + 0.3 - (hmin_d[i, j] - 0.5), PR + 0.2, PR + 0.2, 48).translate((px, py, hmin_d[i, j] - 0.5)))
    face = face + pin; hair = hair - hole
    pins.append(dict(lado=name, x=round(px - ax, 1), y=round(py - ay, 1), z_base=round(hfield[i, j], 1),
                     espesor_pelo=round(thick_up[i, j], 1), espesor_cara=round(thick_dn[i, j], 1)))
print('pernos:', pins)
PELO_INFO = dict(conflictos=int(conf.sum()), columnas=int(dom.sum()), h_min=float(hfield[dom].min()), h_max=float(hfield[dom].max()),
                 pernos=pins, astillas_pelo_mm3=lost_h, astillas_cara_mm3=lost_f)
del pieces['cabeza']
pieces['cara'] = face; pieces['pelo'] = hair
