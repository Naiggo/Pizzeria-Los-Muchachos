"""Estetica de camiseta de Boca sobre la malla densa (pintura por cara) + escudo como pieza aparte.
Uso: python3 camiseta.py DENSO_IN.pkl DENSO_OUT.pkl PARCHE_OUT.pkl
- Franja horizontal amarilla con filetes azul claro (adelante y atras), sin BO|CA en la panza (queda el dobladillo).
- Espalda: XENEIZE chico (amarillo) en el cuello, GOKU, 9 (cruza la franja) y LA 12 en blanco.
- Escudo CABJ (escudo.py) en un rebaje del pecho izquierdo.
Colores (indice de filamento): 1 blanco, 2 piel, 3 azul camiseta, 4 amarillo, 5 negro, 6 azul claro (filetes), 7 marino (escudo)."""
import sys, os, pickle, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import manifold3d as M
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import escudo

FUENTE = os.path.join(here, 'fuentes', 'Teko-SemiBold.ttf')
# alturas (mm, z de la figura). Proporciones tomadas de la camiseta (franja 174 px, filete 28 px, numero 328 px)
Z_DOBLADILLO = 50.5                     # por debajo queda el dobladillo amarillo
FRANJA = (68.0, 81.0); FILETE = 2.0     # amarillo 13 mm, filetes de 2 mm (>= 1.2 mm impreso)
X_TORSO = float(os.environ.get("CAMISETA_X_TORSO", 44.0))   # |x| del torso (afuera estan los brazos con sus rayas); vaso de 100 mm (cuerpo inflado): 60
CIERRE = (2.5, 5.5)                     # cierre delantero (centro x, semiancho): se deja como esta
ESPALDA = dict(xeneize=(110.0, 4.0), nombre=(95.0, 8.0), numero=(63.7, 24.2), la12=(55.7, 6.0))
ESCUDO_C = (float(os.environ.get("ESCUDO_X", 30.0)), float(os.environ.get("ESCUDO_Z", 101.0)))   # centro (x, z) del escudo en el pecho izquierdo (vaso de 100 mm: 41, 98)

# "9" dibujado con el estilo del "5" de la camiseta (trazo recto, bajada diagonal con pie). Unidades: alto = 1, y hacia abajo
NUEVE = [(0.022, 0), (0.548, 0), (0.547, 0.308), (0.515, 0.425), (0.444, 0.589), (0.312, 0.795), (0.174, 0.944), (0.173, 0.999),
         (0.0, 0.999), (0.0, 0.824), (0.022, 0.821), (0.023, 0.79), (0.138, 0.79), (0.145, 0.809), (0.28, 0.639), (0.389, 0.416), (0.022, 0.416)]
NUEVE_OJO = [(0.139, 0.117), (0.431, 0.117), (0.431, 0.304), (0.139, 0.304)]

def texto(d, txt, z0, alto, res, lo, H, fill):
    f = ImageFont.truetype(FUENTE, 400); im = Image.new('L', (400 * len(txt) + 100, 700), 0)
    ImageDraw.Draw(im).text((50, 50), txt, font=f, fill=255); bb = im.getbbox(); g = im.crop(bb)
    s = alto / (bb[3] - bb[1]); w = (bb[2] - bb[0]) * s
    g = g.resize((max(1, int(w / res)), max(1, int(alto / res))), Image.LANCZOS)
    x0 = int((-w / 2 - lo[0]) / res); y0 = int(H - (z0 + alto - lo[1]) / res)
    d.bitmap((x0, y0), g, fill=fill); return w

def diseno_espalda(res=0.05):
    lo = (-45.0, 50.0); W = int(90 / res); H = int(72 / res)
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    anchos = {}
    anchos['xeneize'] = texto(d, 'XENEIZE', *ESPALDA['xeneize'], res, lo, H, 4)
    anchos['nombre'] = texto(d, 'GOKU', *ESPALDA['nombre'], res, lo, H, 1)
    anchos['la12'] = texto(d, 'LA 12', *ESPALDA['la12'], res, lo, H, 1)
    z0, h = ESPALDA['numero']; w = 0.548 * h
    pt = lambda q: ((q[0] * h - w / 2 - lo[0]) / res, H - (z0 + h - q[1] * h - lo[1]) / res)
    d.polygon([pt(q) for q in NUEVE], fill=1); d.polygon([pt(q) for q in NUEVE_OJO], fill=0)
    anchos['numero'] = w
    return np.asarray(im), lo, res, H, anchos

