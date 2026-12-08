"""Version hibrida: las piezas estructurales de la version por color (sin rebajes ni incrustaciones),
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
Smf = M.Manifold(M.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
L, I, lo, h, steps, pins = d['L'], d['I'], d['lo'], d['h'], d['steps'], d['pins']
SM, lost = pc.struct_meshes(L, I, lo, h, Smf, A)
for pn in pins:
    pin, hole = pc.pin_solids(pn, A)
    SM[pn['de']] = SM[pn['de']] + pin
    SM[pn['a']] = SM[pn['a']] - hole
log('pernos aplicados: %d (holgura radial %.2f mm)' % (len(pins), A.perno_holgura))
# solapes chicos entre estructurales: la que se arma despues cede
nid = {v: k for k, v in pc.ST_NAME.items()}
order = [pc.CUERPO] + [nid[s_['pieza']] for s_ in steps[::-1]]
for ik, k in enumerate(order):
    for e in order[:ik]:
        ov = (SM[k] ^ SM[e]).volume()
        if ov > 0.005:
            SM[k] = pc.keep_big(SM[k] - SM[e]); log('  solape %s/%s %.3f mm3 resuelto' % (pc.ST_NAME[e], pc.ST_NAME[k], ov))

# ---- color por cara: la cara mas cercana de la malla pintada (las caras exteriores son pedazos de esas mismas caras)
ALLOWED = {pc.CUERPO: (3, 4), pc.CARA: (2, 1, 5), pc.PELO: (5,), pc.MANO_I: (2,), pc.MANO_D: (2,), pc.SUELA_I: (4,), pc.SUELA_D: (4,)}
C_S = V[F].mean(1); treeS = cKDTree(C_S); TS = V[F]
def paint(k, Vp, Fp):
    main = pc.ST_COL[k]
    cen = Vp[Fp].mean(1); n = len(Fp)
    dd, ii = treeS.query(cen, k=8)
    best = np.full(n, np.inf); bi = ii[:, 0].copy()
    for j in range(ii.shape[1]):
        cp = trimesh.triangles.closest_point(TS[ii[:, j]], cen)
        dj = np.linalg.norm(cp - cen, axis=1); better = dj < best; best[better] = dj[better]; bi[better] = ii[better, j]
    col = S['c'][bi].astype(int)
    col[(best > 0.05) | (col == 0)] = main                     # caras internas (juntas, pernos, hueco del vaso)
    col[~np.isin(col, ALLOWED[k])] = main
    return col

piezas = []
for k in order:
    Vp, Fp = pc.mesh_arrays(SM[k])
    col = paint(k, Vp, Fp)
    tm = trimesh.Trimesh(Vp, Fp, process=False)
    used = {pc.FIL[c]: round(float(tm.area_faces[col == c].sum()), 1) for c in np.unique(col)}
    piezas.append(dict(k=k, nombre=pc.ST_NAME[k], mf=SM[k], V=Vp, F=Fp, col=col, main=pc.ST_COL[k], colores_mm2=used))
    log('%s: %d caras, colores (mm2) %s' % (pc.ST_NAME[k], len(Fp), used))

# ---- validacion
val = dict(piezas_no_estancas=[], interferencias=[], juego_min_mm=None, astillas_mm3=lost)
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
val['pernos'] = dict(cantidad=len(pins), diametro_mm=A.perno_d, holgura_radial_mm=A.perno_holgura, largo_mm=A.perno_largo)
union = M.Manifold.batch_boolean([p['mf'] for p in piezas], M.OpType.Add)
val['volumen_figura_cm3'] = round(Smf.volume() / 1000, 1); val['volumen_piezas_cm3'] = round(union.volume() / 1000, 1)
log('validacion', json.dumps(val, ensure_ascii=False))

# ---- exportacion: una placa por pieza, cada una con su orientacion de impresion y sus colores pintados
outdir = os.path.splitext(out)[0]; os.makedirs(outdir, exist_ok=True)
CODE = {1: '4', 2: '8', 3: '0C', 4: '1C', 5: '2C'}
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
    ps['filament_colour'] = ['#FFFFFFFF', '#F7C1AEFF', '#0E4680FF', '#F1C02CFF', '#0B0C0DFF']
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
    R, onm, ov, ar = pc.orient_print(p['mf'], AX6)
    Vp = p['V'] @ R.T; Vp[:, :2] -= (Vp[:, :2].max(0) + Vp[:, :2].min(0)) / 2; Vp[:, 2] -= Vp[:, 2].min()
    bb = Vp.max(0) - Vp.min(0)
    nm = '%d_%s' % (i, p['nombre'])
    items.append((nm, Vp, p['F'], p['col'], p['main']))
    write_3mf(os.path.join(outdir, '%02d_%s.3mf' % (i, p['nombre'])), [items[-1]])
    sal = next((s_['sale_hacia'] for s_ in steps if s_['pieza'] == p['nombre']), None)
    rep.append(dict(num=i, nombre=p['nombre'], filamento_base=pc.FIL[p['main']], colores_mm2=p['colores_mm2'],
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
                              salida=np.zeros(3) if p['k'] == pc.CUERPO else next(np.eye(3)[s_['eje'][0]] * s_['eje'][1] for s_ in steps if s_['pieza'] == p['nombre']),
                              explota=0 if p['k'] == pc.CUERPO else (140 if p['k'] == pc.PELO else 70 if p['k'] == pc.CARA else 45)) for p in piezas],
                 pernos=[pn['p'] for pn in pins]), open(os.path.join(outdir, 'armado.pkl'), 'wb'), protocol=4)
log('listo', out)
