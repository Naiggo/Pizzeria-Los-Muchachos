"""Arma la choppera: escala, cavidad conica para el vaso, nucleo de refuerzo y 3MF multicolor (Bambu/Orca).

Uso (medidas en mm, todas opcionales salvo las rutas):
  python3 -I build_choppera.py MESH_PINTADA_PKL META_DIR SALIDA_3MF \
      --boca 85 --base 70 --alto 140 --sobresale 8 --holgura 0.75 --piso 4 --pared 2.5 [--escala S]

  --boca       diametro EXTERIOR de la boca del vaso (arriba)
  --base       diametro EXTERIOR de la base del vaso (abajo); igual a --boca si es cilindrico
  --alto       alto total del vaso
  --sobresale  cuanto queda el vaso por encima del borde de la cabeza
  --holgura    juego radial entre vaso y figura
  --piso       espesor minimo del fondo de la cavidad
  --pared      pared minima alrededor de la cavidad (se garantiza con un nucleo interno)
  --escala     fuerza una escala (si no, calcula la minima que cumple)

META_DIR: carpeta con Metadata/project_settings.config del 3MF original de Meshy.
Paleta de extrusores: 1 blanco, 2 piel, 3 azul, 4 amarillo, 5 negro.
"""
import argparse, json, os, pickle, sys, zipfile, io, uuid
import numpy as np
import manifold3d as M
import trimesh
from shapely.geometry import Point, Polygon

ap = argparse.ArgumentParser()
ap.add_argument('mesh'); ap.add_argument('meta'); ap.add_argument('out')
ap.add_argument('--boca', type=float, default=85); ap.add_argument('--base', type=float, default=70)
ap.add_argument('--alto', type=float, default=140); ap.add_argument('--sobresale', type=float, default=8)
ap.add_argument('--holgura', type=float, default=0.75); ap.add_argument('--piso', type=float, default=4)
ap.add_argument('--pared', type=float, default=2.5); ap.add_argument('--escala', type=float)
ap.add_argument('--chaflan', type=float, default=0.8)
ap.add_argument('--smax', type=float, default=4.5)
ap.add_argument('--proporcion', choices=['uniforme', 'ancha'], default='uniforme',
                help='uniforme: misma escala en X/Y/Z. ancha: Z minima por profundidad y X/Y minima por pared (figura mas petisa)')