def pintar(S):
    V, F = S['V'], S['F']; c = S['c'].copy(); C = V[F].mean(1)
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
    cuerpo = np.isin(c, (3, 4)); x, y, z = C[:, 0], C[:, 1], C[:, 2]
    torso = cuerpo & (np.abs(x) < X_TORSO) & (z > Z_DOBLADILLO) & (z < 121.5)
    cierre = (y < 0) & (np.abs(x - CIERRE[0]) < CIERRE[1])
    lienzo = torso & ~cierre
    antes = c.copy()
    c[lienzo] = 3                                                              # borra BO|CA, XENEIZE/12 y el escudo pintado
    f0, f1 = FRANJA
    c[lienzo & (z >= f0) & (z < f1)] = 4
    c[lienzo & (((z >= f0 - FILETE) & (z < f0)) | ((z >= f1) & (z < f1 + FILETE)))] = 6
    esp = lienzo & (y > 0) & (N[:, 1] > 0.05)
    img, lo, res, H, anchos = diseno_espalda()
    u = -x[esp]                                                                # mirando la espalda, la derecha es -x
    ci = ((u - lo[0]) / res).astype(int); ri = (H - (z[esp] - lo[1]) / res).astype(int)
    ok = (ci >= 0) & (ci < img.shape[1]) & (ri >= 0) & (ri < img.shape[0])
    val = np.zeros(esp.sum(), int); val[ok] = img[ri[ok], ci[ok]]
    idx = np.nonzero(esp)[0]; c[idx[val > 0]] = val[val > 0]
    area = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    resumen = {k: round(float(area[(c == k) & cuerpo].sum()), 1) for k in (1, 3, 4, 6)}
    return c, dict(anchos_mm={k: round(v, 1) for k, v in anchos.items()}, area_mm2=resumen, caras_cambiadas=int((c != antes).sum()))

