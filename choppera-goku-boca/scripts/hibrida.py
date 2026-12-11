"""Version hibrida: las piezas estructurales (exterior = superficie lisa original; el cortador de voxeles solo define juntas) de la version por color (sin rebajes ni incrustaciones),
pintadas por cara con el pintado limpio original (cuerpo azul+amarillo, cara piel+blanco+negro; pelo, manos y suelas de un color).
Uso: python3 -I hibrida.py DUMP_PKL ETAPA_PKL SALIDA_3MF
  DUMP_PKL: el que deja regenerar.sh --por-color con CHOPPERA_DUMP=... (malla pintada de ~300k caras + opciones)
  ETAPA_PKL: el que deja con PC_STAGE=... (etiquetas de voxel, orden de desarme y pernos)"""
import sys, os, json, pickle, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import piezas_color as pc

T0 = time.time()
def log(*a): print('[%4.0fs]' % (time.time() - T0), *a, flush=True)

S, a = pickle.load(open(sys.argv[1], 'rb'))
import argparse
A = argparse.Namespace(**a)
d = pickle.load(open(sys.argv[2], 'rb')); out = sys.argv[3]
import manifold3d as M, trimesh
from scipy.spatial import cKDTree

V, F = S['V'], S['F']
if os.environ.get('HIB_SUAVIZAR_PUNTAS', '1') == '1' and 'z_top' in S:
    # mechones sobre el borde (doblados hacia afuera en build_choppera --doblar-pelo): el corrimiento por bins deja
    # ondulaciones de 0.5 mm; Taubin (sin encoger) solo sobre lo que sobresale, lejos de la pared del vaso.
    import scipy.sparse as sp
    V = V.astype(float).copy(); ax_, ay_, zt_ = S['ax'], S['ay'], S['z_top']
    rho_ = np.hypot(V[:, 0] - ax_, V[:, 1] - ay_)
    fc_ = V[F].mean(1); fr_ = np.hypot(fc_[:, 0] - ax_, fc_[:, 1] - ay_)
    rcav_ = np.percentile(fr_[(fc_[:, 2] > zt_ - 5) & (fc_[:, 2] < zt_ - 1)], 1)
    mk_ = (V[:, 2] > zt_ + 2) & (rho_ > rcav_ + 4)
    fx_ = np.zeros(len(V), bool); fx_[F[fr_ < rcav_ + 3].ravel()] = True; mk_ &= ~fx_
    e_ = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    Ad = sp.coo_matrix((np.ones(len(e_)), (e_[:, 0], e_[:, 1])), shape=(len(V),) * 2).tocsr(); Ad = ((Ad + Ad.T) > 0).astype(float)
    W_ = sp.diags(1 / np.maximum(np.asarray(Ad.sum(1)).ravel(), 1)) @ Ad
    w_ = (mk_ * np.clip((V[:, 2] - zt_ - 2) / 4, 0, 1))[:, None]
    for _ in range(12):
        for lam in (0.5, -0.53): V = V + lam * w_ * (W_ @ V - V)
    S['V'] = V
    log('puntas de pelo suavizadas (Taubin): %d vertices' % int(mk_.sum()))
