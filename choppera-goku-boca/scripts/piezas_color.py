"""Choppera "por color": cada color es una pieza aparte y todas encastran.
(se llama desde build_choppera.py --por-color; ver GUIA_ARMADO.md)"""
import os, sys, pickle, time
import numpy as np


def run(ctx, A):
    solid, TOOL_IDS, col, v, f = ctx['solid'], ctx['TOOL_IDS'], ctx['col'], ctx['v'], ctx['f']
    mm = solid.to_mesh()
    V = np.asarray(mm.vert_properties)[:, :3].astype(np.float64); F = np.asarray(mm.tri_verts).astype(np.int64)
    fid = np.asarray(mm.face_id); ri = np.asarray(mm.run_index); rid = np.asarray(mm.run_original_id)
    c = np.zeros(len(F), np.int8); oc = np.zeros((len(F), 3))
    for k in range(len(rid)):
        a, b = ri[k] // 3, ri[k + 1] // 3
        if rid[k] not in TOOL_IDS:
            c[a:b] = col[fid[a:b]]; oc[a:b] = v[f[fid[a:b]]].mean(1)
    S = dict(V=V, F=F, c=c, oc=oc, ax=ctx['ax'], ay=ctx['ay'], z_top=ctx['z_top'], z_bot=ctx['z_bot'], sxy=ctx['sxy'], sz=ctx['sz'])
    if os.environ.get('CHOPPERA_DUMP'):
        pickle.dump((S, vars(A)), open(os.environ['CHOPPERA_DUMP'], 'wb'))
    core(S, A)


T0 = time.time()
def log(*a):
    print('[%4.0fs]' % (time.time() - T0), *a, flush=True)