ap.add_argument('--alto-max', type=float, help='fija la escala para este alto total (mm) e infla el cuerpo donde falte pared')
ap.add_argument('--partes', action='store_true', help='separa en base / torso / cabeza con encastres')
ap.add_argument('--cortes', default='14.5,36.5', help='alturas de corte en unidades del modelo original (0-75): base/torso, torso/cabeza')
ap.add_argument('--encastre-alto', type=float, default=4.0)
ap.add_argument('--encastre-holgura', type=float, default=0.2)
ap.add_argument('--encastre-pollera', type=float, default=2.0, help='espesor de la pared externa de la pieza de abajo en el encastre (incluye holgura)')
ap.add_argument('--pared-encastre', type=float, default=5.0, help='pared minima alrededor del vaso en la zona de cada corte')
ap.add_argument('--por-color', action='store_true', help='cada color es una pieza aparte (estructurales + incrustaciones + escudo)')
ap.add_argument('--inflado', choices=['radial', 'angular'], default='radial', help='radial: se infla igual en toda la vuelta (lo que falte en el punto mas fino); angular: solo donde falta pared, segun el angulo (no ensancha costados ni brazos)')
ap.add_argument('--pared-color', type=float, default=4.8, help='pared minima alrededor del vaso en modo por color (rebaje de incrustacion + 1.6 + juego)')
ap.add_argument('--voxel', type=float, default=0.5, help='por color: lado del voxel para separar piezas estructurales (mm)')
ap.add_argument('--suavizado', type=float, default=0.8, help='por color: sigma del suavizado de las interfaces (en voxeles)')
ap.add_argument('--inlay-prof', type=float, default=2.0, help='por color: profundidad del rebaje de las incrustaciones (mm)')
ap.add_argument('--juego', type=float, default=0.12, help='por color: holgura por lado entre piezas (mm)')
ap.add_argument('--ancho-min', type=float, default=2.0, help='por color: ancho minimo imprimible de una incrustacion (mm); lo mas fino se engrosa')
ap.add_argument('--area-min', type=float, default=3.0, help='por color: restos sueltos de menos area (mm2) dentro de una pieza se descartan')
ap.add_argument('--isla-min', type=float, default=15.0, help='por color: islas de color de menos area (mm2) no son pieza: toman el color de alrededor')
ap.add_argument('--unir-mm', type=float, default=5.0, help='por color: fragmentos del mismo color a menos de esta distancia forman una sola pieza')
ap.add_argument('--doblar-pelo', type=float, default=2.0, help='por color/hibrida: los mechones que suben por encima del borde y cruzarian el chaflan se doblan hacia afuera con este margen (mm); 0 = no doblar (queda un corte recto)')
ap.add_argument('--cono', type=float, default=50.0, help='por color: una incrustacion se parte solo si sus normales superan este angulo (grados) respecto de su eje')
ap.add_argument('--cono-zapa', type=float, default=60.0, help='por color: cono (grados) para los detalles de zapatilla; de cada detalle queda solo la parte de una orientacion')
ap.add_argument('--unir-zapa', type=float, default=20.0, help='por color: en las zapatillas, fragmentos del mismo color a menos de esto (mm) son una sola pieza')
ap.add_argument('--lado-min', type=float, default=4.0, help='por color: incrustaciones con huella menor a esto (mm) se fusionan con la pieza de abajo')
ap.add_argument('--puente-alto', type=float, default=0.8, help='por color: espesor del puente oculto que une letras/partes de una incrustacion (mm)')
ap.add_argument('--puente-ancho', type=float, default=2.5, help='por color: ancho del puente oculto (mm)')
ap.add_argument('--perno-d', type=float, default=3.5, help='por color: diametro de los pernos de encastre (mm)')
ap.add_argument('--perno-holgura', type=float, default=0.2, help='por color: holgura radial perno/agujero (mm)')
ap.add_argument('--perno-largo', type=float, default=4.0, help='por color: largo del perno que entra en la otra pieza (mm)')
ap.add_argument('--parche-prof', type=float, default=2.5, help='por color: espesor del parche del escudo (mm)')
ap.add_argument('--parche-relieve', type=float, default=0.6, help='por color: relieve amarillo del escudo sobre la base azul (mm)')
ap.add_argument('--solo-calculo', action='store_true', help='solo calcula escala y medidas, no arma el 3MF')
ap.add_argument('--cama', type=float, default=256, help='lado de la cama en mm (X1/P1/A1: 256)')
A = ap.parse_args()

v, f, col = pickle.load(open(A.mesh, 'rb'))
tm = trimesh.Trimesh(v, f, process=False)

# ---------- secciones del modelo (unidades de modelo) ----------
zs = np.arange(8.0, v[:, 2].max(), 0.25)
secs = []
for z in zs:
    s = tm.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    polys = [] if s is None else [Polygon(p.exterior) for p in s.to_2D(to_2D=np.eye(4))[0].polygons_full]
    secs.append(polys)


def dist_profile(cx, cy):
    """Distancia del eje al borde exterior en cada seccion (-1 si el eje queda afuera)."""
    P = Point(cx, cy); out = np.full(len(zs), -1.0)
    for i, polys in enumerate(secs):
        for q in polys:
            if q.contains(P):
                out[i] = q.exterior.distance(P); break
    return out


r_mouth = A.boca / 2 + A.holgura; r_base = A.base / 2 + A.holgura
D = A.alto - A.sobresale                     # profundidad de la cavidad
taper = (r_mouth - r_base) / A.alto          # mm de radio por mm de alto


