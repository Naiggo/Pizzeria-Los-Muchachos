"""Pintura de Boca sobre la choppera v2 (se ejecuta dentro de choppera_meshy.py con --pintura, ya escalada y con el eje en x=y=0).
Estados (filamentos): 1 azul, 2 negro, 3 piel, 4 amarillo.
- Espalda: borra lo que escribio Meshy ("CABJ", un 9 en piel, manchas) y pinta GOKU, 9 (cruza la franja: amarillo afuera, azul
  sobre la franja) y LA 12, en amarillo, con la tipografia de la camiseta (Teko SemiBold) y el 9 dibujado como el de la camiseta.
- Pecho izquierdo: reemplaza el escudo inventado por Meshy por el escudo CABJ vectorial (escudo.py): borde y franja amarillos,
  campos y letras CABJ en azul.
- Short: borra el escudito inventado.
Variables disponibles: V2, F, codes, SIMPLE, np (y trimesh)."""
import os, sys
import numpy as np, trimesh, shapely
from shapely.geometry import Polygon
from PIL import Image, ImageDraw, ImageFont
here = os.path.dirname(os.path.abspath(__file__)) if '__file__' in dir() else os.path.dirname(os.path.abspath(sys.argv[0]))
sys.path.insert(0, here)
AZUL, NEGRO, PIEL, AMARILLO = 1, 2, 3, 4

