"""Escudo CABJ clasico (sin estrellas) en vector limpio, desde referencias/escudo_cabj_clasico.png.
Parche plano: base marino 1.6 mm + relieve amarillo 0.6 mm (borde, linea interna y franja con CABJ calado).

Construccion (v2, vector):
- Silueta, borde y linea interna: mascaras de la imagen x8, simetrizadas, vectorizadas con potrace (curvas suaves)
  y luego espejadas (mitad derecha + su reflejo) para simetria exacta.
- Linea interna: se dibuja como banda de ancho constante (LINEA mm) hacia adentro del contorno original.
- Franja: rectangulo de bordes rectos recortado por el contorno interno.
- Letras CABJ: vectorizadas con esquinas vivas (potrace alphamax bajo), cada letra por separado, sin morfologia;
  se reespacian para que el amarillo entre letras y los ojos de A y B tengan ancho imprimible."""
import json, os, subprocess, tempfile
import numpy as np
from PIL import Image
from scipy import ndimage
import manifold3d as M

ALTO = float(os.environ.get("ESCUDO_ALTO", 32.0)); BASE = 1.6; RELIEVE = 0.6
ANCHO_MIN = 0.5          # rasgo minimo imprimible (boquilla 0.4)
LINEA = 0.5              # ancho de la linea amarilla interna (original ~0.3-0.45 mm a esta escala)
SEP_LETRAS = 0.5         # amarillo minimo entre letras
OJO_MIN = 0.5            # ancho minimo de los ojos de A y B
UP = 8
AMARILLO = (249, 187, 49); MARINO = (24, 42, 78)

def _clases(png):
    im = Image.open(png).convert('RGB'); im = im.resize((im.width * UP, im.height * UP), Image.BICUBIC)
    b = np.asarray(im).astype(np.float32)
    ref = np.array([AMARILLO, MARINO, [255, 255, 255]], np.float32)
    d = ((b[:, :, None, :] - ref[None, None]) ** 2).sum(-1); return d.argmin(-1)

def _sim(m, xc):
    """simetria de una mascara respecto de la columna xc: promedio del campo suave con su reflejo"""
    f = ndimage.gaussian_filter(m.astype(np.float32), UP * 0.4)
    W = f.shape[1]; xs = np.arange(W); xm = 2 * xc - xs
    g = np.stack([np.interp(xm, xs, row, left=0, right=0) for row in f]); return (f + g) / 2 > 0.5

def _potrace(mask, alphamax=1.0, opttol=0.2, turd=20):
    """mascara -> lista de poligonos en pixeles (x, y con y hacia arriba desde el borde inferior)"""
    with tempfile.TemporaryDirectory() as td:
        p = os.path.join(td, 'm.pbm'); Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).convert('1').save(p)
        out = subprocess.run(['potrace', '-b', 'geojson', '-a', str(alphamax), '-O', str(opttol), '-t', str(turd), p, '-o', '-'],
                             capture_output=True, check=True).stdout
    polys = []
    for f in json.loads(out)['features']:
        for ring in f['geometry']['coordinates']: polys.append(np.array(ring[:-1], float))
    return polys

class _Geo:
    def __init__(self, H, y1, xc, px): self.H, self.y1, self.xc, self.px = H, y1, xc, px
    def mm(self, P): return np.stack([(P[:, 0] - self.xc) * self.px, (P[:, 1] - (self.H - self.y1)) * self.px - ALTO / 2], 1)
    def cs(self, mask, **kw):
        ps = [self.mm(p) for p in _potrace(mask, **kw)]
        return M.CrossSection([p if _area(p) > 0 else p[::-1] for p in ps], M.FillRule.EvenOdd) if ps else M.CrossSection()

def _espejar(c):
    """simetria exacta: mitad derecha (x >= 0) unida con su reflejo"""
    R = M.CrossSection.square((100, 100)).translate((0, -50))
    der = c ^ R; return der + der.mirror((1, 0))

def _area(p): x, y = p[:, 0], p[:, 1]; return 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))