def check(sxy, sz, d):
    """(ok, margen_min, z_tope, z_fondo, motivo) para escalas sxy (X/Y) y sz (Z) con perfil d."""
    inside = d > 0
    top_i = np.nonzero(inside)[0].max()          # borde superior de la cabeza
    bot_i = top_i
    while bot_i > 0 and inside[bot_i - 1]: bot_i -= 1   # debajo: piernas separadas
    z_top = zs[top_i] * sz; z_solid = zs[bot_i] * sz
    z_bot = z_top - D
    if z_bot - A.piso < z_solid:
        return False, z_bot - A.piso - z_solid, z_top, z_bot, 'no hay altura (el piso caeria entre las piernas)'
    m = np.inf
    for i in range(bot_i, top_i + 1):
        z = zs[i] * sz
        if z < z_bot - A.piso: continue
        r = r_base + taper * max(z - z_bot, 0)
        m = min(m, d[i] * sxy - (r + A.pared))
    return m >= 0, m, z_top, z_bot, ('ok' if m >= 0 else 'pared fina')


def need_sxy(sz, d):
    """Escala X/Y minima para que la pared cumpla con escala Z = sz (None si no hay altura)."""
    inside = d > 0
    top_i = np.nonzero(inside)[0].max(); bot_i = top_i
    while bot_i > 0 and inside[bot_i - 1]: bot_i -= 1
    z_top = zs[top_i] * sz; z_bot = z_top - D
    if z_bot - A.piso < zs[bot_i] * sz: return None
    idx = np.arange(bot_i, top_i + 1); z = zs[idx] * sz
    idx = idx[z >= z_bot - A.piso]; z = zs[idx] * sz
    r = r_base + taper * np.maximum(z - z_bot, 0) + A.pared
    return float(np.max(r / d[idx]))


grid = np.arange(1.5, A.smax + 1e-9, 0.005)
cands = [(x, y) for x in np.arange(-0.5, 2.51, 0.25) for y in np.arange(-2.0, 1.51, 0.25)]
profiles = {}
for c in cands:
    d = dist_profile(*c)
    if (d > 0).sum() >= 10: profiles[c] = d
best = None
for c, d in profiles.items():
    opts = []
    for g in grid:
        nx = need_sxy(g, d)
        if nx is None: continue
        if A.escala or A.alto_max:
            fixed = A.escala or A.alto_max / (v[:, 2].max() - v[:, 2].min())
            if abs(g - fixed) < 0.003: opts.append((fixed, fixed))
        elif A.proporcion == 'uniforme':
            if nx <= g: opts.append((g, g)); break
        else:
            sx = max(g, nx)
            if sx <= A.smax: opts.append((sx, g))
    for sx, szz in opts:
        key = sx * sx * szz
        if A.alto_max:   # escala fija: elegir el eje que menos hay que inflar
            d_ = profiles[c]; nx_ = need_sxy(szz, d_)
            key = nx_ if nx_ is not None else 1e9
        if best is None or key < best[0]: best = (key, sx, szz, c)
if best is None:
    print(f'NO ENTRA: ni con escala {A.smax} (alto ~{v[:,2].max()*A.smax:.0f} mm) se logra la pared/altura pedida. '
          'Use un vaso mas angosto o bajo, menos --pared, o suba --smax.'); sys.exit(2)
_, sxy, sz, (cx, cy) = best
ok, margin, z_top, z_bot, why = check(sxy, sz, profiles[(cx, cy)])
if not ok and A.alto_max and why == 'pared fina':
    print(f'escala fija por --alto-max: se infla el cuerpo para lograr la pared (faltaban {-margin:.1f} mm)')
elif not ok:
    print(f'AVISO: con la escala forzada {A.escala} NO cumple ({why}, margen {margin:.2f} mm)')
print(f'escala X/Y {sxy:.2f}  Z {sz:.2f}  eje modelo ({cx:.2f},{cy:.2f})  borde superior z={z_top:.1f}  '
      f'fondo cavidad z={z_bot:.1f}  margen extra de pared {margin:.2f} mm')

if A.solo_calculo:
    bb = (v.max(0) - v.min(0)) * np.array([sxy, sxy, sz])
    print('medidas aprox  ancho %.0f  prof %.0f  alto %.0f mm' % tuple(bb)); sys.exit(0)

# ---------- solidos ----------
V = v * np.array([sxy, sxy, sz]); ax, ay = cx * sxy, cy * sxy
CUTS = [float(c) * sz for c in A.cortes.split(',')] if A.partes else []
def wall_req(z):
    w = np.full(np.shape(z), A.pared, float)
    for c in CUTS:
        w = np.where(np.abs(np.asarray(z) - c) <= A.encastre_alto + 6, np.maximum(w, A.pared_encastre), w)
    if A.por_color: w = np.maximum(w, A.pared_color)
    return w
