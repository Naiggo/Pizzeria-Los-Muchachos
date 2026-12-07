# Se ejecuta desde build_choppera.py con --partes (usa sus variables: solid, TOOL_IDS, col, ax, ay,
# z_top, z_bot, r_at, CUTS, A, M, np, trimesh, json, os, zipfile, io).
# Encastre de solape en cada corte z=c:
#   pieza de abajo: conserva una "pollera" exterior de espesor (pollera - holgura) que sube hasta c,
#                   con un bolsillo de profundidad h + holgura; dos nervios-llave (5 y 8 mm) adelante/atras.
#   pieza de arriba: macho que baja h desde c, con ranuras para los nervios.
# La costura visible queda en z=c. Cada pieza apoya plana en la cama.
from shapely.geometry import Polygon as SPoly, MultiPolygon, box
from shapely.ops import unary_union
from shapely.geometry.polygon import orient

H = A.encastre_alto; CL = A.encastre_holgura; SK = A.encastre_pollera
NAMES = ['base', 'torso', 'cabeza']
ALLOWED = {'base': [3, 4, 1], 'torso': [3, 4, 2], 'cabeza': [5, 2, 1, 3]}
MAIN = {'base': 3, 'torso': 3, 'cabeza': 2}
CAV_COLOR = {'base': 3, 'torso': 3, 'cabeza': 5}


def to_shapely(cs):
    polys = [np.asarray(p) for p in cs.to_polygons()]
    shells, holes = [], []
    for p in polys:
        if len(p) < 3: continue
        P = SPoly(p)
        (shells if P.exterior.is_ccw else holes).append(P)
    g = unary_union([orient(x) for x in shells]) if shells else SPoly()
    for h in holes: g = g.difference(SPoly(h.exterior.coords))
    return g


def body_poly(g):
    """Poligono principal (el que rodea el eje), con sus agujeros."""
    geoms = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    from shapely.geometry import Point as SP
    for q in sorted(geoms, key=lambda q: -q.area):
        if SPoly(q.exterior).contains(SP(ax, ay)): return q
    return max(geoms, key=lambda q: q.area)


def to_cs(g):
    geoms = list(g.geoms) if isinstance(g, MultiPolygon) else [g]
    contours = []
    for q in geoms:
        if q.is_empty: continue
        q = orient(q, 1.0)
        contours.append(np.asarray(q.exterior.coords)[:-1])
        contours += [np.asarray(i.coords)[:-1] for i in q.interiors]
    return M.CrossSection(contours, M.FillRule.EvenOdd)


def prism(g, z0, z1):
    return to_cs(g).extrude(z1 - z0).translate((0, 0, z0)).as_original()


NEW_IDS = set()
def tool(m):
    NEW_IDS.add(m.original_id()); return m


BIG = 2000
cavity_r = lambda z: r_at(z) if z >= z_bot else 0.0
joints = []
S = solid
for c in CUTS:
    zs_ = np.linspace(c - H - 2, c + H + 2, 7)
    outs = [SPoly(body_poly(to_shapely(S.slice(z))).exterior) for z in zs_]
    E = outs[0]
    for o in outs[1:]: E = E.intersection(o)
    E = E.buffer(-0.3)
    if isinstance(E, MultiPolygon): E = max(E.geoms, key=lambda q: q.area)
    from shapely.geometry import Point as SPt
    hole = SPoly() if c + H + 2 < z_bot else SPt(ax, ay).buffer(cavity_r(c + H + 2) + 0.05, 256)
    # tapon: rellena huecos internos (p.ej. el hueco entre cuello y cuello de campera) en la zona del corte
    plug = tool(prism(E.difference(hole) if not hole.is_empty else E, c - H - 3, c + H + 3))
    S = S + plug
    inner = E.buffer(-SK)                      # limite exterior del macho
    male = inner.difference(hole) if not hole.is_empty else inner
    if isinstance(male, MultiPolygon): male = max(male.geoms, key=lambda q: q.area)
    # nervios-llave: adelante (-Y, 5 mm) y atras (+Y, 8 mm), del borde hacia adentro SK + 1.2 mm
    ribs = []
    for sign, w in ((-1, 5.0), (1, 8.0)):
        ys = [p[1] for p in E.exterior.coords if abs(p[0] - ax) < w]
        yb = min(ys) if sign < 0 else max(ys)
        y0, y1 = (yb - 2, yb + SK + 1.2) if sign < 0 else (yb - SK - 1.2, yb + 2)
        ribs.append(box(ax - w / 2, y0, ax + w / 2, y1).intersection(E))
    R = unary_union(ribs)
    male = male.difference(R.buffer(CL, join_style=2))
    pocket = male.buffer(CL, join_style=2).intersection(E.buffer(-SK + CL)).difference(R)
    # espesores reales
    ring_min = (E.exterior.distance(SPoly(hole.exterior)) if not hole.is_empty else None)
    joints.append(dict(c=c, E=E, hole=hole, male=male, pocket=pocket, ribs=R, ring_min=ring_min))
    print('corte z=%.1f mm: pared del anillo min %s mm, pollera %.1f mm, macho area %.0f mm2'
          % (c, 'solido' if ring_min is None else '%.2f' % ring_min, SK - CL, male.area))
    if ring_min is not None and ring_min < SK + 1.6:
        print('  AVISO: macho mas fino que 1.6 mm en algun punto (anillo %.2f mm)' % ring_min)
