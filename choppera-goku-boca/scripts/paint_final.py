"""Pintado final de la choppera Goku x Boca.

Uso:
  python3 -I paint_final.py MESH_PKL FACETEX_PKL CREST_PNG OUT_PKL

MESH_PKL     (v, f, col) de load3mf.py (malla original de Meshy, z-up, frente = -Y)
FACETEX_PKL  color de textura por cara (RGB uint8) muestreado del GLB texturizado
CREST_PNG    escudo de Boca (PNG con transparencia)
Paleta de extrusores: 1 blanco, 2 piel, 3 azul, 4 amarillo, 5 negro.
"""
import sys, pickle, numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage, sparse
from scipy.sparse.csgraph import connected_components

WHITE, SKIN, BLUE, YEL, BLACK = 1, 2, 3, 4, 5
mesh_pkl, tex_pkl, crest_png, out_pkl = sys.argv[1:5]
v, f, col = pickle.load(open(mesh_pkl, 'rb')); col = col.copy().astype(np.int8)
col0 = col.copy()
tex = pickle.load(open(tex_pkl, 'rb')).astype(int)
tri = v[f]; cen = tri.mean(1)
n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12

S = 40; X0, X1, Z0, Z1 = -35, 35, 0, 76; W, H = (X1 - X0) * S, (Z1 - Z0) * S
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
NARROW = '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'


def depthmap(side):
    depth = np.full((H, W), np.inf)
    for b in np.random.default_rng(0).dirichlet([1, 1, 1], 24):
        p = np.einsum('k,fkd->fd', b, tri)
        px = ((p[:, 0] - X0) * S).astype(int); pz = ((Z1 - p[:, 2]) * S).astype(int)
        d = p[:, 1] if side < 0 else -p[:, 1]
        ok = (px >= 0) & (px < W) & (pz >= 0) & (pz < H)
        np.minimum.at(depth, (pz[ok], px[ok]), d[ok])
    return depth


def view(side):
    depth = depthmap(side)
    px = ((cen[:, 0] - X0) * S).astype(int).clip(0, W - 1); pz = ((Z1 - cen[:, 2]) * S).astype(int).clip(0, H - 1)
    d = cen[:, 1] if side < 0 else -cen[:, 1]
    facing = (-n[:, 1] if side < 0 else n[:, 1]) > 0.1
    return dict(vis=facing & (d <= depth[pz, px] + 0.25), px=px, pz=pz, depth=depth, side=side)


def inbox(xa, xb, za, zb):
    return (cen[:, 0] > xa) & (cen[:, 0] < xb) & (cen[:, 2] > za) & (cen[:, 2] < zb)


# ---------- texto "desenrollado" sobre superficie curva ----------
def unrolled_text(V, items, only):
    """items: (cx_arc, cz, cap, text, color_key, font). cx_arc en mm de arco desde x=0."""
    side = V['side']; vis = V['vis']
    total = 0
    for cx, cz, cap, s, key, font in items:
        band = np.abs(v[:, 2] - cz) < 0.4
        vx = v[band, 0]; vy = v[band, 1] if side < 0 else -v[band, 1]
        xs = X0 + (np.arange(W) + 0.5) / S
        bx = ((vx - X0) * S).astype(int).clip(0, W - 1)
        prof = np.full(W, np.inf); np.minimum.at(prof, bx, vy)
        good = np.isfinite(prof)
        prof = ndimage.gaussian_filter1d(np.interp(np.arange(W), np.nonzero(good)[0], prof[good]), 1.5 * S)
        ds = np.sqrt((1 / S) ** 2 + np.diff(prof, prepend=prof[0]) ** 2)
        arc = np.cumsum(ds); arc -= np.interp(0.0, xs, arc)
        fnt = ImageFont.truetype(font, int(cap * 1.37 * S if font == BOLD else cap * 1.39 * S))
        im = Image.new('L', (W, H), 0); dr = ImageDraw.Draw(im)
        l, t, r, b = dr.textbbox((0, 0), s, font=fnt, anchor='ls')
        X = (cx - X0) * S - (r - l) / 2 - l; Y = (Z1 - (cz - cap / 2)) * S
        dr.text((X, Y), s, font=fnt, anchor='ls', fill=255)
        a = np.array(im)
        ucen = np.interp(cen[:, 0], xs, arc)
        if side > 0: ucen = -ucen      # visto de atras, la izquierda del observador es +x
        upx = ((ucen - X0) * S).astype(int).clip(0, W - 1)
        m = vis & (a[V['pz'], upx] > 127) & np.isin(col, only)
        col[m] = key; total += m.sum()
    return total