def _letras(navy_band, geo):
    """cada letra por separado, esquinas vivas; reespaciado para dejar SEP_LETRAS de amarillo entre letras"""
    lab, n = ndimage.label(navy_band)
    sz = ndimage.sum(navy_band, lab, range(1, n + 1))
    keep = [k + 1 for k in range(n) if sz[k] > 0.05 * sz.max()]
    letras = []
    for k in keep:
        c = geo.cs(lab == k, alphamax=0.55, opttol=0.15, turd=40)
        # ojos (agujeros) a ancho minimo: separar contorno exterior y agujeros
        polys = c.to_polygons(); ext = [p for p in polys if _area(p) > 0]; holes = [p for p in polys if _area(p) < 0]
        out = M.CrossSection([ext[int(np.argmax([_area(p) for p in ext]))]], M.FillRule.Positive)
        for h in holes:
            hc = M.CrossSection([h[::-1]], M.FillRule.Positive); w = _ancho(hc)
            if w < OJO_MIN: hc = hc.offset((OJO_MIN - w) / 2, M.JoinType.Miter, 4)
            out = out - hc
        letras.append(out)
    letras.sort(key=lambda c: c.bounds()[0])
    b = [c.bounds() for c in letras]; anchos = [bb[2] - bb[0] for bb in b]
    gaps = [b[i + 1][0] - b[i][2] for i in range(len(b) - 1)]
    # reespaciado: cada hueco al menos SEP_LETRAS, el conjunto queda centrado donde estaba
    cx0 = (b[0][0] + b[-1][2]) / 2; x = 0.0; xs = []
    for i, a in enumerate(anchos):
        xs.append(x); x += a + (max(gaps[i], SEP_LETRAS) if i < len(gaps) else 0)
    tot = x; res = []
    for c, bb, x0 in zip(letras, b, xs): res.append(c.translate((cx0 - tot / 2 + x0 - bb[0], 0)))
    return res, dict(huecos_letras_original_mm=[round(g, 2) for g in gaps])

def _ancho(c, paso=0.01):
    """ancho de un rasgo = 2 x radio inscripto maximo (rasterizado fino)"""
    from PIL import ImageDraw
    polys = c.to_polygons(); allp = np.concatenate(polys); lo = allp.min(0) - 0.2; hi = allp.max(0) + 0.2
    W, H = ((hi - lo) / paso).astype(int) + 1
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for p in polys:
        q = (p - lo) / paso; d.polygon([(x, H - y) for x, y in q], fill=255 if _area(p) > 0 else 0)
    return 2 * float(ndimage.distance_transform_edt(np.asarray(im) > 127).max()) * paso