if (A.alto_max and margin < 0) or A.partes or A.por_color:
    from scipy import ndimage
    d = profiles[(cx, cy)]; zr = zs * sz
    Rz = lambda z: r_base + taper * np.maximum(z - z_bot, 0) + wall_req(z)
    act = (d > 0) & (zr >= z_bot - A.piso - 1) & (zr <= z_top + 0.5)
    delta = np.where(act, np.maximum(0, Rz(zr) + 0.4 - d * sxy), 0)
    step = zs[1] - zs[0]
    delta = ndimage.maximum_filter1d(delta, int(round(8 / (step * sz))) | 1)
    delta = ndimage.gaussian_filter1d(delta, 4 / (step * sz))
    rho = np.hypot(V[:, 0] - ax, V[:, 1] - ay)
    R = Rz(V[:, 2])
    if A.inflado == 'angular':
        # deficit por altura y angulo: rayo desde el eje hasta el primer borde exterior de cada seccion
        from shapely.geometry import LineString
        NA = 72; th = np.arange(NA) * 2 * np.pi / NA; P0 = Point(cx, cy)
        Dz = np.zeros((len(zs), NA))
        for i in np.nonzero(act)[0]:
            q = next((q for q in secs[i] if q.contains(P0)), None)
            if q is None: continue
            for j, t in enumerate(th):
                ray = LineString([(cx, cy), (cx + 50 * np.cos(t), cy + 50 * np.sin(t))])
                x_ = ray.intersection(q.exterior)
                pts = [g for g in getattr(x_, 'geoms', [x_]) if not g.is_empty]
                r_ = min(P0.distance(g) for g in pts) * sxy if pts else 0.0
                Dz[i, j] = max(0.0, Rz(zr[i]) + 0.4 - r_)
        nth = 3                                        # +-15 grados
        Dz = ndimage.maximum_filter(Dz, size=(int(round(8 / (step * sz))) | 1, 2 * nth + 1), mode=('nearest', 'wrap'))
        Dz = ndimage.gaussian_filter(Dz, sigma=(4 / (step * sz), 2), mode=('nearest', 'wrap'))
        tv = np.mod(np.arctan2(V[:, 1] - ay, V[:, 0] - ax), 2 * np.pi) / (2 * np.pi / NA)
        zi = np.interp(V[:, 2], zr, np.arange(len(zr)), left=-1, right=-1)
        ok_ = zi >= 0; zi = np.clip(zi, 0, len(zr) - 1.001); z0 = zi.astype(int); fz = zi - z0
        t0 = np.floor(tv).astype(int) % NA; t1 = (t0 + 1) % NA; ft = tv - np.floor(tv)
        dz = ((1 - fz) * ((1 - ft) * Dz[z0, t0] + ft * Dz[z0, t1]) + fz * ((1 - ft) * Dz[z0 + 1, t0] + ft * Dz[z0 + 1, t1])) * ok_
        b = 2 * dz + 6; delta = Dz.max(1)
    else:
        dz = np.interp(V[:, 2], zr, delta, left=0, right=0); b = 3 * dz + 6
    w = np.clip((R + b - rho) / b, 0, 1)            # 1 dentro de R, baja lineal a 0 en R+b (monotono)
    push = dz * w
    ux = (V[:, 0] - ax) / np.maximum(rho, 1e-9); uy = (V[:, 1] - ay) / np.maximum(rho, 1e-9)
    V[:, 0] += ux * push; V[:, 1] += uy * push
    if delta.max() > 0: print('inflado del cuerpo: maximo %.1f mm (z=%.0f mm), %d vertices movidos' % (delta.max(), zr[delta.argmax()], int((push > 0.05).sum())))