S = S - cav                                    # el tapon no debe invadir el vaso
if A.chaflan > 0: S = S - ch

# ---------- piezas ----------
c1, c2 = CUTS
lo = lambda z: tool(M.Manifold.cube((BIG, BIG, BIG)).translate((-BIG / 2, -BIG / 2, z - BIG)))
hi = lambda z: tool(M.Manifold.cube((BIG, BIG, BIG)).translate((-BIG / 2, -BIG / 2, z)))
j1, j2 = joints
male1 = tool(prism(j1['male'], c1 - H, c1 + 0.02)); pock1 = tool(prism(j1['pocket'], c1 - H - CL, c1 + 0.5))
male2 = tool(prism(j2['male'], c2 - H, c2 + 0.02)); pock2 = tool(prism(j2['pocket'], c2 - H - CL, c2 + 0.5))
pieces = {
    'base': (S ^ lo(c1)) - pock1,
    'torso': ((S ^ hi(c1)) ^ lo(c2)) + (male1 ^ S) - pock2,
    'cabeza': (S ^ hi(c2)) + (male2 ^ S),
}
for k in pieces:
    ps = pieces[k].decompose()
    if len(ps) > 1:
        vols = [p.volume() for p in ps]; pieces[k] = ps[int(np.argmax(vols))]
        print(k, 'astillas descartadas', len(ps) - 1, ['%.1f' % x for x in sorted(vols)[:-1]])

# ---------- validacion de holguras ----------
for a_, b_ in (('base', 'torso'), ('torso', 'cabeza'), ('base', 'cabeza')):
    inter = (pieces[a_] ^ pieces[b_]).volume()
    print('interseccion %s/%s = %.4f mm3' % (a_, b_, inter))
JUEGO = {}
for a_, b_, c_ in (('base', 'torso', c1), ('torso', 'cabeza', c2)):
    male_ = pieces[b_] ^ lo(c_ - 0.05)
    JUEGO[a_ + '/' + b_] = round(male_.min_gap(pieces[a_], 3.0), 3)
print('juego real macho-bolsillo (mm):', JUEGO)
for k, m in pieces.items():
    print(k, 'manifold', m.status(), 'genus', m.genus())


def piece_mesh(name, m):
    o = m.to_mesh()
    VO = np.asarray(o.vert_properties)[:, :3].astype(np.float64); FO = np.asarray(o.tri_verts).astype(np.int64)
    fid = np.asarray(o.face_id); ri = np.asarray(o.run_index); rid = np.asarray(o.run_original_id)
    colo = np.full(len(FO), MAIN[name], np.int8)
    for k in range(len(rid)):
        a, b = ri[k] // 3, ri[k + 1] // 3
        if rid[k] in NEW_IDS: colo[a:b] = MAIN[name]
        elif rid[k] in TOOL_IDS: colo[a:b] = CAV_COLOR[name]
        else: colo[a:b] = col[fid[a:b]]
    tc = VO[FO].mean(1); tn = np.cross(VO[FO[:, 1]] - VO[FO[:, 0]], VO[FO[:, 2]] - VO[FO[:, 0]])
    tn /= np.linalg.norm(tn, axis=1, keepdims=True) + 1e-12
    if name == 'cabeza':
        rim = (tn[:, 2] > 0.7) & (tc[:, 2] > z_top - 4) & (np.hypot(tc[:, 0] - ax, tc[:, 1] - ay) < r_at(z_top) + 30)
        colo[rim] = 5
    # colores fuera del grupo de la pieza -> vecino mayoritario permitido (iterativo)
    allowed = ALLOWED[name]
    tm_ = trimesh.Trimesh(VO, FO, process=False); adj = tm_.face_adjacency
    for _ in range(30):
        bad = ~np.isin(colo, allowed)
        if not bad.any(): break
        votes = np.zeros((len(FO), 6))
        for i, j in ((0, 1), (1, 0)):
            okj = np.isin(colo[adj[:, j]], allowed)
            np.add.at(votes, (adj[okj, i], colo[adj[okj, j]]), 1)
        nb = votes.argmax(1); fix = bad & (votes.max(1) > 0); colo[fix] = nb[fix]
    colo[~np.isin(colo, allowed)] = MAIN[name]
    return VO, FO, colo