def colocar_escudo(S, png):
    V, F = S['V'], S['F']; C = V[F].mean(1)
    pat, sil, amar, letras, info = escudo.parche(png)
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12
    cx, cz = ESCUDO_C
    sel = (C[:, 1] < 0) & (N[:, 1] < -0.2) & (np.abs(C[:, 0] - cx) < 16) & (np.abs(C[:, 2] - cz) < 18) & np.isin(S['c'], (3, 4))
    from skimage.measure import points_in_poly
    huella = sil.offset(0.5, M.JoinType.Round).to_polygons()
    P = C[sel]; c0 = P.mean(0); n = np.array([0, -1.0, 0])
    for it in range(3):                                                       # plano ajustado solo con la superficie dentro de la huella
        ev = np.array([0, 0, 1.0]) - n[2] * n; ev /= np.linalg.norm(ev); eu = np.cross(ev, n)
        c0 = c0 + eu * (cx - c0[0]) / eu[0]; c0 = c0 + ev * (cz - c0[2]) / ev[2]
        loc = np.stack([(P - c0) @ eu, (P - c0) @ ev, (P - c0) @ n], 1)
        m_in = np.zeros(len(loc), bool)
        for p in huella: m_in ^= points_in_poly(loc[:, :2], p)
        Q = P[m_in]; q0 = Q.mean(0); n2 = np.linalg.svd(Q - q0)[2][2]; n = -n2 if n2[1] > 0 else n2
        c0 = q0
    ev = np.array([0, 0, 1.0]) - n[2] * n; ev /= np.linalg.norm(ev); eu = np.cross(ev, n)
    c0 = c0 + eu * (cx - c0[0]) / eu[0]; c0 = c0 + ev * (cz - c0[2]) / ev[2]
    loc = np.stack([(P - c0) @ eu, (P - c0) @ ev, (P - c0) @ n], 1)
    m_in = np.zeros(len(loc), bool)
    for p in huella: m_in ^= points_in_poly(loc[:, :2], p)
    h = loc[m_in, 2]
    print('altura superficie en la huella (mm, sobre el plano):', np.percentile(h, [0, 2, 5, 10, 50, 90, 98, 100]).round(2), file=sys.stderr)
    cen = (np.abs(loc[:, 0]) < 3) & (np.abs(loc[:, 1]) < 3); h_c = float(np.median(loc[cen, 2]))
    LABIO = 1.0; ASIENTO = 1.15                                               # el marco rodea al parche 1 mm de alto y 1.15 mm de ancho
    hb = h_c + 0.6 - (escudo.BASE + escudo.RELIEVE)                           # la cara del escudo queda 0.6 mm sobre el pecho en el centro
    T = np.column_stack([eu, ev, n, c0 + n * hb])                             # local (u, v, w) -> mundo, base del parche en w = 0
    parche = pat.transform(T.tolist())
    rebaje = M.Manifold.extrude(sil.offset(0.15, M.JoinType.Round), 40).translate((0, 0, -0.1)).transform(T.tolist())
    # asiento plano: el pecho es un barril (cae 11 mm en el ancho del escudo); se agrega una plataforma con labio que
    # baja hasta la superficie, recortada lejos del vaso (radio de la cavidad + 2.5 mm de pared)
    plataforma = M.Manifold.extrude(sil.offset(0.15 + ASIENTO, M.JoinType.Round), 12 + LABIO).translate((0, 0, -12)).transform(T.tolist())
    rcav = 47.8; zc = 101.0
    cil = M.Manifold.cylinder(80, rcav + 2.5, rcav + 2.5, 180).translate((S['ax'], S['ay'], zc - 40))
    plataforma = plataforma - cil
    gpl = plataforma.to_mesh()
    g = parche.to_mesh(); Vp = np.asarray(g.vert_properties)[:, :3].astype(float); Fp = np.asarray(g.tri_verts).astype(np.int64)
    w_loc = (Vp[Fp].mean(1) - (c0 + n * hb)) @ n
    colp = np.where(w_loc > escudo.BASE + 1e-3, 4, 7)
    gr = rebaje.to_mesh()
    R = np.stack([eu, ev, n])                                                  # mundo -> local (cara del escudo hacia +z)
    rep = dict(info, centro=[round(float(q), 2) for q in c0], normal=[round(float(q), 3) for q in n],
               sobresale_mm=dict(mediana=round(float(hb + 2.2 - np.median(h)), 2), max=round(float(hb + 2.2 - h.min()), 2), min=round(float(hb + 2.2 - h.max()), 2)),
               fondo_bajo_superficie_mm=dict(max=round(float(h.max() - hb + 0.1), 2), min=round(float(h.min() - hb + 0.1), 2)),
               sobre_pecho_en_centro_mm=0.6, labio_mm=LABIO, asiento_mm=ASIENTO, volumen_plataforma_mm3=round(plataforma.volume(), 1))
    b = sil.bounds(); rep.update(ancho_mm=round(b[2] - b[0], 2), alto_mm=round(b[3] - b[1], 2))
    return dict(V=Vp, F=Fp, col=colp, R=R, salida=n, plataforma_V=np.asarray(gpl.vert_properties)[:, :3].astype(float), plataforma_F=np.asarray(gpl.tri_verts).astype(np.int64), rebaje_V=np.asarray(gr.vert_properties)[:, :3].astype(float),
                rebaje_F=np.asarray(gr.tri_verts).astype(np.int64)), rep

if __name__ == '__main__':
    S, a = pickle.load(open(sys.argv[1], 'rb'))
    png = os.path.join(here, '..', 'referencias', 'escudo_cabj_clasico.png')
    c, rep1 = pintar(S)
    pz, rep2 = colocar_escudo(S, png)
    S2 = dict(S); S2['c'] = c
    pickle.dump((S2, a), open(sys.argv[2], 'wb'), protocol=4)
    pickle.dump(pz, open(sys.argv[3], 'wb'), protocol=4)
    print(json.dumps(dict(pintura=rep1, escudo=rep2), indent=1, default=float))
