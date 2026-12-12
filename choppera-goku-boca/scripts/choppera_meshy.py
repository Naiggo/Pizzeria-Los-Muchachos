"""Choppera desde el 3MF multicolor de Meshy, en una sola pieza.
Uso: python3 -I choppera_meshy.py MESHY.3mf SALIDA.3mf [--alto 250] [--vaso-diam 100] [--vaso-alto 160]

Que hace (y nada mas):
1. Lee la malla y la pintura por triangulo de Meshy tal cual.
2. Escala: alto total --alto; en planta lo justo para que el vaso entre con --pared mm de pared.
3. Resta un cilindro recto (el hueco del vaso) desde la boca hacia abajo.
4. Los triangulos que no toca el corte conservan su pintura original exacta (mismo orden de vertices);
   los que corta el hueco toman el color dominante del triangulo original; las paredes del hueco van del color de la boca.
"""
import sys, os, re, json, zipfile, argparse, io
import numpy as np, manifold3d as M, trimesh
from shapely.geometry import Polygon, Point

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('out')
ap.add_argument('--alto', type=float, default=250.0)
ap.add_argument('--vaso-diam', type=float, default=100.0)
ap.add_argument('--vaso-alto', type=float, default=160.0)
ap.add_argument('--holgura', type=float, default=0.75)       # por lado
ap.add_argument('--tol-espiga', type=float, default=0.35)  # agujero de la espiga: este valor mas ancho que la espiga (diametro)
ap.add_argument('--asoma', type=float, default=8.0)          # cuanto sobresale el vaso de la boca
ap.add_argument('--pared', type=float, default=3.2)
ap.add_argument('--ancho-max', type=float, default=236.0)
ap.add_argument('--remap', default='', help='estados de Meshy -> filamentos, p.ej. 1:2,2:3,3:1,4:2,5:4')
ap.add_argument('--pintura', default='', help='script que repinta (recibe V2, F, codes, SIMPLE, dom)')
ap.add_argument('--colores', default='#284A82,#0B0C0D,#F7C1AE,#E9B62A')
A = ap.parse_args()