def secciones(png):
    c = _clases(png); yel = c == 0; nav = c == 1
    sil = ndimage.binary_fill_holes(c != 2); sil = ndimage.binary_opening(sil, iterations=UP)
    ys, xs = np.nonzero(sil); xc = (xs.min() + xs.max()) / 2; y0, y1 = ys.min(), ys.max(); px = ALTO / (y1 - y0 + 1)
    geo = _Geo(c.shape[0], y1, xc, px)
    # borde amarillo = componente amarilla que toca el exterior; K = todo lo de adentro del borde
    lab, n = ndimage.label(yel); toca = ndimage.binary_dilation(~sil, iterations=3 * UP)
    ext_ids = np.unique(lab[toca & yel]); ext_ids = ext_ids[ext_ids > 0]
    borde = np.isin(lab, ext_ids); K = sil & ~borde
    K = ndimage.binary_fill_holes(ndimage.binary_opening(K, iterations=UP // 2))
    interior = yel & ~borde
    li, ni = ndimage.label(interior); szi = ndimage.sum(interior, li, range(1, ni + 1))
    interior = li == (int(np.argmax(szi)) + 1)                   # linea interna + franja (conectadas)
    I = ndimage.binary_fill_holes(interior)
    # franja: filas donde el amarillo interior cubre mas de la mitad del ancho
    # franja: entre el campo marino de arriba y el de abajo (los dos huecos mas grandes del interior)
    hu = I & ~interior; lh, nh = ndimage.label(hu); szh = ndimage.sum(hu, lh, range(1, nh + 1))
    dos = [int(k) + 1 for k in np.argsort(-szh)[:2]]; filas = [np.nonzero((lh == k).any(1))[0] for k in dos]
    arriba, abajo = sorted(filas, key=lambda f: f[0]); fy0, fy1 = arriba[-1] + 1, abajo[0]
    S = _espejar(geo.cs(_sim(sil, xc))); Kc = _espejar(geo.cs(_sim(K, xc))); Ic = _espejar(geo.cs(_sim(I, xc)))
    Kc = Kc ^ S; Ic = Ic ^ Kc
    linea = Ic - Ic.offset(-LINEA, M.JoinType.Round, 2, 32)
    ytop = (y1 - fy0) * px - ALTO / 2; ybot = (y1 - fy1) * px - ALTO / 2
    franja = Ic ^ M.CrossSection.square((60, ytop - ybot)).translate((-30, ybot))
    banda = np.zeros_like(nav); banda[fy0:fy1] = True
    navy_band = nav & banda & ndimage.binary_erosion(I, iterations=UP)
    letras, inf = _letras(navy_band, geo)
    L = M.CrossSection.batch_boolean(letras, M.OpType.Add) if len(letras) > 1 else letras[0]
    amarillo = (S - Kc) + linea + (franja - L)
    info = dict(px_mm_imagen=round(px * UP, 4), linea_mm=LINEA, franja_mm=[round(ybot, 2), round(ytop, 2)], n_letras=len(letras), **inf)
    return S, amarillo, L, info

def ancho_minimo(cs, paso=0.02):
    """ancho minimo de los rasgos de una seccion (rasterizada fina; 2 x distancia al borde sobre el esqueleto)"""
    from skimage.morphology import skeletonize
    from PIL import ImageDraw
    polys = cs.to_polygons(); allp = np.concatenate(polys); lo = allp.min(0) - 1; hi = allp.max(0) + 1
    W, H = ((hi - lo) / paso).astype(int)
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for p in polys:
        q = (p - lo) / paso; d.polygon([(x, H - y) for x, y in q], fill=255 if _area(p) > 0 else 0, outline=None)
    m = np.asarray(im) > 127; dt = ndimage.distance_transform_edt(m) * paso; sk = skeletonize(m)
    nb = ndimage.convolve(sk.astype(int), np.ones((3, 3), int), mode='constant') - 1
    core = sk & (nb == 2); vals = 2 * dt[core]
    return float(np.percentile(vals, 1)) if len(vals) else 0.0

def parche(png):
    sil, amarillo, letras, info = secciones(png)
    base = M.Manifold.extrude(sil, BASE)
    rel = M.Manifold.extrude(amarillo, RELIEVE).translate((0, 0, BASE))
    m = base + rel
    return m, sil, amarillo, letras, info

def dibujar(sil, amarillo, salida, escala=40):
    """PNG plano del vector (para comparar con la referencia)"""
    b = sil.bounds(); W = int((b[2] - b[0] + 2) * escala); H = int((b[3] - b[1] + 2) * escala)
    mask = lambda cs: _mask(cs, b, W, H, escala)
    arr = np.full((H, W, 3), 255, np.uint8)
    arr[mask(sil)] = MARINO; arr[mask(amarillo)] = AMARILLO
    Image.fromarray(arr).save(salida)

def _mask(cs, b, W, H, escala):
    from PIL import ImageDraw
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for p in sorted(cs.to_polygons(), key=lambda p: -abs(_area(p))):
        q = [((x - b[0] + 1) * escala, H - (y - b[1] + 1) * escala) for x, y in p]
        d.polygon(q, fill=255 if _area(p) > 0 else 0)
    return np.asarray(im) > 127

if __name__ == '__main__':
    import sys
    m, sil, am, le, info = parche(sys.argv[1])
    b = sil.bounds()
    info.update(estado=str(m.status()), volumen_mm3=round(m.volume(), 1), ancho_mm=round(b[2] - b[0], 2), alto_mm=round(b[3] - b[1], 2),
                ancho_min_amarillo_mm=round(ancho_minimo(am), 2), ancho_min_marino_visible_mm=round(ancho_minimo(sil - am), 2),
                ancho_min_letras_mm=round(ancho_minimo(le), 2))
    if len(sys.argv) > 2: dibujar(sil, am, sys.argv[2])
    print(json.dumps(info, indent=1))