if A.por_color and A.doblar_pelo > 0 and A.chaflan > 0:
    # mechones por encima del borde: en vez de que el chaflan (cono a 45 grados) los corte en recto, se doblan hacia
    # afuera lo justo para librarlo (+ margen). El corrimiento crece con la altura (la punta se curva, no se aplasta)
    # y es suave alrededor del eje (bins de angulo y altura, maximo acumulado hacia arriba, filtro gaussiano).
    from scipy import ndimage as _nd
    c_ = A.chaflan; zc_ = z_top - c_; r_c = r_base + taper * (zc_ - z_bot)
    Rc = lambda z: r_c + np.maximum(z - zc_, 0) + A.doblar_pelo
    rho = np.hypot(V[:, 0] - ax, V[:, 1] - ay); th = np.arctan2(V[:, 1] - ay, V[:, 0] - ax)
    up = V[:, 2] > z_top + 1.5                                       # solo lo que sobresale (no la tapa de la cabeza)
    need = np.where(up, np.maximum(0, Rc(V[:, 2]) - rho), 0)
    if need.max() > 0:
        nb_t, dzb = 180, 0.5
        zb0 = z_top + 0.5; nz_ = int(np.ceil((V[:, 2].max() - zb0) / dzb)) + 2
        ti = ((th + np.pi) / (2 * np.pi) * nb_t).astype(int) % nb_t; zi = np.clip(((V[:, 2] - zb0) / dzb).astype(int), 0, nz_ - 1)
        G = np.zeros((nb_t, nz_)); np.maximum.at(G, (ti[up], zi[up]), need[up])
        G = np.maximum.accumulate(G, axis=1)                         # lo de mas arriba se corre al menos lo de abajo
        G = _nd.maximum_filter(G, size=(5, 1), mode='wrap')
        G = _nd.gaussian_filter(G, sigma=(3, 4), mode=('wrap', 'nearest')) * 1.15
        ramp = np.clip((V[:, 2] - zb0) / 4.0, 0, 1); ramp = ramp * ramp * (3 - 2 * ramp)
        push = np.where(V[:, 2] > zb0, G[ti, zi] * ramp, 0)
        ux = (V[:, 0] - ax) / np.maximum(rho, 1e-9); uy = (V[:, 1] - ay) / np.maximum(rho, 1e-9)
        V[:, 0] += ux * push; V[:, 1] += uy * push
        print('mechones doblados hacia afuera: maximo %.1f mm, %d vertices' % (push.max(), int((push > 0.05).sum())))
fig = M.Manifold(M.Mesh(vert_properties=V.astype(np.float32), tri_verts=f.astype(np.uint32),
                        face_id=np.arange(len(f), dtype=np.uint32)))
assert fig.status() == M.Error.NoError, fig.status()
SEG = 360
# nucleo: tronco de cono = cavidad + pared, desde el fondo del piso hasta justo bajo el borde
zc0, zc1 = z_bot - A.piso, z_top - 0.4
rc0 = r_base + taper * (zc0 - z_bot if zc0 > z_bot else 0) + A.pared
rc0 = r_base + A.pared
rc1 = r_base + taper * (zc1 - z_bot) + A.pared
core = M.Manifold.cylinder(zc1 - zc0, rc0, rc1, SEG).translate((ax, ay, zc0)).as_original()
# cavidad: el vaso completo (se extiende por arriba atravesando el pelo)
ztop_cut = V[:, 2].max() + 5
r_at = lambda z: r_base + taper * (z - z_bot)
cav = M.Manifold.cylinder(ztop_cut - z_bot, r_base, r_at(ztop_cut), SEG).translate((ax, ay, z_bot)).as_original()
TOOL_IDS = {core.original_id(), cav.original_id()}
solid = (fig + core) - cav
if A.chaflan > 0:   # chaflan a 45 grados en el borde superior
    c = A.chaflan
    ch = M.Manifold.cylinder(c + 0.01 + 20, r_at(z_top - c), r_at(z_top - c) + c + 20 + 0.01, SEG).translate((ax, ay, z_top - c)).as_original()
    TOOL_IDS.add(ch.original_id()); solid = solid - ch
assert solid.status() == M.Error.NoError
if A.por_color:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import piezas_color
    piezas_color.run(dict(solid=solid, TOOL_IDS=TOOL_IDS, col=col, v=v, f=f, ax=ax, ay=ay, z_top=z_top, z_bot=z_bot,
                          r_base=r_base, taper=taper, sxy=sxy, sz=sz), A)
    sys.exit(0)