z = zipfile.ZipFile(A.src)
obj = [n for n in z.namelist() if n.startswith('3D/Objects/')][0]
txt = z.read(obj)
V = np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"', txt), dtype=np.float64)
tri = re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"(?: paint_color="([^"]*)")?', txt)
F = np.array([[int(a), int(b), int(c)] for a, b, c, _ in tri], dtype=np.int64)
codes = [p.decode() for *_, p in tri]
print('Meshy: %d vertices, %d triangulos' % (len(V), len(F)))

def dominante(code):
    """estado (filamento) que ocupa mas area en un codigo TriangleSelector de Bambu"""
    if not code: return 1
    nib = [int(ch, 16) for ch in reversed(code)]; i = 0; cnt = {}
    def node(w):
        nonlocal i
        n = nib[i]; i += 1; sp = n & 3
        if sp == 0:
            st = n >> 2
            if st == 3: st = nib[i] + 3; i += 1
            cnt[st] = cnt.get(st, 0) + w
        else:
            for _ in range(sp + 1): node(w / (sp + 1))
    try: node(1.0)
    except IndexError: pass
    return max(cnt, key=cnt.get) if cnt else 1
_cache = {}
def dom(code):
    if code not in _cache: _cache[code] = dominante(code)
    return _cache[code]
SIMPLE = {1: '4', 2: '8', 3: '0C', 4: '1C', 5: '2C', 6: '3C', 7: '4C'}

def recodificar(code, mapa):
    """cambia los estados de un codigo TriangleSelector de Bambu (respeta la subdivision)"""
    if not code: return SIMPLE[mapa.get(1, 1)]
    nib = [int(ch, 16) for ch in reversed(code)]; i = 0; out = []
    def node():
        nonlocal i
        n = nib[i]; i += 1; sp = n & 3
        if sp == 0:
            st = n >> 2
            if st == 3: st = nib[i] + 3; i += 1
            st = mapa.get(st, st)
            if st < 3: out.append(st << 2)
            else: out.extend([12, st - 3])
        else:
            out.append(n)
            for _ in range(sp + 1): node()
    node()
    return ''.join('%X' % x for x in reversed(out))
if A.remap:
    mapa = {int(a_): int(b_) for a_, b_ in (t_.split(':') for t_ in A.remap.split(','))}
    cache_ = {}
    for i_, c_ in enumerate(codes):
        if c_ not in cache_: cache_[c_] = recodificar(c_, mapa)
        codes[i_] = cache_[c_]
    print('colores de Meshy reasignados:', mapa, '(%d codigos distintos)' % len(cache_))

# ---- eje y perfil (en unidades de Meshy, Z arriba)
V[:, 2] -= V[:, 2].min()
H = V[:, 2].max()
mesh = trimesh.Trimesh(V, F, process=False)
zs = np.linspace(0.2 * H, 0.97 * H, 80)
secs = []
for zz in zs:
    s = mesh.section([0, 0, 1], [0, 0, zz]); poly = None
    if s is not None:
        for q in sorted([Polygon(e[:, :2]).buffer(0) for e in s.discrete if len(e) > 3], key=lambda q: -q.area):
            poly = q if poly is None else poly.symmetric_difference(q)
    secs.append(poly)
def exterior_dist(q, P):
    if q is None: return 0.0
    gs = [q] if q.geom_type == 'Polygon' else list(q.geoms)
    for g in gs:
        f = Polygon(g.exterior)
        if f.contains(P): return f.exterior.distance(P)
    return 0.0
def hueco(q):
    if q is None: return False
    return any(len(g.interiors) for g in ([q] if q.geom_type == 'Polygon' else q.geoms))
# boca: la seccion mas alta que todavia tiene el hueco de la cabeza
con_hueco = [i for i, q in enumerate(secs) if hueco(q)]
z_boca = zs[max(con_hueco)] if con_hueco else 0.93 * H
# refinamos la boca: vertices con normal hacia arriba alrededor de esa altura
fn = mesh.face_normals; fc = mesh.triangles_center
up = (fn[:, 2] > 0.9) & (np.abs(fc[:, 2] - z_boca) < 0.03 * H)
if up.any(): z_boca = float(np.median(fc[up, 2]))
c0 = Polygon(secs[len(secs) // 2].convex_hull.exterior).centroid if secs[len(secs) // 2] is not None else Point(0, 0)
best = None
for dx in np.linspace(-0.06, 0.06, 25) * H:
    for dy in np.linspace(-0.06, 0.06, 25) * H:
        P = Point(c0.x + dx, c0.y + dy)
        r = np.array([exterior_dist(q, P) for q in secs])
        sel = zs <= z_boca
        v = r[sel].min()
        if best is None or v > best[0]: best = (v, P.x, P.y)
r_min, ax, ay = best
print('eje (%.3f, %.3f), boca z=%.3f (%.1f%% del alto), radio exterior minimo %.4f' % (ax, ay, z_boca, 100 * z_boca / H, r_min))

# ---- escalas
sz = A.alto / H
R_cav = A.vaso_diam / 2 + A.holgura
z_boca_mm = z_boca * sz
prof = A.vaso_alto - A.asoma
z_fondo = z_boca_mm - prof
# radio exterior minimo solo en el tramo del hueco
sel = (zs * sz >= z_fondo - 3) & (zs <= z_boca)
rr = np.array([exterior_dist(q, Point(ax, ay)) for q in secs])[sel].min()
sxy = max(sz, (R_cav + A.pared) / rr)
print('escala: alto x%.2f, planta x%.2f (%.0f%% mas ancho que la proporcion original)' % (sz, sxy, 100 * (sxy / sz - 1)))
V2 = np.c_[(V[:, 0] - ax) * sxy, (V[:, 1] - ay) * sxy, V[:, 2] * sz]
print('medidas: %.1f x %.1f x %.1f mm, boca a z=%.1f, fondo del hueco a z=%.1f' % (*(V2.max(0) - V2.min(0)), z_boca_mm, z_fondo))
if A.pintura:
    _cache.clear(); g_ = dict(globals()); g_['__file__'] = os.path.abspath(A.pintura); exec(compile(open(A.pintura).read(), A.pintura, 'exec'), g_); _cache.clear()
    V2, F, codes = g_['V2'], g_['F'], g_['codes']          # la pintura puede subdividir la malla localmente
assert z_fondo > 3, 'el hueco atraviesa la base'

# ---- solido de Meshy (face_id = indice del triangulo de Meshy, para conservar su pintura)
from scipy.spatial import cKDTree
fig = M.Manifold(M.Mesh(vert_properties=V2.astype(np.float32), tri_verts=F.astype(np.uint32), face_id=np.arange(len(F), dtype=np.uint32)))
assert fig.status() == M.Error.NoError, fig.status()
otros = set()                                   # ids de los solidos agregados (relleno, hueco, pernos): no son de Meshy
def nuevo(m):
    m = m.as_original(); otros.add(m.original_id()); return m

# ---- relleno del hueco que Meshy dejo en la cabeza (es mas ancho que el vaso y no esta centrado): por rebanadas de 1 mm
tmf = trimesh.Trimesh(V2, F, process=False)
losas = []; zz = z_boca_mm - 0.5
while zz > z_fondo:
    s = tmf.section([0, 0, 1], [0, 0, zz]); hole = None
    if s is not None:
        polys = [Polygon(e[:, :2]).buffer(0) for e in s.discrete if len(e) > 3]
        poly = None
        for q in sorted(polys, key=lambda q: -q.area): poly = q if poly is None else poly.symmetric_difference(q)
        if poly is not None:
            ints = [Polygon(r_) for g in ([poly] if poly.geom_type == 'Polygon' else poly.geoms) for r_ in g.interiors]
            ints = [p_ for p_ in ints if p_.area > 2000]
            if ints: hole = max(ints, key=lambda p_: p_.area)
    if hole is None:
        if losas: break
        zz -= 1.0; continue
    h2 = hole.buffer(0.4, join_style=2).simplify(0.05)
    for g in ([h2] if h2.geom_type == 'Polygon' else h2.geoms):
        cs = M.CrossSection([np.asarray(g.exterior.coords)[:-1]], M.FillRule.EvenOdd)
        top = min(zz + 0.5, z_boca_mm); losas.append(M.Manifold.extrude(cs, top - (zz - 0.5) + 0.01).translate((0, 0, zz - 0.5)))
    zz -= 1.0
z_relleno = zz + 0.5
relleno = nuevo(M.Manifold.batch_boolean(losas, M.OpType.Add)) if losas else None
print('relleno del hueco de la cabeza: %d rebanadas, de z=%.1f a %.1f' % (len(losas), z_relleno, z_boca_mm))

cil = nuevo(M.Manifold.cylinder(A.alto + 20, R_cav, R_cav, 512).translate((0, 0, z_fondo)))
cuerpo = (fig + relleno if relleno is not None else fig) - cil

# ---- puntas del pelo que no entran en la cama: corte plano vertical, pegadas con pernos
piezas = []
bb = cuerpo.bounding_box(); x0, x1 = bb[0], bb[3]; cx = (x0 + x1) / 2
lim = A.ancho_max / 2
PL = 7.0            # profundidad de cada agujero (de cada lado de la junta)
PH = A.tol_espiga / 2   # holgura por lado: el agujero es A.tol_espiga mas ancho que la espiga
BIG = 1000
espigas = []        # (diametro, largo) de cada espiga suelta
def cil_x(largo, rad, x_ini, lado, yv, zv):
    """cilindro sobre el eje x desde x_ini, hacia afuera (lado=+1) o hacia adentro (lado=-1)"""
    c = M.Manifold.cylinder(largo, rad, rad, 32).rotate((0, 90, 0))
    return c.translate((x_ini if lado > 0 else x_ini - largo, yv, zv))
def adentro(m_, sol):
    return (m_ - sol).volume() < 0.002 * m_.volume()
for lado in (-1, 1):
    xc = cx + lado * lim
    if (lado < 0 and x0 >= xc) or (lado > 0 and x1 <= xc): continue
    semi = nuevo(M.Manifold.cube((BIG, BIG, BIG)).translate((xc if lado > 0 else xc - BIG, -BIG / 2, -BIG / 2)))
    punta = cuerpo ^ semi; cuerpo = cuerpo - semi
    # espigas sueltas: agujero en el cuerpo y en la punta; 2 por seccion si entra (asi la punta entra en una sola posicion)
    tr = trimesh.Trimesh(*[np.asarray(a_) for a_ in (punta.to_mesh().vert_properties, punta.to_mesh().tri_verts)], process=False)
    s = tr.section([1, 0, 0], [xc + lado * 0.01, 0, 0])
    n_p = 0
    if s is not None:
        from shapely.ops import polylabel
        for e in s.discrete:
            if len(e) < 4: continue
            g = Polygon(e[:, 1:3]).buffer(0)
            if g.is_empty: continue
            g = max([g] if g.geom_type == 'Polygon' else list(g.geoms), key=lambda q: q.area)
            puestos = []
            for D_, borde in ((5.0, 3.0), (4.0, 2.5), (3.0, 2.0)):
                er = g.buffer(-(D_ / 2 + PH + borde))
                if er.is_empty: continue
                er = max([er] if er.geom_type == 'Polygon' else list(er.geoms), key=lambda q: q.area)
                cands = []
                pts = np.asarray(er.exterior.coords)[:-1]
                if len(pts) >= 2:                              # dos espigas: el par de puntos mas alejados del area valida
                    dd = np.linalg.norm(pts[:, None] - pts[None], axis=2); i_, j_ = np.unravel_index(dd.argmax(), dd.shape)
                    if dd[i_, j_] >= D_ + 2 * PH + 3: cands.append([pts[i_], pts[j_]])
                pc_ = polylabel(er, 0.1); cands.append([np.array([pc_.x, pc_.y])])
                for cand in cands:
                    ok_ = []
                    for yv, zv in cand:
                        ag_c = cil_x(PL, D_ / 2 + PH, xc, -lado, yv, zv)      # en el cuerpo
                        ag_p = cil_x(PL, D_ / 2 + PH, xc, lado, yv, zv)       # en la punta
                        prof_p = PL
                        if not adentro(ag_p, punta):
                            prof_p = 4.0; ag_p = cil_x(prof_p, D_ / 2 + PH, xc, lado, yv, zv)
                        if adentro(ag_c, cuerpo) and adentro(ag_p, punta): ok_.append((yv, zv, ag_c, ag_p, prof_p))
                    if len(ok_) == len(cand): puestos = [(D_,) + q for q in ok_]; break
                if puestos: break
            for D_, yv, zv, ag_c, ag_p, prof_p in puestos:
                cuerpo = cuerpo - nuevo(ag_c); punta = punta - nuevo(ag_p); n_p += 1
                espigas.append((D_, PL + prof_p - 0.6))
    for k_, p_ in enumerate(sorted(punta.decompose(), key=lambda q: -q.volume())):
        if p_.volume() < 50: continue
        piezas.append(('pelo_%s_%d' % ('izq' if lado < 0 else 'der', k_ + 1), p_, lado))
    print('lado %+d: corte en x=%.1f, %d espigas, %d puntas' % (lado, xc, n_p, sum(1 for q in piezas if q[2] == lado)))
cuerpo = max(cuerpo.decompose(), key=lambda q: q.volume())
piezas.insert(0, ('choppera', cuerpo, 0))

# ---- pintura: los triangulos intactos conservan el codigo de Meshy; el resto, el color dominante del triangulo de Meshy mas cercano
V32 = V2.astype(np.float32); codes_a = np.array(codes, object)
tree = cKDTree(V2[F].mean(1))
def pintar(m):
    mg = m.to_mesh()
    VO = np.asarray(mg.vert_properties)[:, :3].astype(np.float64); FO = np.asarray(mg.tri_verts).astype(np.int64)
    rid = np.asarray(mg.run_original_id); rix = np.asarray(mg.run_index); fid = np.asarray(mg.face_id)
    run_of = np.searchsorted(rix[1:], np.arange(len(FO)) * 3, side='right')
    orig = np.where(np.isin(rid[run_of], list(otros)), -1, fid).astype(np.int64)
    Fo = FO.copy(); oc = np.empty(len(FO), object)
    ok = orig >= 0; idx = np.nonzero(ok)[0]
    A_ = VO[FO[idx]]; B_ = V32[F[orig[idx]]].astype(np.float64)
    match = np.full(len(idx), -1)
    for s_ in range(3):
        m_ = (match < 0) & (np.abs(np.roll(A_, -s_, 1) - B_).max((1, 2)) < 1e-4); match[m_] = s_
    for s_ in range(3):
        sel_ = idx[match == s_]; Fo[sel_] = np.roll(FO[sel_], -s_, 1)
    oc[idx[match >= 0]] = codes_a[orig[idx[match >= 0]]]
    cutk = idx[match < 0]; oc[cutk] = [SIMPLE[dom(codes[o])] for o in orig[cutk]]
    newk = np.nonzero(~ok)[0]
    if len(newk):
        _, nn = tree.query(VO[FO[newk]].mean(1)); oc[newk] = [SIMPLE[dom(codes[o])] for o in nn]
        cn_ = VO[FO[newk]].mean(1); junta = np.abs(cn_[:, 0] - cx) > lim - PL - 2     # caras del corte de las puntas y pernos: negro (pelo)
        oc[newk[junta]] = SIMPLE[2]
    print('  pintura: %d triangulos intactos (codigo de Meshy), %d cortados, %d nuevos' % ((match >= 0).sum(), len(cutk), len(newk)))
    return VO, Fo, oc

salida = []
for nombre, m, lado in piezas:
    print(nombre, '%.1f cm3' % (m.volume() / 1000))
    VO, Fo, oc = pintar(m); salida.append(dict(nombre=nombre, V=VO, F=Fo, codes=oc, lado=lado, mf=m))
# espigas sueltas: acostadas (mas fuertes al corte que paradas), con chaflan de 0.5 mm y una cara plana de 0.4 mm para apoyar
if espigas:
    tot = None
    for k_, (D_, L_) in enumerate(espigas):
        r_ = D_ / 2; ch = 0.5
        e_ = (M.Manifold.cylinder(ch, r_ - ch, r_, 32) + M.Manifold.cylinder(L_ - 2 * ch, r_, r_, 32).translate((0, 0, ch))
              + M.Manifold.cylinder(ch, r_, r_ - ch, 32).translate((0, 0, L_ - ch)))
        e_ = e_.rotate((0, 90, 0)).translate((0, k_ * (D_ + 5), r_))
        tot = e_ if tot is None else tot + e_
    tot = tot ^ M.Manifold.cube((1000, 1000, 1000)).translate((-500, -500, 0.4))
    mg_ = tot.to_mesh(); VO = np.asarray(mg_.vert_properties)[:, :3].astype(np.float64); Fo = np.asarray(mg_.tri_verts).astype(np.int64)
    salida.append(dict(nombre='espigas', V=VO, F=Fo, codes=np.array([SIMPLE[2]] * len(Fo), object), lado=0, mf=tot))
    print('espigas: %d (%s)' % (len(espigas), ', '.join('O%.0f x %.1f mm' % e for e in espigas)))

# ---- validacion
VO, Fo = salida[0]['V'], salida[0]['F']
tm = trimesh.Trimesh(VO, Fo, process=False)
c = tm.triangles_center; rc = np.hypot(c[:, 0], c[:, 1])
inside = (c[:, 2] > z_fondo + 1) & (c[:, 2] < z_boca_mm - 1)
val = dict(piezas=[dict(nombre=p['nombre'], estanca=bool(trimesh.Trimesh(p['V'], p['F'], process=False).is_watertight),
                        volumen_cm3=round(p['mf'].volume() / 1000, 1), medidas_mm=[round(x, 1) for x in (p['V'].max(0) - p['V'].min(0))]) for p in salida],
           radio_min_hueco_mm=round(float(rc[inside].min()), 2), radio_hueco_mm=R_cav, boca_z_mm=round(z_boca_mm, 1), fondo_hueco_z_mm=round(z_fondo, 1),
           escala_alto=round(sz, 3), escala_planta=round(sxy, 3))
pts, dirs = [], []
for zz in np.linspace(z_fondo + 2, z_boca_mm - 2, 60):
    for t in np.radians(np.arange(0, 360, 2)):
        d = np.array([np.cos(t), np.sin(t), 0]); pts.append(np.array([0, 0, zz]) + d * (R_cav + 0.05)); dirs.append(d)
pts, dirs = np.array(pts), np.array(dirs)
loc, ir, _ = tm.ray.intersects_location(pts, dirs, multiple_hits=False)
dd = np.full(len(pts), np.inf); dd[ir] = np.linalg.norm(loc - pts[ir], axis=1)
val['pared_min_mm'] = round(float(dd.min()), 2); val['pared_p5_mm'] = round(float(np.percentile(dd, 5)), 2)
w_ = np.argsort(dd)[:5]; print('paredes mas finas (x,y,z,mm):', [tuple(np.round([*pts[k_], dd[k_]], 1)) for k_ in w_])
print('validacion', json.dumps(val))

# ---- 3MF Bambu: una placa por pieza; la choppera parada, las puntas apoyadas sobre la cara del corte
def colocar(p):
    V_ = p['V'].copy()
    if p['lado']:                              # cara del corte (x = xc) hacia la cama
        R = np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float) if p['lado'] > 0 else np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], float)
        V_ = V_ @ R.T
    V_[:, :2] -= (V_[:, :2].max(0) + V_[:, :2].min(0)) / 2; V_[:, 2] -= V_[:, 2].min()
    return V_