# ================= FRENTE =================
F = view(-1)
vis = F['vis']
# 1) franja de la panza: borrar "CAB" viejo
col[vis & inbox(-12.6, 15.2, 14.4, 21.0) & np.isin(col, [BLUE, BLACK])] = YEL
# 2) escudo: molde = huella del escudo de la textura original (coincide con el relieve)
fp_faces = vis & inbox(4.8, 12.6, 25.6, 34.3) & np.isin(col0, [YEL, BLACK])
canvas = np.zeros((H, W), bool)
canvas[F['pz'][fp_faces], F['px'][fp_faces]] = True
canvas = ndimage.binary_closing(canvas, iterations=6)
canvas = ndimage.binary_fill_holes(canvas)
canvas = ndimage.binary_opening(canvas, iterations=3)
lab, _ = ndimage.label(canvas); cz_, cx_ = int((Z1 - 29.5) * S), int((8.7 - X0) * S)
shield = lab == lab[cz_, cx_]
ys, xs = np.nonzero(shield)
print('escudo (relieve) x %.2f..%.2f z %.2f..%.2f' % (X0 + xs.min() / S, X0 + xs.max() / S, Z1 - ys.max() / S, Z1 - ys.min() / S))
border = int(round(0.42 * S))                    # borde amarillo ~0.42 mm modelo (~1.3 mm impreso)
inner = ndimage.binary_erosion(shield, iterations=border)
# escudo del usuario: campo azul + estrellas/letras amarillas
cr = np.array(Image.open(crest_png).convert('RGBA')).astype(int)
r_, g_, b_, a_ = cr[..., 0], cr[..., 1], cr[..., 2], cr[..., 3]
yel = (a_ > 128) & (r_ > 150) & (b_ < 140)
blu = (a_ > 128) & ~yel
ys2, xs2 = np.nonzero(blu)
crop = (slice(ys2.min(), ys2.max() + 1), slice(xs2.min(), xs2.max() + 1))
yel_c = yel[crop]; blu_c = blu[crop]
# estrellas: componentes amarillas chicas dentro del campo -> agrandar
lab2, n2 = ndimage.label(yel_c)
sizes = ndimage.sum(yel_c, lab2, range(1, n2 + 1))
inside = ndimage.binary_fill_holes(blu_c | yel_c)
inside_er = ndimage.binary_erosion(inside, iterations=6)
stars = np.zeros_like(yel_c)
for k, sz in enumerate(sizes, 1):
    comp = lab2 == k
    if sz < 400 and (comp & inside_er).any():
        stars |= comp
letters = yel_c & ~stars & inside_er
stars_big = ndimage.binary_dilation(stars, iterations=3) & inside_er
yellow_art = (letters | stars_big)
ys3, xs3 = np.nonzero(inner)
ih, iw = ys3.max() - ys3.min() + 1, xs3.max() - xs3.min() + 1
art = np.array(Image.fromarray((yellow_art * 255).astype(np.uint8)).resize((iw, ih), Image.LANCZOS)) > 110
art_full = np.zeros((H, W), bool); art_full[ys3.min():ys3.min() + ih, xs3.min():xs3.min() + iw] = art
design = np.zeros((H, W), np.int8)
design[shield] = YEL
design[inner] = BLUE
design[inner & art_full] = YEL
ring = ndimage.binary_dilation(shield, iterations=int(0.5 * S)) & ~shield
k = design[F['pz'], F['px']]
m = vis & (k > 0) & np.isin(col, [BLUE, YEL, BLACK]); col[m] = k[m]
m = vis & ring[F['pz'], F['px']] & np.isin(col, [YEL, BLACK]) & inbox(4.0, 13.5, 24.5, 35.0); col[m] = BLUE
print('escudo pintado', int(m.sum()))
# 3) BO | CA en la franja (desenrollado)
print('BO|CA', unrolled_text(F, [(-6.4, 17.7, 4.3, 'BO', BLUE, BOLD), (8.4, 17.7, 4.3, 'CA', BLUE, BOLD)], [YEL]))
# 4) ojos: blanco desde la textura original (esclerótica)
t = tex; mx = t.max(1); mn = t.min(1)
white_tex = (mn > 175) & (mx - mn < 45)
eye = vis & inbox(-10, 12, 43.5, 51) & white_tex & (col == SKIN)
col[eye] = WHITE
print('ojos', int(eye.sum()))

# ================= ESPALDA =================
B = view(+1)
print('espalda', unrolled_text(B, [(0, 33.6, 2.7, 'XENEIZE', YEL, BOLD), (0, 23.6, 9.0, '12', YEL, BOLD)], [BLUE]))

# ================= ZAPATILLAS =================
low = cen[:, 2] < 9.5
col[low & (col == SKIN)] = WHITE
col[(col == WHITE) & (cen[:, 2] < 1.6)] = YEL

# ================= LIMPIEZA DE ISLAS =================
import trimesh
tm = trimesh.Trimesh(v, f, process=False)
adj = tm.face_adjacency
protect = np.zeros(len(f), bool)
protect[vis & shield[F['pz'], F['px']]] = True          # estrellas del escudo
for it in range(3):
    same = col[adj[:, 0]] == col[adj[:, 1]]
    a = adj[same]
    G = sparse.coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(len(f), len(f)))
    nc, lab3 = connected_components(G, directed=False)
    csize = np.bincount(lab3)
    small = (csize[lab3] < 25) & ~protect
    if not small.any(): break
    # mayoría de vecinos de distinto color
    votes = np.zeros((len(f), 6))
    for i, j in ((0, 1), (1, 0)):
        np.add.at(votes, (adj[:, i], col[adj[:, j]]), 1)
    votes[np.arange(len(f)), col] = 0
    newc = votes.argmax(1)
    changed = small & (votes.max(1) > 0)
    col[changed] = newc[changed]
    print('limpieza pasada', it, int(changed.sum()))

print('colores', dict(zip(*[x.tolist() for x in np.unique(col, return_counts=True)])))
pickle.dump((v, f, col), open(out_pkl, 'wb'))