if A.partes:
    if os.environ.get('CHOPPERA_DUMP'):   # para depurar partes.py sin rehacer todo
        mm_ = solid.to_mesh()
        pickle.dump(dict(V=np.asarray(mm_.vert_properties), F=np.asarray(mm_.tri_verts), fid=np.asarray(mm_.face_id),
                         ri=np.asarray(mm_.run_index), rid=np.asarray(mm_.run_original_id), TOOL=list(TOOL_IDS),
                         col=col, ax=ax, ay=ay, z_top=z_top, z_bot=z_bot, r_base=r_base, taper=taper, CUTS=CUTS, sxy=sxy, sz=sz),
                    open(os.environ['CHOPPERA_DUMP'], 'wb'))
    exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'partes.py')).read())
    sys.exit(0)
parts = solid.decompose()
if len(parts) > 1:   # descartar astillas sueltas
    vols = [p.volume() for p in parts]; solid = parts[int(np.argmax(vols))]
    print('piezas descartadas', len(parts) - 1, 'volumenes', sorted(vols)[:-1])
out = solid.to_mesh()
VO = np.asarray(out.vert_properties)[:, :3].astype(np.float64); FO = np.asarray(out.tri_verts).astype(np.int64)
fid = np.asarray(out.face_id); ri = np.asarray(out.run_index); rid = np.asarray(out.run_original_id)
colo = np.full(len(FO), 5, np.int8)                    # negro por defecto (cavidad, nucleo expuesto, chaflan)
for k in range(len(rid)):
    a, b = ri[k] // 3, ri[k + 1] // 3
    if rid[k] not in TOOL_IDS:   # la figura no tiene original_id propio
        colo[a:b] = col[fid[a:b]]
# borde superior (tapa plana de la cabeza alrededor de la boca) = negro, como el pelo
tc = VO[FO].mean(1); tn = np.cross(VO[FO[:, 1]] - VO[FO[:, 0]], VO[FO[:, 2]] - VO[FO[:, 0]])
tn /= np.linalg.norm(tn, axis=1, keepdims=True) + 1e-12
rim = (tn[:, 2] > 0.7) & (tc[:, 2] > z_top - 4) & (np.hypot(tc[:, 0] - ax, tc[:, 1] - ay) < r_at(z_top) + 30)
colo[rim] = 5
print('caras del borde superior en negro', int(rim.sum()))
# centrar en la cama (X1/P1: 256x256), apoyar en z=0
VO[:, 0] -= ax; VO[:, 1] -= ay; VO[:, 2] -= VO[:, 2].min()
bb = VO.max(0) - VO.min(0)
print('medidas finales  ancho %.1f  prof %.1f  alto %.1f mm' % tuple(bb))
if bb[2] > A.cama or max(bb[0], bb[1]) > A.cama:
    print('AVISO CAMA: %.0f x %.0f x %.0f mm no entra derecho en una cama de %.0f mm' % (bb[0], bb[1], bb[2], A.cama)
          + (' (en diagonal a 45 grados si entra en XY)' if (bb[0] + bb[1]) / 2 ** 0.5 <= A.cama and bb[2] <= A.cama else ''))
print('cavidad: boca %.1f -> base %.1f mm (con holgura), profundidad %.1f, piso %.1f, vaso sobresale %.1f'
      % (2 * r_at(z_top), 2 * r_base, z_top - z_bot, A.piso, A.sobresale))

# ---------- verificacion de pared real ----------
mt = trimesh.Trimesh(VO, FO, process=False)
print('estanco', mt.is_watertight, 'volumen cm3 %.0f' % (mt.volume / 1000))
zt = z_top - V[:, 2].min()
zb = z_bot - V[:, 2].min()
walls = []
for z in np.arange(zb - A.piso + 0.3, zt - 0.5, 1.0):
    sec = mt.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
    if sec is None: continue
    pts = sec.to_2D(to_2D=np.eye(4))[0]
    for poly in pts.polygons_full:
        if poly.contains(Point(0, 0)) or any(Polygon(h).contains(Point(0, 0)) for h in poly.interiors):
            if poly.interiors:
                hole = max(poly.interiors, key=lambda h: Polygon(h).area)
                walls.append((z, poly.exterior.distance(Polygon(hole))))