head_xml = z.read(obj).decode(); head_xml = head_xml[:head_xml.index('<resources>')]
def obj_xml(V_, F_, oc):
    b = io.StringIO()
    b.write(head_xml + ' <resources>\n  <object id="1" type="model">\n   <mesh>\n    <vertices>\n')
    b.write(''.join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>\n' % tuple(p) for p in V_))
    b.write('    </vertices>\n    <triangles>\n')
    b.write(''.join(('     <triangle v1="%d" v2="%d" v3="%d" paint_color="%s"/>\n' % (x, y, w, cc)) if cc else
                    ('     <triangle v1="%d" v2="%d" v3="%d"/>\n' % (x, y, w)) for (x, y, w), cc in zip(F_, oc)))
    b.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
    return b.getvalue()
def write_3mf(path, items):
    objs, builds, rels, cobj, cplate = [], [], [], [], []
    for i, (nm, V_, F_, oc, ext) in enumerate(items):
        oid = 2 * i + 2; pth = '/3D/Objects/object_%d.model' % (i + 1)
        cols_ = int(np.ceil(np.sqrt(len(items)))); px = (i % cols_) * 256 * 1.2 + 128; py = -(i // cols_) * 256 * 1.2 + 128
        objs.append(f'  <object id="{oid}" type="model">\n   <components>\n    <component p:path="{pth}" objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>\n')
        builds.append(f'  <item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {px:.2f} {py:.2f} 0" printable="1"/>\n')
        rels.append(f' <Relationship Target="{pth}" Id="rel-{i + 1}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
        cobj.append(f'  <object id="{oid}">\n    <metadata key="name" value="{nm}"/>\n    <metadata key="extruder" value="{ext}"/>\n'
                    f'    <part id="1" subtype="normal_part">\n      <metadata key="name" value="{nm}"/>\n      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
                    f'      <metadata key="extruder" value="{ext}"/>\n      <mesh_stat face_count="{len(F_)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>\n    </part>\n  </object>\n')
        cplate.append(f'  <plate>\n    <metadata key="plater_id" value="{i + 1}"/>\n    <metadata key="plater_name" value="{nm}"/>\n    <metadata key="locked" value="false"/>\n'
                      f'    <model_instance>\n      <metadata key="object_id" value="{oid}"/>\n      <metadata key="instance_id" value="0"/>\n      <metadata key="identify_id" value="{i + 1}"/>\n    </model_instance>\n  </plate>\n')
    main = z.read('3D/3dmodel.model').decode()
    main = main[:main.index('<resources>')] + '<resources>\n' + ''.join(objs) + ' </resources>\n <build>\n' + ''.join(builds) + ' </build>\n</model>\n'
    main = main.replace('</metadata>\n <resources>', '</metadata>\n <metadata name="Title">Choppera Goku Boca</metadata>\n <resources>', 1)
    ps = json.loads(z.read('Metadata/project_settings.config'))
    ps['filament_colour'] = [c_ + 'FF' for c_ in A.colores.split(',')]; ps['printer_model'] = 'Bambu Lab P2S'
    cfg = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + ''.join(cobj) + ''.join(cplate) + '  <assemble>\n  </assemble>\n</config>\n'
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zo:
        zo.writestr('[Content_Types].xml', z.read('[Content_Types].xml')); zo.writestr('_rels/.rels', z.read('_rels/.rels'))
        zo.writestr('3D/_rels/3dmodel.model.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + ''.join(rels) + '</Relationships>\n')
        zo.writestr('3D/3dmodel.model', main)
        for i, (nm, V_, F_, oc, ext) in enumerate(items): zo.writestr('3D/Objects/object_%d.model' % (i + 1), obj_xml(V_, F_, oc))
        zo.writestr('Metadata/model_settings.config', cfg); zo.writestr('Metadata/project_settings.config', json.dumps(ps, indent=4))
import os
base = A.out.rsplit('.', 1)[0]; os.makedirs(base, exist_ok=True)
items = []
for i, p in enumerate(salida, 1):
    ext = 2 if (p['lado'] or p['nombre'] == 'espigas') else 1
    it = ('%d_%s' % (i, p['nombre']), colocar(p), p['F'], p['codes'], ext); items.append(it)
    write_3mf(os.path.join(base, '%02d_%s.3mf' % (i, p['nombre'])), [it])
    val['piezas'][i - 1]['medidas_impresion_mm'] = [round(x, 1) for x in (it[1].max(0) - it[1].min(0))]
write_3mf(A.out, items)
json.dump(val, open(os.path.join(base, 'reporte.json'), 'w'), indent=1)
np.savez_compressed(base + '_malla.npz', **{'%s_%s' % (k_, p['nombre']): v_ for p in salida for k_, v_ in (('V', p['V']), ('F', p['F']), ('col', np.array([dom(c_) for c_ in p['codes']], np.int8)))})
print('listo', A.out)