def refinar(V, F, codes, zona, L):
    """parte los triangulos de la zona hasta que ningun lado supere L mm (sin dejar juntas en T: los vecinos se parten
    a la mitad o en 4), asi el borde de las letras y del escudo queda fino aunque la pintura sea por triangulo"""
    V = np.asarray(V, np.float64); F = np.asarray(F, np.int64); codes = list(codes); zona = np.asarray(zona, bool)
    for paso in range(12):
        E = np.sort(np.stack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], 1).reshape(-1, 2), 1)
        key = E[:, 0] * (len(V) + 1) + E[:, 1]
        uk, inv = np.unique(key, return_inverse=True); inv = inv.reshape(-1, 3)
        ue = np.c_[uk // (len(V) + 1), uk % (len(V) + 1)]
        larg = np.linalg.norm(V[ue[:, 0]] - V[ue[:, 1]], axis=1)
        marc = np.zeros(len(uk), bool); marc[inv[zona][larg[inv[zona]] > L]] = True
        if not marc.any(): break
        while True:                                     # cierre: con 2 lados marcados se parte en 4
            k = marc[inv].sum(1); dos = k == 2
            if not dos.any(): break
            marc[inv[dos]] = True
        idm = -np.ones(len(uk), np.int64); idm[marc] = len(V) + np.arange(marc.sum())
        V = np.vstack([V, (V[ue[marc, 0]] + V[ue[marc, 1]]) / 2])
        k = marc[inv].sum(1); M_ = idm[inv]
        nF, nC, nZ = [F[k == 0]], [np.array(codes, object)[k == 0]], [zona[k == 0]]
        t = np.nonzero(k == 3)[0]
        if len(t):
            a, b, c = F[t].T; mab, mbc, mca = M_[t].T
            nF.append(np.vstack([np.c_[a, mab, mca], np.c_[mab, b, mbc], np.c_[mbc, c, mca], np.c_[mab, mbc, mca]]))
            cc = np.array([SIMPLE[dom(codes[i])] for i in t], object); nC.append(np.tile(cc, 4)); nZ.append(np.tile(zona[t], 4))
        for j in range(3):                              # un solo lado marcado: el lado j (vertices j, j+1)
            t = np.nonzero((k == 1) & (M_[:, j] >= 0))[0]
            if not len(t): continue
            a, b, c = F[t, j], F[t, (j + 1) % 3], F[t, (j + 2) % 3]; m = M_[t, j]
            nF.append(np.vstack([np.c_[a, m, c], np.c_[m, b, c]]))
            cc = np.array([SIMPLE[dom(codes[i])] for i in t], object); nC.append(np.tile(cc, 2)); nZ.append(np.tile(zona[t], 2))
        F = np.vstack(nF); codes = list(np.concatenate(nC)); zona = np.concatenate(nZ)
    return V, F, codes
def cortar_z(V, F, codes, z0):
    """parte todos los triangulos que cruzan el plano z = z0 (corte conforme: sin juntas en T), para que el borde de la franja
    quede recto sobre el plano y no siga el serrucho de la malla"""
    d = V[F, 2] - z0
    d[np.abs(d) < 1e-7] = 1e-7
    sg = d > 0; cruza = sg.any(1) & ~sg.all(1)
    t = np.nonzero(cruza)[0]
    if not len(t): return V, F, codes
    # vertice solitario (el que queda del otro lado) -> rotar para que quede primero
    solo = np.where(sg[t].sum(1) == 1, np.argmax(sg[t], 1), np.argmin(sg[t], 1))
    tri = np.stack([F[t, (solo + k) % 3] for k in range(3)], 1)
    ed = np.sort(np.r_[tri[:, [0, 1]], tri[:, [0, 2]]], 1)
    ue, inv = np.unique(ed, axis=0, return_inverse=True); inv = inv.reshape(-1)
    za, zb = V[ue[:, 0], 2], V[ue[:, 1], 2]; w = (z0 - za) / (zb - za)
    nv = V[ue[:, 0]] + (V[ue[:, 1]] - V[ue[:, 0]]) * w[:, None]; nv[:, 2] = z0
    ids = len(V) + np.arange(len(ue)); p_ = ids[inv[:len(t)]]; q_ = ids[inv[len(t):]]
    a, b, c = tri.T
    nuevos = np.vstack([np.c_[a, p_, q_], np.c_[p_, b, c], np.c_[p_, c, q_]])
    cc = np.array([codes[i] if len(codes[i]) <= 2 else SIMPLE[dom(codes[i])] for i in t], object)
    keep = np.nonzero(~cruza)[0]
    codes_a = np.array(codes, object)
    return np.vstack([V, nv]), np.vstack([F[keep], nuevos]), list(np.r_[codes_a[keep], np.tile(cc, 3)])

def geom(V, F):
    t = trimesh.Trimesh(V, F, process=False); C_ = t.triangles_center; N_ = t.face_normals
    r_ = np.hypot(C_[:, 0], C_[:, 1]); th_ = np.degrees(np.arctan2(C_[:, 1], C_[:, 0]))
    af_ = (N_[:, 0] * C_[:, 0] + N_[:, 1] * C_[:, 1]) / np.maximum(r_, 1e-9) > 0.2
    return t, C_, r_, th_, af_
_d = lambda a, b: np.abs((a - b + 180) % 360 - 180)

# ---- franja del pecho y la espalda: una sola altura en toda la vuelta, con bordes rectos (como "Height range" del slicer)
_t, _C, _r, _th, _af = geom(V2, F)
_e = np.array([dom(c_) for c_ in codes], np.int8)
_zona_vieja = (_d(_th, 90) < 55) | ((_th > -82) & (_th < -30) & (_C[:, 2] > 96))     # texto y escudo viejos de Meshy
_am = _af & (_r < 75) & (_e == AMARILLO) & (_C[:, 2] > 76) & (_C[:, 2] < 104) & ~_zona_vieja & (_d(_th, -90) < 19)   # la del centro del frente (Meshy la tuerce en los costados)
zb0, zb1 = np.percentile(_C[_am, 2], [3, 97])
print('franja: z %.2f a %.2f (%.1f mm)' % (zb0, zb1, zb1 - zb0))
for z_ in (zb0, zb1): V2, F, codes = cortar_z(V2, F, codes, z_)
_t, _C, _r, _th, _af = geom(V2, F)
_e = np.array([dom(c_) for c_ in codes], np.int8)
_torso = _af & (_r < 75) & (_C[:, 2] > zb0 - 10) & (_C[:, 2] < zb1 + 5) & np.isin(_e, [AZUL, NEGRO, AMARILLO])
_dentro = (_C[:, 2] > zb0) & (_C[:, 2] < zb1)
for i in np.nonzero(_torso & _dentro)[0]: codes[i] = SIMPLE[AMARILLO]
for i in np.nonzero(_torso & ~_dentro)[0]: codes[i] = SIMPLE[AZUL]
print('franja repintada: %d triangulos amarillos, %d azules alrededor' % ((_torso & _dentro).sum(), (_torso & ~_dentro).sum()))

# ---- limpieza de puntitos sueltos (como "Gap fill"): islas de color de menos de 2.5 mm2 toman el color que las rodea
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
_e = np.array([dom(c_) for c_ in codes], np.int8)
_area = _t.area_faces; adj = _t.face_adjacency
igual = _e[adj[:, 0]] == _e[adj[:, 1]]
g_ = coo_matrix((np.ones(igual.sum()), (adj[igual, 0], adj[igual, 1])), shape=(len(F), len(F)))
ncomp, lab = connected_components(g_, directed=False)
area_c = np.bincount(lab, _area, ncomp)
chica = area_c[lab] < 2.5
# color vecino mayoritario de cada isla chica (por area del borde)
bord = ~igual & (chica[adj[:, 0]] | chica[adj[:, 1]])
votos = {}
for a_, b_ in adj[bord]:
    for x_, y_ in ((a_, b_), (b_, a_)):
        if chica[x_] and not (chica[y_] and lab[y_] == lab[x_]):
            k_ = (lab[x_], _e[y_]); votos[k_] = votos.get(k_, 0) + _area[y_]
mejor = {}
for (l_, st_), v_ in votos.items():
    if l_ not in mejor or v_ > mejor[l_][1]: mejor[l_] = (st_, v_)
n_isla = 0
for i in np.nonzero(chica)[0]:
    if lab[i] in mejor: codes[i] = SIMPLE[int(mejor[lab[i]][0])]; n_isla += 1
print('limpieza: %d islas chicas (%d triangulos) toman el color de alrededor' % (len(mejor), n_isla))
# triangulos con pintura subdividida rodeados de un solo color: se pintan enteros de ese color (saca puntitos dentro del triangulo)
_e = np.array([dom(c_) for c_ in codes], np.int8)
simple_ = np.array([len(c_) <= 2 for c_ in codes])
otro = np.zeros(len(F), bool)
dif = _e[adj[:, 0]] != _e[adj[:, 1]]
otro[adj[dif, 0]] = True; otro[adj[dif, 1]] = True
mix = np.zeros(len(F), bool); mix[adj[~simple_[adj[:, 1]], 0]] = True; mix[adj[~simple_[adj[:, 0]], 1]] = True
plano = ~simple_ & ~otro & ~mix
for i in np.nonzero(plano)[0]: codes[i] = SIMPLE[int(_e[i])]
print('limpieza: %d triangulos con puntitos internos pasados a un solo color' % plano.sum())

_t = trimesh.Trimesh(V2, F, process=False); _C = _t.triangles_center; _N = _t.face_normals
_r = np.hypot(_C[:, 0], _C[:, 1]); _th = np.degrees(np.arctan2(_C[:, 1], _C[:, 0]))
_af = (_N[:, 0] * _C[:, 0] + _N[:, 1] * _C[:, 1]) / np.maximum(_r, 1e-9) > -0.3
_z = _C[:, 2]
_d = lambda a, b: np.abs((a - b + 180) % 360 - 180)
zona_fina = (_r < 78) & _af & (((_d(_th, 90) < 45) & (_z > 58) & (_z < 124)) | ((_th > -80) & (_th < -30) & (_z > 90) & (_z < 128)))
n0 = len(F)
V2, F, codes = refinar(V2, F, codes, zona_fina, float(os.environ.get('PINTURA_LADO', 0.3)))
print('refinado local: %d -> %d triangulos' % (n0, len(F)))
tm_ = trimesh.Trimesh(V2, F, process=False)
C = tm_.triangles_center; N = tm_.face_normals
r = np.hypot(C[:, 0], C[:, 1]); th = np.degrees(np.arctan2(C[:, 1], C[:, 0]))
afuera = (N[:, 0] * C[:, 0] + N[:, 1] * C[:, 1]) / np.maximum(r, 1e-9) > 0.2
estado = np.array([dom(c_) for c_ in codes], np.int8)
def dang(a, b): return np.abs((a - b + 180) % 360 - 180)
R_REF = 60.0
def uv(centro_th, centro_z):            # coordenadas del dibujo en mm sobre la superficie (u a la derecha mirando de afuera)
    return np.radians(((th - centro_th + 180) % 360) - 180) * R_REF, C[:, 2] - centro_z
def pintar(sel, s):
    for i in np.nonzero(sel)[0]: codes[i] = SIMPLE[s]
    estado[sel] = s

# ---- espalda (theta = +90)
esp = afuera & (dang(th, 90) < 55) & (C[:, 2] > 58) & (C[:, 2] < 124) & (r < 75)
franja = (C[:, 2] >= zb0) & (C[:, 2] <= zb1)
pintar(esp & ~franja, AZUL); pintar(esp & franja, AMARILLO)

FUENTE = os.path.join(here, 'fuentes', 'Teko-SemiBold.ttf')
RES = 0.05
NUEVE = [(0.022, 0), (0.548, 0), (0.547, 0.308), (0.515, 0.425), (0.444, 0.589), (0.312, 0.795), (0.174, 0.944), (0.173, 0.999),
         (0.0, 0.999), (0.0, 0.824), (0.022, 0.821), (0.023, 0.79), (0.138, 0.79), (0.145, 0.809), (0.28, 0.639), (0.389, 0.416), (0.022, 0.416)]
NUEVE_OJO = [(0.139, 0.117), (0.431, 0.117), (0.431, 0.304), (0.139, 0.304)]
U0, V0, W_, H_ = -40.0, 55.0, 80.0, 70.0        # lienzo: u -40..40, z 55..125
im = Image.new('L', (int(W_ / RES), int(H_ / RES)), 0); d = ImageDraw.Draw(im)
px = lambda u, z: ((u - U0) / RES, (V0 + H_ - z) / RES)
def texto(txt, z0, alto):
    f = ImageFont.truetype(FUENTE, 400); g = Image.new('L', (400 * len(txt) + 100, 700), 0)
    ImageDraw.Draw(g).text((50, 50), txt, font=f, fill=255); bb = g.getbbox(); g = g.crop(bb)
    s = alto / (bb[3] - bb[1]); w = (bb[2] - bb[0]) * s
    g = g.resize((max(1, int(w / RES)), max(1, int(alto / RES))), Image.LANCZOS)
    x0, y0 = px(-w / 2, z0 + alto); d.bitmap((int(x0), int(y0)), g, fill=255); return w
Z_NOMBRE, H_NOMBRE = 108.0, 9.0
Z_NUM, H_NUM = 72.0, 28.0
Z_LA12, H_LA12 = 63.5, 6.0
anchos = dict(nombre=texto('GOKU', Z_NOMBRE, H_NOMBRE), la12=texto('LA 12', Z_LA12, H_LA12))
w9 = 0.548 * H_NUM
d.polygon([px(q[0] * H_NUM - w9 / 2, Z_NUM + H_NUM - q[1] * H_NUM) for q in NUEVE], fill=255)
d.polygon([px(q[0] * H_NUM - w9 / 2, Z_NUM + H_NUM - q[1] * H_NUM) for q in NUEVE_OJO], fill=0)
anchos['numero'] = w9
mask = np.asarray(im) > 127
u, v = uv(90, 0)
ix = ((u - U0) / RES).astype(int); iy = ((V0 + H_ - v) / RES).astype(int)
ok = esp & (ix >= 0) & (ix < mask.shape[1]) & (iy >= 0) & (iy < mask.shape[0])
letra = np.zeros(len(F), bool); letra[ok] = mask[iy[ok], ix[ok]]
pintar(letra & ~franja, AMARILLO); pintar(letra & franja, AZUL)
print('espalda: GOKU %.1f x %.1f mm, 9 %.1f x %.1f mm, LA 12 %.1f x %.1f mm; %d triangulos de texto'
      % (anchos['nombre'], H_NOMBRE, w9, H_NUM, anchos['la12'], H_LA12, letra.sum()))

# ---- escudo del pecho izquierdo (theta = -90 es el frente; el pecho izquierdo del personaje queda a la derecha mirando de frente)
ven = afuera & (th > -82) & (th < -35) & (C[:, 2] > 98) & (C[:, 2] < 124) & (r < 75)
raro = ven & (estado != AZUL)
uu, vv = uv(-90, 0)
# el escudo de Meshy tiene relieve y un contorno color piel: medimos ese contorno y ponemos el escudo nuevo encima, del mismo alto
anillo = afuera & (estado == PIEL) & (uu > 21) & (uu < 52) & (vv > 92) & (vv < 125)
lo_, hi_ = np.percentile(np.c_[uu[anillo], vv[anillo]], [1, 99], axis=0)
cu, cz = (lo_ + hi_) / 2; alto_viejo = hi_[1] - lo_[1]
ALTO = float(os.environ.get('ESCUDO_ALTO_V2', alto_viejo + 0.5))
os.environ['ESCUDO_ALTO'] = str(ALTO)
import escudo
S_, AM_, L_, info_ = escudo.secciones(os.path.join(here, '..', 'referencias', 'escudo_cabj_clasico.png'))
def geo(cs):
    g = None
    for p in cs.to_polygons():
        q = Polygon(p).buffer(0); g = q if g is None else g.symmetric_difference(q)
    return g
gS, gA = geo(S_), geo(AM_)
du, dz = uu - cu, vv - cz
# borra el contorno viejo (piel/negro) alrededor del escudo nuevo; hacia el cuello en V poco margen, hacia afuera mas
zona = afuera & (dang(th, -90) < 60) & (vv < 124.3) & (shapely.contains_xy(gS.buffer(3.0), du, dz) | ((du > 0) & shapely.contains_xy(gS.buffer(8.0), du, dz)))
pintar(zona & ((estado == PIEL) | (estado == NEGRO) | ((estado == AMARILLO) & (vv > 99.5))), AZUL)   # el amarillo de abajo es la franja
dentro = afuera & (dang(th, -90) < 60) & shapely.contains_xy(gS, du, dz)
amar = dentro & shapely.contains_xy(gA, du, dz)
pintar(dentro & ~amar, AZUL); pintar(amar, AMARILLO)
print('escudo: %.1f x %.1f mm en u=%.1f z=%.1f (el de Meshy medía %.1f de alto); %d triangulos' % (*(np.array(gS.bounds[2:]) - gS.bounds[:2]), cu, cz, alto_viejo, dentro.sum()))

# ---- logo deportivo del pecho derecho y escudito inventado del short (izquierda mirando de frente): a azul
for nom, (u0, u1, z0, z1) in dict(logo=(-47, -18, 99, 114), short=(-63, -32, 36, 57)).items():
    q = afuera & (uu > u0) & (uu < u1) & (vv > z0) & (vv < z1) & (dang(th, -90) < 80) & (r < 80) & (estado != AZUL)
    pintar(q, AZUL); print('%s: %d triangulos repintados de azul' % (nom, q.sum()))
if os.environ.get('PINTURA_DUMP'):
    frente = afuera & (dang(th, -90) < 80) & (C[:, 2] > 20) & (C[:, 2] < 130) & (r < 80)
    uf, vf = uv(-90, 0)
    np.savez(os.environ['PINTURA_DUMP'], u=uf[frente], z=vf[frente], e=estado[frente], r=r[frente])
    raise SystemExit
