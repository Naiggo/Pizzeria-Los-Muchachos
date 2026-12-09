"""Escudo CABJ clasico (sin estrellas) en vector, desde referencias/escudo_cabj_clasico.png.
Parche plano: base marino 1.6 mm + relieve amarillo 0.6 mm (borde, linea interna y franja con CABJ calado).
Contornos: imagen x4, clases por color, simetria izquierda/derecha (salvo letras), suavizado y contorno subpixel."""
import numpy as np
from PIL import Image
from scipy import ndimage
from skimage import measure
import manifold3d as M

ALTO = 32.0; BASE = 1.6; RELIEVE = 0.6; ANCHO_MIN = 0.5
UP = 4

def _clases(png):
    im = Image.open(png).convert('RGB'); im = im.resize((im.width * UP, im.height * UP), Image.BICUBIC)
    b = np.asarray(im).astype(float)
    ref = np.array([[249, 187, 49], [24, 42, 78], [255, 255, 255]], float)        # amarillo, marino, fondo
    d = ((b[:, :, None, :] - ref[None, None]) ** 2).sum(-1); return d.argmin(-1)

def letras_zona(caja, interior): return caja & ndimage.binary_erosion(ndimage.binary_fill_holes(interior), iterations=2)

def _suave(m, s=2.0): return ndimage.gaussian_filter(m.astype(float), s)

def _sim(f, xc):
    """simetria izquierda/derecha respecto de la columna xc (subpixel) sobre un campo suave"""
    W = f.shape[1]; xs = np.arange(W); xm = 2 * xc - xs
    g = np.stack([np.interp(xm, xs, row, left=0, right=0) for row in f]); return (f + g) / 2

def mascaras(png):
    c = _clases(png); yel = c == 0; nav = c == 1
    sil = ndimage.binary_fill_holes(~(c == 2)); ys, xs = np.nonzero(sil)
    xc = (xs.min() + xs.max()) / 2; y0, y1 = ys.min(), ys.max(); px = ALTO / (y1 - y0 + 1)
    lab, n = ndimage.label(yel); sz = ndimage.sum(yel, lab, range(1, n + 1))
    toca = ndimage.binary_dilation(~sil, iterations=3 * UP)
    big = [k + 1 for k in np.argsort(-sz)[:4] if sz[k] > 0.003 * sil.sum()]
    borde = np.isin(lab, [k for k in big if (toca & (lab == k)).any()])
    interior = np.isin(lab, [k for k in big if not (toca & (lab == k)).any()])     # linea interna + franja (se tocan)
    # filas de la franja: el amarillo interior cubre mas de la mitad del ancho de la silueta
    frac = interior.sum(1) / np.maximum(sil.sum(1), 1); filas = frac > 0.5
    fr = np.nonzero(filas)[0]; caja = np.zeros_like(sil); caja[fr[0]:fr[-1] + 1] = True
    letras = nav & caja & ndimage.binary_fill_holes(interior)
    lab2, n2 = ndimage.label(letras); s2 = ndimage.sum(letras, lab2, range(1, n2 + 1))
    letras = np.isin(lab2, np.nonzero(s2 > 0.002 * interior.sum())[0] + 1)
    # detalle minimo: apertura (rasgos marinos < 0.5 mm) y cierre (huecos amarillos < 0.5 mm) con un disco de 0.5 mm + margen
    r = int(np.ceil((ANCHO_MIN + 0.06) / 2 / px)); yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; disco = xx ** 2 + yy ** 2 <= r * r
    huecos0 = ndimage.binary_fill_holes(letras) & ~letras            # ojos de la A y la B (en la imagen miden ~0.4 mm)
    letras = ndimage.binary_closing(ndimage.binary_opening(letras, disco), disco) & letras_zona(caja, interior)
    lh, nh = ndimage.label(huecos0)
    for k in range(1, nh + 1):
        h = lh == k
        if h.sum() < 50: continue
        w = 2 * ndimage.distance_transform_edt(h).max() * px
        itk = max(0, int(np.ceil((ANCHO_MIN + 0.1 - w) / 2 / px)))
        letras &= ~(ndimage.binary_dilation(h, iterations=itk) if itk else h)
    interior_lleno = interior | letras | letras_zona(caja, interior)        # la franja entera (con los ojos de A y B) es amarilla salvo las letras
    linea = interior & ~ndimage.binary_dilation(caja, iterations=2 * UP)
    from skimage.morphology import skeletonize
    ancho = float(np.median(2 * ndimage.distance_transform_edt(linea)[skeletonize(linea)])) * px
    it = max(0, int(np.ceil(((ANCHO_MIN + 0.1) - ancho) / 2 / px)))
    # se ensancha solo la linea (no la franja): dilatar el interior y quedarse con lo dilatado fuera de la caja de la franja
    interior_lleno = interior_lleno | (ndimage.binary_dilation(interior, iterations=it) & ~caja) if it else interior_lleno
    F = dict(silueta=_sim(_suave(sil), xc), borde=_sim(_suave(borde), xc), interior=_sim(_suave(interior_lleno), xc), letras=_suave(letras, 1.2))
    info = dict(px_mm=px, ancho_linea_original_mm=round(float(ancho), 2), linea_ensanchada_px=it, eje_px=float(xc), y0=int(y0), y1=int(y1))
    return F, info