Smf =M.Manifold(M.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
assert Smf.status() == M.Error.NoError
log('solido liso: %d caras, %.0f cm3' % (len(F), Smf.volume() / 1000))
L, I, lo, h, steps, pins = d['L'], d['I'], d['lo'], d['h'], d['steps'], d['pins']
nid = {v: k for k, v in pc.ST_NAME.items()}
order = [pc.CUERPO] + [nid[s_['pieza']] for s_ in steps[::-1]]
JUEGO = float(os.environ.get('HIB_JUEGO', 0.17))      # holgura de diseno en las juntas: el desfase del SDF suavizado no es exacto; con 0.17 la real medida queda >= 0.116
BANDA = float(os.environ.get('HIB_BANDA', 20.0))       # el cortador sale esto (mm) por afuera de la superficie

# ---- cortadores: region de voxeles de cada pieza, extendida BANDA mm hacia afuera (aire y hueco del vaso),
# suavizada (SDF con filtro gaussiano, sin encoger). El exterior lo define el solido liso; el cortador solo las juntas.
from scipy import ndimage
from skimage import measure
# la grilla de etiquetas se calculo antes de doblar los mechones: la punta doblada puede salir de la grilla y el
# borde la cortaria en plano. Se agranda la grilla (aire) para que el cortador la cubra entera.
PADV = int(os.environ.get('HIB_PAD', 16))
if PADV:
    L = np.pad(L, PADV); I = np.pad(I, PADV); lo = np.asarray(lo, float) - PADV * h
    Vmin, Vmax = V.min(0), V.max(0)
    log('grilla ampliada %d voxeles; solido %s..%s dentro de %s..%s' % (PADV, Vmin.round(1), Vmax.round(1), lo.round(1), (lo + np.array(L.shape) * h).round(1)))
dist, ind = ndimage.distance_transform_edt(~I, return_indices=True)
ext = np.where(I, L, 0).astype(np.int8)
near = (~I) & (dist * h <= BANDA)
ext[near] = L[ind[0][near], ind[1][near], ind[2][near]]; del dist, ind
def cutter(lab, level):
    m = ext == lab
    idx = np.nonzero(m); o = np.maximum(np.array([i.min() for i in idx]) - 4, 0); e = np.minimum(np.array([i.max() for i in idx]) + 5, np.array(L.shape))
    sub = np.pad(m[o[0]:e[0], o[1]:e[1], o[2]:e[2]], 3)
    sd = np.where(sub, -(ndimage.distance_transform_edt(sub) - 0.5), ndimage.distance_transform_edt(~sub) - 0.5) * h
    sd = ndimage.gaussian_filter(sd, A.suavizado)
    vt, fc, _, _ = measure.marching_cubes(sd.astype(np.float32), level=level, spacing=(h, h, h))
    vt = vt + lo + (o - 3 + 0.5) * h
    mf = M.Manifold(M.Mesh(vert_properties=vt.astype(np.float32), tri_verts=fc.astype(np.uint32)))
    if mf.status() != M.Error.NoError or mf.volume() <= 0:
        mf = M.Manifold(M.Mesh(vert_properties=vt.astype(np.float32), tri_verts=fc[:, ::-1].astype(np.uint32).copy()))
    return mf
C0 = {k: cutter(k, 0.0) for k in order}
for k_, m_ in C0.items(): assert m_.status() == M.Error.NoError and m_.volume() > 0, (k_, m_.status())
Cg = {k: cutter(k, JUEGO) for k in order[:-1]}        # cortadores crecidos JUEGO: lo que cede la pieza que se arma despues
for k_, m_ in Cg.items():
    log('  cortador crecido %s: %s, %.1f cm3 (base %.1f cm3)' % (pc.ST_NAME[k_], m_.status(), m_.volume() / 1000, C0[k_].volume() / 1000))
log('cortadores listos (banda exterior %.1f mm, juego %.2f mm)' % (BANDA, JUEGO))
def _grow(m, g):
    # agranda un solido convexo g mm (casco de sus vertices desplazados en 26 direcciones)
    P = np.asarray(m.to_mesh().vert_properties)[:, :3]
    D = np.array([(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)], float)
    D /= np.linalg.norm(D, axis=1)[:, None]
    return M.Manifold.hull_points((P[:, None, :] + g * D[None]).reshape(-1, 3))
SM = {}; lost = {}
for i_, k in enumerate(order):
    ck = C0[k]
    if i_: ck = ck - M.Manifold.batch_boolean([Cg[e] for e in order[:i_]], M.OpType.Add)
    pk = ck ^ Smf
    parts = pk.decompose()
    if len(parts) > 1:
        vols = [p_.volume() for p_ in parts]; j_ = int(np.argmax(vols)); lost[pc.ST_NAME[k]] = round(sum(vols) - vols[j_], 2); pk = parts[j_]
    SM[k] = pk
    log('pieza %s: %d triangulos, %.1f cm3' % (pc.ST_NAME[k], pk.num_tri(), pk.volume() / 1000))
if os.environ.get('HIB_DEBUG'):
    k1, k2 = pc.CUERPO, pc.CARA
    log('DEBUG solape piezas', (SM[k1] ^ SM[k2]).volume(), 'C0^C0', (C0[k1] ^ C0[k2]).volume(), 'C0 ^ (C0-Cg)', (C0[k1] ^ (C0[k2] - Cg[k1])).volume(),
        'Cg contiene C0?', (C0[k1] - Cg[k1]).volume())
for pn in pins:
    pin, hole = pc.pin_solids(pn, A)
    # holgura de todo el largo del perno (raiz incluida) en todas las demas piezas: la junta real no cae justo en el voxel
    clr = _grow(pin, A.perno_holgura)
    SM[pn['de']] = SM[pn['de']] + (pin ^ Smf)
    for k_ in SM:
        if k_ != pn['de']:
            SM[k_] = SM[k_] - hole
            SM[k_] = SM[k_] - clr
log('pernos aplicados: %d (holgura radial %.2f mm)' % (len(pins), A.perno_holgura))

# ---- triangulos degenerados (astillas de area ~0 de las booleanas): Meshy los marca como warning
from limpiar_degeneradas import limpiar
for k_ in list(SM):
    Vk, Fk, st = limpiar(*pc.mesh_arrays(SM[k_]))
    if st == M.Error.NoError:
        SM[k_] = M.Manifold(M.Mesh(Vk.astype(np.float32), Fk.astype(np.uint32)))
    else:
        log('limpieza de degenerados descartada en', pc.ST_NAME[k_], st)
log('degenerados limpiados (simplify 0.001 mm + flips/colapsos)')

# ---- escudo como pieza aparte (camiseta.py): asiento plano con labio + rebaje en el pecho izquierdo
PARCHE = os.environ.get('HIB_PARCHE')
pc.FIL = dict(pc.FIL); pc.FIL.update({6: 'azul claro', 7: 'marino'})
if PARCHE:
    PZ = pickle.load(open(PARCHE, 'rb'))
    mk = lambda V_, F_: M.Manifold(M.Mesh(vert_properties=np.asarray(V_, np.float32), tri_verts=np.asarray(F_, np.uint32)))
    plat = mk(PZ['plataforma_V'], PZ['plataforma_F']); reb = mk(PZ['rebaje_V'], PZ['rebaje_F'])
    otros = M.Manifold.batch_boolean([SM[k_] for k_ in SM if k_ != pc.CUERPO], M.OpType.Add)
    plat = plat - otros
    if 'z_bot' in S:   # el asiento no puede entrar en el hueco del vaso (con el cuerpo inflado la pared del pecho es fina)
        rb_ = A.base / 2 + A.holgura; rm_ = A.boca / 2 + A.holgura
        cono = M.Manifold.cylinder(A.alto + 40, rb_, rb_ + (rm_ - rb_) * (A.alto + 40) / A.alto, 256).translate((S['ax'], S['ay'], S['z_bot']))
        plat = plat - cono
    SM[pc.CUERPO] = (SM[pc.CUERPO] + plat) - reb
    Vk, Fk, st = limpiar(*pc.mesh_arrays(SM[pc.CUERPO]))
    if st == M.Error.NoError: SM[pc.CUERPO] = M.Manifold(M.Mesh(Vk.astype(np.float32), Fk.astype(np.uint32)))
    log('escudo: asiento %.0f mm3 y rebaje aplicados al cuerpo' % plat.volume())

# ---- color por cara: la cara de origen (malla pintada densa) de la que sale cada cara exterior
ALLOWED = {pc.CUERPO: (3, 4, 1, 6), pc.CARA: (2, 1, 5), pc.PELO: (5,), pc.MANO_I: (2,), pc.MANO_D: (2,), pc.SUELA_I: (4,), pc.SUELA_D: (4,)}
C_S = V[F].mean(1); treeS = cKDTree(C_S); TS = V[F]
def paint(k, Vp, Fp):
    main = pc.ST_COL[k]
    cen = Vp[Fp].mean(1); n = len(Fp)
    dd, ii = treeS.query(cen, k=6)
    best = np.full(n, np.inf); bi = ii[:, 0].copy()
    for j in range(ii.shape[1]):
        cp = trimesh.triangles.closest_point(TS[ii[:, j]], cen)
        dj = np.linalg.norm(cp - cen, axis=1); better = dj < best; best[better] = dj[better]; bi[better] = ii[better, j]
    col = S['c'][bi].astype(int)
    col[(best > 0.02) | (col == 0)] = main                     # caras internas (juntas, pernos, hueco del vaso)
    col[~np.isin(col, ALLOWED[k])] = main
    return col, best, bi

piezas = []
for k in order:
    Vp, Fp = pc.mesh_arrays(SM[k])
    col, best, bi = paint(k, Vp, Fp)
    tm = trimesh.Trimesh(Vp, Fp, process=False)
    used = {pc.FIL[c]: round(float(tm.area_faces[col == c].sum()), 1) for c in np.unique(col)}
    # exterior: caras sobre la superficie original (o casi); desviacion maxima de las que estan a menos de 1 mm
    ar = tm.area_faces
    nS = np.cross(TS[bi, 1] - TS[bi, 0], TS[bi, 2] - TS[bi, 0]); nS /= np.linalg.norm(nS, axis=1)[:, None] + 1e-12
    onS = (best < 1.0) & ((tm.face_normals * nS).sum(1) > 0.9)     # caras exteriores (paralelas a la superficie original)
    dev = dict(area_sobre_superficie_mm2=round(float(ar[best < 0.01].sum()), 1),
               area_entre_0_01_y_1_mm_mm2=round(float(ar[(best >= 0.01) & onS].sum()), 1),
               desviacion_max_mm=round(float(best[onS & (best >= 0.01)].max()) if (onS & (best >= 0.01)).any() else 0.0, 3))
    piezas.append(dict(k=k, nombre=pc.ST_NAME[k], mf=SM[k], V=Vp, F=Fp, col=col, main=pc.ST_COL[k], colores_mm2=used, exterior=dev))
    log('%s: %d caras, colores (mm2) %s, exterior %s' % (pc.ST_NAME[k], len(Fp), used, dev))

if PARCHE:
    mfp = M.Manifold(M.Mesh(vert_properties=PZ['V'].astype(np.float32), tri_verts=PZ['F'].astype(np.uint32)))
    tmp_ = trimesh.Trimesh(PZ['V'], PZ['F'], process=False)
    piezas.append(dict(k=-1, nombre='escudo', mf=mfp, V=PZ['V'], F=PZ['F'], col=PZ['col'], main=7, R=PZ['R'], salida=PZ['salida'],
                       colores_mm2={pc.FIL[c]: round(float(tmp_.area_faces[PZ['col'] == c].sum()), 1) for c in np.unique(PZ['col'])},
                       exterior=dict(nota='pieza vectorial, no sale de la malla original')))
    log('escudo: %d caras, colores %s' % (len(PZ['F']), piezas[-1]['colores_mm2']))

# ---- validacion
val = dict(piezas_no_estancas=[], interferencias=[], juego_min_mm=None, astillas_mm3=lost, juego_interfaces_mm=JUEGO)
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
gaps.sort(); val['juego_min_mm'] = gaps[:3]
# juego real cerca de cada junta, por vertices: minimo y cuantos quedan bajo 0.1 mm (con su altura)
tS = cKDTree(V); jv = []
for i in range(len(piezas)):
    for j in range(i + 1, len(piezas)):
        A_ = piezas[i]; B_ = trimesh.Trimesh(piezas[j]['V'], piezas[j]['F'], process=False)
        dd, _ = cKDTree(B_.vertices).query(A_['V'], distance_upper_bound=0.6); cand = np.nonzero(dd < 0.6)[0]
        if not len(cand): continue
        _, dist, _ = trimesh.proximity.closest_point(B_, A_['V'][cand])
        low = cand[dist < 0.0995]; ext_ = int((tS.query(A_['V'][low])[0] < 0.02).sum()) if len(low) else 0
        jv.append(dict(par=[A_['nombre'], piezas[j]['nombre']], juego_min_mm=round(float(dist.min()), 3), vertices_bajo_0_1=int(len(low)), en_exterior=ext_))
val['juego_por_junta'] = jv
val['pernos'] = dict(cantidad=len(pins), diametro_mm=A.perno_d, holgura_radial_mm=A.perno_holgura, largo_mm=A.perno_largo)
union = M.Manifold.batch_boolean([p['mf'] for p in piezas], M.OpType.Add)
val['volumen_figura_cm3'] = round(Smf.volume() / 1000, 1); val['volumen_piezas_cm3'] = round(union.volume() / 1000, 1)
log('validacion', json.dumps(val, ensure_ascii=False))

# ---- exportacion: una placa por pieza, cada una con su orientacion de impresion y sus colores pintados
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
            ' <metadata name="Title">Choppera Goku Boca (hibrida)</metadata>\n <resources>\n'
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
    sal = next((s_['sale_hacia'] for s_ in steps if s_['pieza'] == p['nombre']), None)
    rep.append(dict(num=i, nombre=p['nombre'], exterior=p['exterior'], filamento_base=pc.FIL[p['main']], colores_mm2=p['colores_mm2'],
                    medidas_mm=[round(x, 1) for x in bb], orientacion=onm, voladizo_mm2=round(ov, 1),
                    soportes='no' if ov < max(15, 0.01 * ar) else ('minimos (arbol, solo en voladizos)' if ov < 0.06 * ar else 'si (arbol)'),
                    estanca=p['estanca'], volumen_cm3=p['volumen_cm3'], entra_en_cama=bool(bb.max() <= A.cama), entra_hacia=sal))
    log('%2d %-16s %s  %s  %s' % (i, p['nombre'], [round(x) for x in bb], onm, rep[-1]['soportes']))
write_3mf(out, items)
json.dump(dict(piezas=rep, validacion=val, pernos=[dict(de=pn['de'] if isinstance(pn['de'], str) else pc.ST_NAME[pn['de']],
                                                       a=pn['a'] if isinstance(pn['a'], str) else pc.ST_NAME[pn['a']],
                                                       diametro=float(pn['diam'])) for pn in pins],
               desarme=[dict(pieza=s_['pieza'], sale_hacia=s_['sale_hacia']) for s_ in steps]),
          open(os.path.join(outdir, 'reporte.json'), 'w'), indent=1, ensure_ascii=False, default=float)
pickle.dump(dict(piezas=[dict(nombre=p['nombre'], tipo='estructural', color=p['col'], V=p['V'], F=p['F'],
                              salida=p['salida'] if 'salida' in p else np.zeros(3) if p['k'] == pc.CUERPO else next(np.eye(3)[s_['eje'][0]] * s_['eje'][1] for s_ in steps if s_['pieza'] == p['nombre']),
                              explota=30 if p['k'] == -1 else 0 if p['k'] == pc.CUERPO else (140 if p['k'] == pc.PELO else 70 if p['k'] == pc.CARA else 45)) for p in piezas],
                 pernos=[pn['p'] for pn in pins]), open(os.path.join(outdir, 'armado.pkl'), 'wb'), protocol=4)
log('listo', out)