FIL = {1: 'blanco', 2: 'piel', 3: 'azul', 4: 'amarillo', 5: 'negro'}
HEX = {1: '#FFFFFF', 2: '#F7C1AE', 3: '#0E4680', 4: '#F1C02C', 5: '#0B0C0D'}
# piezas estructurales (etiquetas de voxel)
CUERPO, CARA, PELO, MANO_I, MANO_D = 1, 2, 3, 4, 5
ST_NAME = {CUERPO: 'cuerpo', CARA: 'cara', PELO: 'pelo', MANO_I: 'mano_izquierda', MANO_D: 'mano_derecha'}
ST_COL = {CUERPO: 3, CARA: 2, PELO: 5, MANO_I: 2, MANO_D: 2}
AXES = {'+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0), '+Z': (0, 0, 1), '-Z': (0, 0, -1)}
# zonas en unidades del modelo original (0-75 de alto; frente = -Y)
ESCUDO_CAJA = (4.9, 12.4, 25.7, 34.2)      # x0, x1, z0, z1 del escudo pintado (relieve en 5.3..12.0 x 26.1..33.8)
CABEZA_Z = 38.5                            # por encima, el azul es sombra de Meshy (pelo/cara)
ZAPA_Z = 9.5                               # por debajo, el blanco son cordones


def surface_classes(S, A):
    """Clase de cada cara de la superficie: estructural (1..5), incrustacion (color) o escudo."""
    import trimesh
    from scipy import sparse
    from scipy.sparse.csgraph import connected_components
    V, F, c, oc = S['V'], S['F'], S['c'], S['oc']
    tm = trimesh.Trimesh(V, F, process=False)
    adj = tm.face_adjacency; area = tm.area_faces; N = tm.face_normals; C = tm.triangles_center
    nF = len(F)

    def comps(mask):
        a_ = adj[mask[adj[:, 0]] & mask[adj[:, 1]]]
        G = sparse.coo_matrix((np.ones(len(a_)), (a_[:, 0], a_[:, 1])), shape=(nF, nF))
        _, lab = connected_components(G, directed=False)
        u, inv = np.unique(lab[mask], return_inverse=True)
        out = np.full(nF, -1); out[mask] = inv
        return out, np.bincount(inv, weights=area[mask])

    def comp_stats(lab, k):
        sel = lab == k
        n = (N[sel] * area[sel, None]).sum(0)
        return sel, oc[sel].mean(0), n / (np.linalg.norm(n) + 1e-12)

    st = np.zeros(nF, np.int8)        # etiqueta estructural de la cara (0 = ninguna)
    inl = np.zeros(nF, np.int8)       # color de incrustacion (0 = ninguna)
    x0, x1, z0, z1 = ESCUDO_CAJA
    crest = np.isin(c, [3, 4]) & (oc[:, 0] > x0) & (oc[:, 0] < x1) & (oc[:, 2] > z0) & (oc[:, 2] < z1) & (N[:, 1] < -0.2)
    info = dict(ignorado_mm2={})
    # azul: cuerpo (salvo manchas azules de Meshy en la cabeza)
    blue = (c == 3) & ~crest
    st[blue & (oc[:, 2] < CABEZA_Z)] = CUERPO
    st[crest] = CUERPO
    # piel: la componente mas grande es la cara; las dos siguientes (si son grandes) las manos
    lab, ar = comps(c == 2); order = np.argsort(-ar)
    st[lab == order[0]] = CARA
    hands = [k for k in order[1:] if ar[k] > 50]
    hands = sorted(hands[:2], key=lambda k: comp_stats(lab, k)[1][0])
    for k, L in zip(hands, (MANO_I, MANO_D)):    # izquierda del muneco = x menor (mirandolo de frente)
        st[lab == k] = L
    # negro: pelo = componentes grandes; cejas y pupilas = incrustaciones
    lab, ar = comps(c == 5)
    for k in range(len(ar)):
        sel, o, n = comp_stats(lab, k)
        if ar[k] > 2000: st[sel] = PELO
        elif 42 < o[2] < 53 and n[1] < -0.5: inl[sel] = 5
    # blanco: ojos y cordones
    lab, ar = comps(c == 1)
    for k in range(len(ar)):
        sel, o, n = comp_stats(lab, k)
        if (42 < o[2] < 53 and n[1] < -0.5) or o[2] < ZAPA_Z: inl[sel] = 1
    # amarillo: todo lo que no es escudo
    inl[(c == 4) & ~crest] = 4
    for k in (1, 2, 3, 4, 5):
        m = (c == k) & (st == 0) & (inl == 0) & ~crest
        info['ignorado_mm2'][FIL[k]] = round(float(area[m].sum()), 1)
    log('clases de superficie: ignorado (toma el color vecino) mm2', info['ignorado_mm2'])
    return dict(tm=tm, adj=adj, area=area, N=N, C=C, st=st, inl=inl, crest=crest, comps=comps), info


def voxelize(solid, lo, n, h):
    from PIL import Image, ImageDraw
    I = np.zeros(n, bool)
    for k in range(n[2]):
        z = lo[2] + (k + 0.5) * h
        polys = solid.slice(z).to_polygons()
        if not polys: continue
        acc = np.zeros((n[1], n[0]), bool)
        for p in polys:
            if len(p) < 3: continue
            im = Image.new('1', (int(n[0]), int(n[1])), 0)
            q = (np.asarray(p) - lo[:2]) / h - 0.5
            ImageDraw.Draw(im).polygon([tuple(x) for x in q], fill=1)
            acc ^= np.array(im)
        I[:, :, k] = acc.T
    return I


def keep_largest(L, labels, inside, excl=None):
    """Fragmentos sueltos de cada etiqueta pasan a la etiqueta vecina mas cercana."""
    from scipy import ndimage
    bad = np.zeros(L.shape, bool); moved = {}
    for l in labels:
        cc, nc = ndimage.label(L == l)
        if nc > 1:
            sz = np.bincount(cc.ravel()); sz[0] = 0; keep = sz.argmax()
            b = (cc > 0) & (cc != keep); bad |= b; moved[l] = int(b.sum())
    if bad.any():
        idx = np.nonzero(bad); sl = tuple(slice(max(0, i.min() - 12), i.max() + 13) for i in idx)
        sub = L[sl]; good = inside[sl] & ~bad[sl] & (sub > 0) & (sub != excl)
        _, ind = ndimage.distance_transform_edt(~good, return_indices=True)
        bb = bad[sl]
        sub[bb] = sub[tuple(ind[:, bb])]
        L[sl] = sub
    return moved


def _orient(arr, ax_, sg):
    """Vista del arreglo con el eje de salida al final y creciendo en el sentido de salida."""
    a = np.moveaxis(arr, ax_, -1)
    return a[..., ::-1] if sg < 0 else a


def sweep_plan(L, P, rest, ax_, sg, W, apply=False, smooth=0, lam=0.6):
    """Pieza P sale en direccion (eje ax_, signo sg) dejando a 'rest' quietas.
    Por columna elige el corte k que minimiza el costo de reasignar voxeles: lo que queda
    delante del corte pasa a P, lo de P detras del corte pasa a las otras. W = peso (superficie visible pesa mas)."""
    isP = _orient(L == P, ax_, sg); isR = _orient(np.isin(L, rest), ax_, sg); w = _orient(W, ax_, sg)
    cols = isP.any(-1)
    if not cols.any(): return 0, 0, 0
    ii = np.nonzero(cols)
    sl = (slice(ii[0].min(), ii[0].max() + 1), slice(ii[1].min(), ii[1].max() + 1))
    p = isP[sl]; r = isR[sl]; ww = w[sl].astype(np.int32)
    cp = np.cumsum(p * ww, -1, dtype=np.int32); cr = np.cumsum(r * ww, -1, dtype=np.int32)
    z = np.zeros(cp.shape[:2] + (1,), np.int32)
    cp = np.concatenate([z, cp], -1); cr = np.concatenate([z, cr], -1)
    cost = cp + (cr[..., -1:] - cr)
    k = cost.argmin(-1); cmin = np.take_along_axis(cost, k[..., None], -1)[..., 0]
    if apply and smooth:
        # regularizacion: entre cortes de costo parecido se prefiere el mas cercano a una superficie suave
        # (lam por voxel de desvio; un voxel de superficie visible cuesta 20, uno interior 1)
        from scipy import ndimage
        m = p.any(-1); pos1 = np.arange(cost.shape[-1], dtype=np.float32)[None, None, :]
        for it in range(3):
            kk = k.astype(np.float32)
            _, ind = ndimage.distance_transform_edt(~m, return_indices=True)
            kk = kk[ind[0], ind[1]]
            kk = ndimage.gaussian_filter(ndimage.median_filter(kk, size=smooth), smooth / 4)
            k2 = (cost + lam * np.abs(pos1 - kk[..., None])).argmin(-1)
            k = np.where(m, k2, k)
        cmin = np.take_along_axis(cost, k[..., None], -1)[..., 0]
    pos = np.arange(p.shape[-1])[None, None, :]
    toP = r & (pos >= k[..., None]); toR = p & (pos < k[..., None])
    if apply:
        Lv = _orient(L, ax_, sg)[sl]          # vista: escribir modifica L
        Lv[toP] = P; Lv[toR] = -1             # -1: se resuelve con la vecina mas cercana
    return int(cmin.sum()), int(toP.sum()), int(toR.sum())


def resolve_unassigned(L, inside, excl=None):
    from scipy import ndimage
    bad = L == -1
    if not bad.any(): return
    idx = np.nonzero(bad); sl = tuple(slice(max(0, i.min() - 12), i.max() + 13) for i in idx)
    sub = L[sl]; good = inside[sl] & (sub > 0) & (sub != excl)
    _, ind = ndimage.distance_transform_edt(~good, return_indices=True)
    bb = sub == -1; sub[bb] = sub[tuple(ind[:, bb])]; L[sl] = sub


def remove_thin(L, I, h, r_mm, EXT):
    """Partes de una pieza mas finas que 2*r_mm creadas por las interfaces (no por la figura) pasan a la vecina."""
    from scipy import ndimage
    r = r_mm / h; tot = {}
    for k in ST_NAME:
        Lk = L == k
        if not Lk.any(): continue
        idx = np.nonzero(Lk); sl = tuple(slice(max(0, i.min() - 6), i.max() + 7) for i in idx)
        Mk = Lk[sl] | EXT[sl]                    # el exterior (no la cavidad) cuenta como propio: solo afina contra otras piezas
        er = ndimage.distance_transform_edt(Mk) > r
        op = ndimage.distance_transform_edt(~er) <= r + 0.5
        thin = Lk[sl] & ~op
        if thin.any():
            sub = L[sl]; sub[thin] = -1; L[sl] = sub; tot[ST_NAME[k]] = int(thin.sum())
            resolve_unassigned(L, I, excl=k)
    return tot


def assembly_order(L, I, h, log_=None):
    """Orden de desarme (inverso al de armado): en cada paso sale la pieza que menos cuesta, en una de 6 direcciones."""
    from scipy import ndimage
    surf = I & ~ndimage.binary_erosion(I)
    W = np.where(surf, 20, 1).astype(np.int8)
    present = [k for k in (PELO, CARA, MANO_I, MANO_D) if (L == k).any()]
    stay = [CUERPO] + present
    steps = []
    while present:
        best = None
        for P in present:
            rest = [k for k in stay if k != P]
            for nm, (dx, dy, dz) in AXES.items():
                ax_ = int(np.argmax(np.abs([dx, dy, dz]))); sg = [dx, dy, dz][ax_]
                cst, tp, tr = sweep_plan(L, P, rest, ax_, sg, W)
                if best is None or cst < best[0]: best = (cst, P, nm, ax_, sg, tp, tr)
        cst, P, nm, ax_, sg, tp, tr = best
        rest = [k for k in stay if k != P]
        surf_before = {k: int((surf & (L == k)).sum()) for k in stay}
        for it in range(4):
            sweep_plan(L, P, rest, ax_, sg, W, apply=True, smooth=13 if it == 0 else 0)
            resolve_unassigned(L, I, excl=P)
            keep_largest(L, rest, I)            # fragmentos sueltos de las otras (pueden pasar a P)
            keep_largest(L, [P], I, excl=P)     # fragmentos sueltos de P pasan a otra
            chk = sweep_plan(L, P, rest, ax_, sg, W)
            if chk[1] + chk[2] == 0: break
        if chk[1] + chk[2]:                     # ultimo recurso: aplicar sin limpieza (quedan astillas que se descartan al mallar)
            sweep_plan(L, P, rest, ax_, sg, W, apply=True); resolve_unassigned(L, I, excl=P); chk = sweep_plan(L, P, rest, ax_, sg, W)
        vis = int(sum(abs(int((surf & (L == k)).sum()) - surf_before[k]) for k in stay) / 2)
        steps.append(dict(pieza=ST_NAME[P], sale_hacia=nm, eje=[ax_, sg], voxeles_a_pieza=tp, voxeles_a_otras=tr,
                          superficie_recoloreada_mm2=round(vis * h * h, 1), trabados_finales=chk[1] + chk[2]))
        log('desarme: sale %s hacia %s (costo %d; %d voxeles pasan a la pieza, %d a otras; ~%.0f mm2 de superficie cambian de color; trabados %d)'
            % (ST_NAME[P], nm, cst, tp, tr, vis * h * h, chk[1] + chk[2]))
        present.remove(P); stay.remove(P)
    return steps


def _runs_fwd(c):
    """r[...,i] = cantidad de True consecutivos desde i hacia adelante (ultimo eje)."""
    r = np.zeros(c.shape, np.int16); acc = np.zeros(c.shape[:-1], np.int16)
    for i in range(c.shape[-1] - 1, -1, -1):
        acc = np.where(c[..., i], acc + 1, 0); r[..., i] = acc
    return r


def _runs_bwd(c):
    r = np.zeros(c.shape, np.int16); acc = np.zeros(c.shape[:-1], np.int16)
    for i in range(c.shape[-1]):
        acc = np.where(c[..., i], acc + 1, 0); r[..., i] = acc
    return r


def pin_sites(L, I, lo, h, P, R, ax_, sg, A):
    """Lugares para 2 pernos de R que entran en P a lo largo de la direccion de salida de P."""
    from scipy import ndimage
    out = []
    for dp in (A.perno_d, 3.0):
        rh = dp / 2 + A.perno_holgura
        nP = int(np.ceil((A.perno_largo + 0.5 + 1.2) / h)); nR = int(np.ceil(2.5 / h))
        Q = (L == P) | (L == R)
        idx = np.nonzero(Q); sl = tuple(slice(max(0, i.min() - 2), i.max() + 3) for i in idx)
        eq = ndimage.distance_transform_edt(Q[sl]) * h
        ok = eq >= rh + 1.6 + 0.5 * h
        isP = _orient((L[sl] == P) & ok, ax_, sg); isR = _orient((L[sl] == R) & ok, ax_, sg)
        rp = _runs_fwd(isP); rr = _runs_bwd(isR)
        site = np.zeros(isP.shape, bool)
        site[..., 1:] = (rp[..., 1:] >= nP) & (rr[..., :-1] >= nR)
        if not site.any(): continue
        e = _orient(eq, ax_, sg)
        ii = np.argwhere(site); ev = e[tuple(ii.T)]
        # volver a indices de la grilla completa
        shp = _orient(np.zeros(L[sl].shape, bool), ax_, sg).shape
        jj = ii.copy()
        if sg < 0: jj[:, -1] = shp[-1] - 1 - jj[:, -1]
        jj = np.insert(jj[:, :-1], ax_, jj[:, -1], axis=1) if ax_ < 2 else jj
        jj = jj + np.array([s_.start for s_ in sl])
        pts = lo + (jj + 0.5) * h
        d = np.zeros(3); d[ax_] = sg
        pts = pts - d * h / 2                    # sobre la interfaz
        a = int(np.argmax(ev)); first = pts[a]
        dist = np.linalg.norm(pts - first, axis=1)
        score = np.minimum(dist, 40) + 2 * ev
        b = int(np.argmax(score))
        out = [dict(p=first, d=d, diam=dp, edt=float(ev[a]))]
        if dist[b] >= 8: out.append(dict(p=pts[b], d=d, diam=dp, edt=float(ev[b])))
        break
    return out


def pin_solids(site, A):
    import manifold3d as M
    d = site['d']; r = site['diam'] / 2; rh = r + A.perno_holgura; Lp = A.perno_largo
    z = np.array([0, 0, 1.0]); ax_ = d / np.linalg.norm(d)
    if abs(ax_ @ z) > 0.999: R = np.eye(3) * np.sign(ax_ @ z); R[0, 0] = 1
    else:
        u = np.cross(z, ax_); u /= np.linalg.norm(u); w = np.cross(ax_, u); R = np.stack([u, w, ax_], 1)
    if abs(ax_ @ z) > 0.999: R = np.diag([1, np.sign(ax_[2]), np.sign(ax_[2])])
    def place(m, z0):
        T = np.zeros((3, 4)); T[:, :3] = R; T[:, 3] = site['p'] + ax_ * z0
        return m.transform(T)
    ch = 0.5
    pin = M.Manifold.cylinder(2.5 + Lp - ch, r, r, 48) + M.Manifold.cylinder(ch, r, r - ch, 48).translate((0, 0, 2.5 + Lp - ch))
    pin = place(pin, -2.5)
    hole = place(M.Manifold.cylinder(Lp + 0.5 + 0.3, rh, rh, 48), -0.3)
    return pin, hole


def struct_meshes(L, I, lo, h, Smf, A):
    """Malla de cada pieza estructural: nivel suavizado de su region (achicada juego/2) intersectado con el solido exacto."""
    import manifold3d as M
    from scipy import ndimage
    from skimage import measure
    dist, ind = ndimage.distance_transform_edt(~I, return_indices=True)
    ext = np.where(I, L, 0).astype(np.int8)
    near = (~I) & (dist <= 4)
    ext[near] = L[ind[0][near], ind[1][near], ind[2][near]]; del dist, ind
    g = A.juego / 2; out = {}; lost = {}
    for lab in ST_NAME:
        m = ext == lab
        if not m.any(): continue
        idx = np.nonzero(m); o = np.array([i.min() for i in idx]) - 4; e = np.array([i.max() for i in idx]) + 5
        o = np.maximum(o, 0); e = np.minimum(e, np.array(L.shape))
        sub = m[o[0]:e[0], o[1]:e[1], o[2]:e[2]]
        sub = np.pad(sub, 3)
        sd = np.where(sub, -(ndimage.distance_transform_edt(sub) - 0.5), ndimage.distance_transform_edt(~sub) - 0.5) * h
        sd = ndimage.gaussian_filter(sd, A.suavizado)
        vt, fc, _, _ = measure.marching_cubes(sd.astype(np.float32), level=-g, spacing=(h, h, h))
        vt = vt + lo + (o - 3 + 0.5) * h
        mf = M.Manifold(M.Mesh(vert_properties=vt.astype(np.float32), tri_verts=fc.astype(np.uint32)))
        if mf.status() != M.Error.NoError or mf.volume() <= 0:
            mf = M.Manifold(M.Mesh(vert_properties=vt.astype(np.float32), tri_verts=fc[:, ::-1].astype(np.uint32).copy()))
        assert mf.status() == M.Error.NoError, (ST_NAME[lab], mf.status())
        pc = mf ^ Smf
        parts = pc.decompose()
        if len(parts) > 1:
            vols = [p.volume() for p in parts]; k = int(np.argmax(vols))
            lost[ST_NAME[lab]] = round(sum(vols) - vols[k], 2); pc = parts[k]
        out[lab] = pc
        log('malla %s: %d triangulos, %.1f cm3' % (ST_NAME[lab], pc.num_tri(), pc.volume() / 1000))
    return out, lost


def core(S, A):
    import manifold3d as M
    from scipy.spatial import cKDTree
    from scipy import ndimage
    V, F = S['V'], S['F']
    Smf = M.Manifold(M.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    assert Smf.status() == M.Error.NoError
    SC, info = surface_classes(S, A)
    h = A.voxel
    lo = V.min(0) - 5 * h; n = np.ceil((V.max(0) + 5 * h - lo) / h).astype(int)
    I = voxelize(Smf, lo, n, h)
    log('voxeles: grilla %s a %.2f mm, adentro %d (%.0f cm3; solido %.0f cm3)' % (tuple(n), h, I.sum(), I.sum() * h ** 3 / 1000, Smf.volume() / 1000))
    # etiqueta estructural de cada voxel = clase estructural de la superficie mas cercana
    sm = SC['st'] > 0
    seed = np.zeros(n, np.int8)
    T = V[F[sm]]; labs = SC['st'][sm]
    for pts in [T.mean(1)] + [T[:, i] for i in range(3)]:
        q = np.clip(((pts - lo) / h).astype(int), 0, n - 1); seed[q[:, 0], q[:, 1], q[:, 2]] = labs
    _, ind = ndimage.distance_transform_edt(seed == 0, return_indices=True)
    L = np.where(I, seed[ind[0], ind[1], ind[2]], 0).astype(np.int8); del ind, seed
    # exterior "visible" = afuera y no dentro del hueco del vaso (para no dejar laminas finas pegadas al hueco)
    X, Y = np.meshgrid(lo[0] + (np.arange(n[0]) + 0.5) * h - S['ax'], lo[1] + (np.arange(n[1]) + 0.5) * h - S['ay'], indexing='ij')
    rho = np.hypot(X, Y).astype(np.float32); del X, Y
    r_base = A.base / 2 + A.holgura; taper = (A.boca / 2 + A.holgura - r_base) / A.alto
    EXT = ~I
    for kz in range(n[2]):
        z = lo[2] + (kz + 0.5) * h
        if z > S['z_bot'] - h:
            EXT[:, :, kz] &= ~(rho < r_base + taper * max(z - S['z_bot'], 0) + 2 * h)
    del rho
    for it in range(3):                      # filtro de mayoria: interfaces menos ruidosas
        cnt = np.stack([ndimage.uniform_filter((L == k).astype(np.float32), 5) for k in ST_NAME])
        L = np.where(I, np.array(list(ST_NAME), np.int8)[cnt.argmax(0)], 0).astype(np.int8); del cnt
    log('afinado previo (voxeles finos reasignados)', remove_thin(L, I, h, 1.0, EXT))
    moved = keep_largest(L, list(ST_NAME), I)
    log('etiquetas estructurales', {ST_NAME[k]: int((L == k).sum()) for k in ST_NAME}, 'fragmentos reasignados', moved)
    steps = assembly_order(L, I, h)
    # limpieza final: astillas finas que dejo el desarme y verificacion de que cada paso sigue libre
    from scipy import ndimage as _nd
    W = np.where(I & ~_nd.binary_erosion(I), 20, 1).astype(np.int8)
    for it in range(3):
        thin = remove_thin(L, I, h, 0.8, EXT); keep_largest(L, list(ST_NAME), I)
        stay = [CUERPO] + [k for k in ST_NAME if k != CUERPO and (L == k).any()]; blocked = 0
        for st_ in steps:
            P = [k for k, v in ST_NAME.items() if v == st_['pieza']][0]; stay.remove(P)
            c_ = sweep_plan(L, P, stay, st_['eje'][0], st_['eje'][1], W)
            if c_[1] + c_[2]:
                blocked += c_[1] + c_[2]
                sweep_plan(L, P, stay, st_['eje'][0], st_['eje'][1], W, apply=True); resolve_unassigned(L, I, excl=P)
        log('limpieza final %d: finos %s, trabados corregidos %d' % (it, thin, blocked))
        if not blocked and not thin: break
    log('etiquetas finales', {ST_NAME[k]: int((L == k).sum()) for k in ST_NAME})
    # pernos entre piezas estructurales (de la que queda hacia la que sale)
    pins = []
    stay = [CUERPO] + [k for k in ST_NAME if k != CUERPO and (L == k).any()]
    for st_ in steps:
        P = [k for k, v in ST_NAME.items() if v == st_['pieza']][0]; ax_, sg = st_['eje']
        stay.remove(P)
        for R in stay:
            sh = np.zeros(3, int); sh[ax_] = sg
            cont = int(((L == P) & (np.roll(L, sh[ax_], axis=ax_) == R)).sum())
            if cont < 40: continue
            ss = pin_sites(L, I, lo, h, P, R, ax_, sg, A)
            for s_ in ss: s_.update(de=R, a=P)
            pins += ss
            log('pernos %s -> %s (%d voxeles de apoyo): %s' % (ST_NAME[R], ST_NAME[P], cont,
                [('%.1f' % x['diam'], tuple(np.round(x['p'], 1)), round(x['edt'], 1)) for x in ss] or 'sin lugar'))
    SM, lost = struct_meshes(L, I, lo, h, Smf, A)
    for pn in pins:
        pin, hole = pin_solids(pn, A)
        SM[pn["de"]] = SM[pn["de"]] + pin
        SM[pn['a']] = SM[pn['a']] - hole
    log('astillas descartadas (mm3)', lost)
    if os.environ.get('PC_STAGE'):
        pickle.dump(dict(SC={k: v for k, v in SC.items() if k not in ('tm', 'comps')}, info=info, lo=lo, n=n, h=h, I=I, L=L, steps=steps, pins=pins, SM={k: (np.asarray(m.to_mesh().vert_properties), np.asarray(m.to_mesh().tri_verts)) for k, m in SM.items()}),
                    open(os.environ['PC_STAGE'], 'wb'), protocol=4)


if __name__ == '__main__':
    import argparse
    S, a = pickle.load(open(sys.argv[1], 'rb'))
    A = argparse.Namespace(**a)
    for kv in sys.argv[2:]:
        k, val = kv.split('='); setattr(A, k, type(getattr(A, k))(val) if getattr(A, k) is not None else val)
    core(S, A)