def contornos(f, px, y1, xc):
    cs = measure.find_contours(np.pad(f, 2), 0.5)
    polys = []
    for c in cs:
        c = measure.approximate_polygon(c, 0.6)
        if len(c) < 4: continue
        y, x = c[:, 0] - 2, c[:, 1] - 2
        polys.append(np.stack([(x - xc) * px, (y1 - y) * px - ALTO / 2], 1))     # mm, y hacia arriba, centrado en (0, 0)
    return polys

def secciones(png):
    F, info = mascaras(png); px, y1, xc = info['px_mm'], info['y1'], info['eje_px']
    cs = lambda f: M.CrossSection([p[::-1] if _area(p) < 0 else p for p in contornos(f, px, y1, xc)], M.FillRule.EvenOdd)
    sil = cs(F['silueta']); borde = cs(F['borde']); interior = cs(F['interior']); letras = cs(F['letras'])
    amarillo = (borde + (interior - letras)) ^ sil
    return sil, amarillo, letras, info

def _area(p): x, y = p[:, 0], p[:, 1]; return 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))

def ancho_minimo(cs, paso=0.02):
    """ancho minimo de los rasgos de una seccion (rasterizada fina; 2 x distancia al borde sobre el esqueleto)"""
    from skimage.morphology import skeletonize
    polys = cs.to_polygons(); allp = np.concatenate(polys); lo = allp.min(0) - 1; hi = allp.max(0) + 1
    W, H = ((hi - lo) / paso).astype(int)
    from PIL import ImageDraw
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    for p in polys:
        q = (p - lo) / paso; d.polygon([(x, H - y) for x, y in q], fill=255 if _area(p) > 0 else 0, outline=None)
    m = np.asarray(im) > 127; dt = ndimage.distance_transform_edt(m) * paso; sk = skeletonize(m)
    # descartar puntas del esqueleto (extremos) que siempre dan ancho ~0
    nb = ndimage.convolve(sk.astype(int), np.ones((3, 3), int), mode='constant') - 1
    core = sk & (nb == 2); vals = 2 * dt[core]
    return float(np.percentile(vals, 1)) if len(vals) else 0.0

def parche(png):
    sil, amarillo, letras, info = secciones(png)
    base = M.Manifold.extrude(sil, BASE)
    rel = M.Manifold.extrude(amarillo, RELIEVE).translate((0, 0, BASE))
    m = base + rel
    return m, sil, amarillo, letras, info

if __name__ == '__main__':
    import sys, json
    m, sil, am, le, info = parche(sys.argv[1])
    b = sil.bounds()
    info.update(estado=str(m.status()), volumen_mm3=round(m.volume(), 1), ancho_mm=round(b[2] - b[0], 2), alto_mm=round(b[3] - b[1], 2),
                ancho_min_amarillo_mm=round(ancho_minimo(am), 2), ancho_min_marino_visible_mm=round(ancho_minimo(sil - am), 2),
                ancho_min_letras_mm=round(ancho_minimo(le), 2))
    print(json.dumps(info, indent=1))