w = np.array(walls)
if len(w):
    i = w[:, 1].argmin(); print('pared minima medida %.2f mm a z=%.1f' % (w[i, 1], w[i, 0]))

# ---------- 3MF Bambu ----------
CODE = {1: '4', 2: '8', 3: '0C', 4: '1C', 5: '2C'}
buf = io.StringIO()
buf.write('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
          'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
          'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
          'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
          ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n <resources>\n'
          '  <object id="1" p:UUID="00010000-81cb-4c03-9d28-80fed5dfa1dc" type="model">\n   <mesh>\n    <vertices>\n')
buf.write(''.join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>\n' % tuple(p) for p in VO))
buf.write('    </vertices>\n    <triangles>\n')
cs = [CODE[c] for c in colo]
buf.write(''.join('     <triangle v1="%d" v2="%d" v3="%d" paint_color="%s"/>\n' % (a, b, c, k) for (a, b, c), k in zip(FO, cs)))
buf.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
obj_xml = buf.getvalue()
main_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">
 <metadata name="Application">BambuStudio-02.03.01.00</metadata>
 <metadata name="BambuStudio:3mfVersion">2</metadata>
 <metadata name="BambuStudio:MmPaintingVersion">1</metadata>
 <metadata name="Title">Choppera Goku Boca</metadata>
 <resources>
  <object id="2" p:UUID="00000001-61cb-4c03-9d28-80fed5dfa1dc" type="model">
   <components>
    <component p:path="/3D/Objects/object_1.model" objectid="1" p:UUID="00010000-b206-40ff-9872-83e8017abed1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>
   </components>
  </object>
 </resources>
 <build p:UUID="2c7c17d8-22b5-4d84-8835-1976022ea369">
  <item objectid="2" p:UUID="00000002-b1ec-4553-aec9-835e5b724bb4" transform="1 0 0 0 1 0 0 0 1 128 128 0" printable="1"/>
 </build>
</model>
'''
model_settings = f'''<?xml version="1.0" encoding="UTF-8"?>
<config>
  <object id="2">
    <metadata key="name" value="Choppera_Goku_Boca"/>
    <metadata key="extruder" value="3"/>
    <metadata face_count="{len(FO)}"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value="Choppera_Goku_Boca"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <mesh_stat face_count="{len(FO)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>
  <plate>
    <metadata key="plater_id" value="1"/>
    <metadata key="plater_name" value=""/>
    <metadata key="locked" value="false"/>
    <model_instance>
      <metadata key="object_id" value="2"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="1"/>
    </model_instance>
  </plate>
  <assemble>
  </assemble>
</config>
'''
ps = json.load(open(os.path.join(A.meta, 'Metadata/project_settings.config')))
ps['filament_colour'] = ['#FFFFFFFF', '#F7C1AEFF', '#0E4680FF', '#F1C02CFF', '#0B0C0DFF']
ps['wipe_tower_x'] = ['15']; ps['wipe_tower_y'] = ['220']
rd = lambda p: open(os.path.join(A.meta, p)).read()
with zipfile.ZipFile(A.out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    z.writestr('[Content_Types].xml', rd('[Content_Types].xml'))
    z.writestr('_rels/.rels', rd('_rels/.rels'))
    z.writestr('3D/_rels/3dmodel.model.rels', rd('3D/_rels/3dmodel.model.rels'))
    z.writestr('3D/3dmodel.model', main_xml)
    z.writestr('3D/Objects/object_1.model', obj_xml)
    z.writestr('Metadata/model_settings.config', model_settings)
    z.writestr('Metadata/project_settings.config', json.dumps(ps, indent=4))
print('escrito', A.out, '%.1f MB' % (os.path.getsize(A.out) / 1e6))
print('caras por color', {k: int((colo == k).sum()) for k in range(1, 6)})
pickle.dump((VO, FO, colo), open(os.path.splitext(A.out)[0] + '.pkl', 'wb'))