meshes = {k: piece_mesh(k, m) for k, m in pieces.items()}
# ---------- exportar ----------
CODE = {1: '4', 2: '8', 3: '0C', 4: '1C', 5: '2C'}
FIL_NAME = {1: 'blanco', 2: 'piel', 3: 'azul', 4: 'amarillo', 5: 'negro'}
outdir = os.path.splitext(A.out)[0]
os.makedirs(outdir, exist_ok=True)
report = {}


def obj_xml(VO, FO, colo):
    b = io.StringIO()
    b.write('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n <resources>\n'
            '  <object id="1" type="model">\n   <mesh>\n    <vertices>\n')
    b.write(''.join('     <vertex x="%.4f" y="%.4f" z="%.4f"/>\n' % tuple(p) for p in VO))
    b.write('    </vertices>\n    <triangles>\n')
    b.write(''.join('     <triangle v1="%d" v2="%d" v3="%d" paint_color="%s"/>\n' % (x, y, z, CODE[k])
                    for (x, y, z), k in zip(FO, colo)))
    b.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
    return b.getvalue()


def write_3mf(path, items):
    """items: lista de (nombre, VO, FO, colo, extruder) ; una placa por pieza."""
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
            ' <metadata name="Title">Choppera Goku Boca</metadata>\n <resources>\n'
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
            z.writestr('3D/Objects/object_%d.model' % (i + 1), obj_xml(VO, FO, colo))
        z.writestr('Metadata/model_settings.config', cfg)
        z.writestr('Metadata/project_settings.config', json.dumps(ps, indent=4))


items = []; assembled = {}
for nm in NAMES:
    VO, FO, colo = meshes[nm]
    assembled[nm] = (VO.copy(), FO, colo)
    Vp = VO.copy(); Vp[:, 0] -= ax; Vp[:, 1] -= ay; Vp[:, 2] -= Vp[:, 2].min()     # orientacion de impresion: parada
    bb = Vp.max(0) - Vp.min(0)
    tmv = trimesh.Trimesh(Vp, FO, process=False)
    used = [FIL_NAME[k] for k in (1, 2, 3, 4, 5) if (colo == k).sum() > 0]
    fits = max(bb[:2]) <= A.cama and bb[2] <= A.cama
    report[nm] = dict(medidas_mm=[round(x, 1) for x in bb], estanca=bool(tmv.is_watertight), cuerpos=int(tmv.body_count),
                      volumen_cm3=round(tmv.volume / 1000, 1), colores=used, entra_en_cama=bool(fits),
                      caras_por_color={FIL_NAME[k]: int((colo == k).sum()) for k in (1, 2, 3, 4, 5) if (colo == k).sum()})
    print(nm, report[nm])
    items.append((nm, Vp, FO, colo, MAIN[nm]))
    write_3mf(os.path.join(outdir, '%s.3mf' % nm), [items[-1]])
write_3mf(A.out, items)
json.dump(dict(escala=[sxy, sz], cortes_mm=CUTS, encastre=dict(alto=H, holgura=CL, pollera=SK - CL), juego_real=JUEGO,
               juntas=[dict(c=j['c'], pared_anillo_min=j['ring_min'], macho_area=j['male'].area) for j in joints],
               piezas=report), open(os.path.join(outdir, 'reporte.json'), 'w'), indent=1, ensure_ascii=False)
pickle.dump(assembled, open(os.path.join(outdir, 'armado.pkl'), 'wb'))
print('escrito', A.out, 'y', outdir)
