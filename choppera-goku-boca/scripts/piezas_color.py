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
CUERPO, CARA, PELO, MANO_I, MANO_D, SUELA_I, SUELA_D = 1, 2, 3, 4, 5, 6, 7
ST_NAME = {CUERPO: 'cuerpo', CARA: 'cara', PELO: 'pelo', MANO_I: 'mano_izquierda', MANO_D: 'mano_derecha',
           SUELA_I: 'suela_izquierda', SUELA_D: 'suela_derecha'}
ST_COL = {CUERPO: 3, CARA: 2, PELO: 5, MANO_I: 2, MANO_D: 2, SUELA_I: 4, SUELA_D: 4}
AXES = {'+X': (1, 0, 0), '-X': (-1, 0, 0), '+Y': (0, 1, 0), '-Y': (0, -1, 0), '+Z': (0, 0, 1), '-Z': (0, 0, -1)}
# zonas en unidades del modelo original (0-75 de alto; frente = -Y)
ESCUDO_CAJA = (4.9, 12.4, 25.7, 34.2)      # x0, x1, z0, z1 del escudo pintado (relieve en 5.3..12.0 x 26.1..33.8)
CABEZA_Z = 38.5                            # por encima, el azul es sombra de Meshy (pelo/cara)
ZAPA_Z = 9.5                               # por debajo, el blanco son cordones
SUELA_Z = 3.2                              # por debajo, el amarillo es la suela (pieza estructural: base de la zapatilla)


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
    # amarillo: las suelas son piezas estructurales; el resto (salvo el escudo) incrustaciones
    sole = (c == 4) & (oc[:, 2] < SUELA_Z)
    lab, ar = comps(sole)
    for k in range(len(ar)):
        sel = lab == k
        if ar[k] > 300: st[sel] = SUELA_I if C[sel, 0].mean() < S['ax'] else SUELA_D
    inl[(c == 4) & ~crest & (st == 0)] = 4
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
    present = [k for k in (PELO, CARA, MANO_I, MANO_D, SUELA_I, SUELA_D) if (L == k).any()]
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


# ---------------------------------------------------------------- incrustaciones y escudo
def _basis(a):
    a = a / np.linalg.norm(a)
    t = np.array([0, 0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0, 0])
    u = np.cross(t, a); u /= np.linalg.norm(u); w = np.cross(a, u)
    return u, w, a


def march_entry(I, lo, h, base, a, e_hi, e_lo, step=0.25):
    """Primera posicion (e, a lo largo de a) adentro del solido bajando desde e_hi. NaN si no hay."""
    n = np.array(I.shape); N = len(base)
    out = np.full(N, np.nan); todo = np.arange(N)
    es = np.arange(e_hi, e_lo, -step)
    for c0 in range(0, len(es), 48):
        if not len(todo): break
        ee = es[c0:c0 + 48]
        P = base[todo, None, :] + ee[None, :, None] * a
        q = np.floor((P - lo) / h).astype(np.int32)
        ok = np.all((q >= 0) & (q < n), -1)
        q = np.clip(q, 0, n - 1)
        ins = ok & I[q[..., 0], q[..., 1], q[..., 2]]
        hit = ins.any(1)
        out[todo[hit]] = ee[ins[hit].argmax(1)]
        todo = todo[~hit]
    return out


def raster_tris(T2, o2, r, shape):
    from PIL import Image, ImageDraw
    im = Image.new('1', (int(shape[0]), int(shape[1])), 0); dr = ImageDraw.Draw(im)
    Q = (T2 - o2) / r
    for t in Q:
        dr.polygon([tuple(t[0]), tuple(t[1]), tuple(t[2])], fill=1)
    return np.array(im).T


def mask_to_cs(mask, o2, r, simplify=0.03):
    import manifold3d as M
    from skimage import measure
    cs_ = measure.find_contours(np.pad(mask, 1).astype(np.float32), 0.5)
    conts = [(c_ - 1) * r + o2 + r / 2 for c_ in cs_ if len(c_) >= 4]
    if not conts: return None
    cs = M.CrossSection(conts, M.FillRule.EvenOdd)
    return cs.simplify(simplify) if simplify else cs


def prism(cs, u, w, a, e0, e1):
    T = np.zeros((3, 4)); T[:, 0] = u; T[:, 1] = w; T[:, 2] = a; T[:, 3] = a * e0
    return cs.extrude(e1 - e0).transform(T)


def hf_solid(x0, y0, step, hf, ztop, u, w, a):
    """Solido {e >= hf(s,t)} (hasta ztop) sobre una grilla regular del plano (s,t); en coordenadas del mundo."""
    import manifold3d as M
    nx, ny = hf.shape
    X = x0 + np.arange(nx) * step; Y = y0 + np.arange(ny) * step
    XX, YY = np.meshgrid(X, Y, indexing='ij'); n = nx * ny
    loc_b = np.stack([XX.ravel(), YY.ravel(), hf.ravel()], 1); loc_t = loc_b.copy(); loc_t[:, 2] = ztop
    R = np.stack([u, w, a], 1)
    verts = (np.concatenate([loc_b, loc_t]) @ R.T).astype(np.float32)
    Ix = np.arange(n).reshape(nx, ny)
    p0, p1, p2, p3 = Ix[:-1, :-1].ravel(), Ix[1:, :-1].ravel(), Ix[1:, 1:].ravel(), Ix[:-1, 1:].ravel()
    bot = np.concatenate([np.stack([p0, p2, p1], 1), np.stack([p0, p3, p2], 1)])
    top = np.concatenate([np.stack([p0, p1, p2], 1), np.stack([p0, p2, p3], 1)]) + n
    sides = []
    for e_ in (Ix[:, 0], Ix[-1, :], Ix[::-1, -1], Ix[0, ::-1]):
        for i in range(len(e_) - 1):
            pp, qq = e_[i], e_[i + 1]; sides += [[pp, qq, qq + n], [pp, qq + n, pp + n]]
    tris = np.concatenate([bot, top, np.array(sides)]).astype(np.uint32)
    m = M.Manifold(M.Mesh(vert_properties=verts, tri_verts=tris))
    if m.status() != M.Error.NoError or m.volume() <= 0:
        m = M.Manifold(M.Mesh(vert_properties=verts, tri_verts=tris[:, ::-1].copy()))
    return m


def build_inlays(S, SC, Smf, I, L, lo, h, A):
    """Incrustaciones: grupos de un color (fragmentos a menos de A.unir_mm se unen), partidos solo por orientacion
    (cada pieza entra en una direccion). Letras o partes separadas de una pieza se unen con puentes ocultos bajo la superficie."""
    import manifold3d as M
    from scipy import ndimage, sparse
    from scipy.sparse.csgraph import connected_components, minimum_spanning_tree
    from scipy.spatial import cKDTree
    from skimage.morphology import skeletonize
    V, F = S['V'], S['F']; N, area, C, adj = SC['N'], SC['area'], SC['C'], SC['adj']
    inl = SC['inl'].copy(); nF = len(F)
    # 0) color de la pieza estructural debajo de cada cara; si coincide con el de la incrustacion, no hace falta
    q = np.clip(((C - lo) / h).astype(int), 0, np.array(L.shape) - 1)
    under = L[q[:, 0], q[:, 1], q[:, 2]]
    m = inl > 0
    same = m & (np.vectorize(lambda k: ST_COL.get(int(k), 0))(under) == inl)
    dropped = {'mismo color que la pieza debajo': float(area[same].sum())}; inl[same] = 0; m = inl > 0
    # 1) grupos: componentes conexas del mismo color + union de las que quedan a menos de unir_mm
    a_ = adj[m[adj[:, 0]] & m[adj[:, 1]] & (inl[adj[:, 0]] == inl[adj[:, 1]])]
    fi = np.nonzero(m)[0]
    pairs = [a_]
    for colr in np.unique(inl[fi]):
        fc = fi[inl[fi] == colr]
        pp = cKDTree(C[fc]).query_pairs(A.unir_mm, output_type='ndarray')
        if len(pp): pairs.append(fc[pp])
        fz = fc[S['oc'][fc, 2] < ZAPA_Z]            # detalles de zapatilla (cordones, rayas): una pieza por zapatilla y lado
        if len(fz):
            for fzs in (fz[C[fz, 0] < S['ax']], fz[C[fz, 0] >= S['ax']]):     # cada zapatilla por separado
                if len(fzs) < 2: continue
                pp = cKDTree(C[fzs]).query_pairs(A.unir_zapa, output_type='ndarray')
                if len(pp): pairs.append(fzs[pp])
    pairs = np.concatenate(pairs)
    G = sparse.coo_matrix((np.ones(len(pairs)), (pairs[:, 0], pairs[:, 1])), shape=(nF, nF))
    _, grp = connected_components(G, directed=False)
    grp = np.where(m, grp, -1)
    ga = np.bincount(grp[m], weights=area[m])
    small = m & (ga[np.maximum(grp, 0)] < A.isla_min)
    dropped['islas < %.0f mm2 (ruido)' % A.isla_min] = float(area[small].sum())
    inl[small] = 0; grp[small] = -1; m = inl > 0; fi = np.nonzero(m)[0]
    # 2) cada grupo se parte solo si sus normales no entran en un cono de A.cono grados (p. ej. anillos)
    cosmax = np.cos(np.radians(A.cono))
    key = np.full(nF, -1, np.int64); nk = 0
    order = fi[np.argsort(grp[fi], kind='stable')]
    zapa_g = set()
    for fk in np.split(order, np.nonzero(np.diff(grp[order]))[0] + 1):
        n_, w_ = N[fk], area[fk]
        zg = (S['oc'][fk, 2] * w_).sum() / w_.sum() < ZAPA_Z
        if zg: zapa_g.add(int(grp[fk[0]]))
        cosmax = np.cos(np.radians(A.cono_zapa if zg else A.cono))
        axes = [(n_ * w_[:, None]).sum(0)]; axes[0] /= np.linalg.norm(axes[0]) + 1e-12
        for it in range(12):
            Ax = np.array(axes); asg = (n_ @ Ax.T).argmax(1)
            axes = [(n_[asg == i] * w_[asg == i, None]).sum(0) for i in range(len(Ax)) if (asg == i).any()]
            axes = [x / (np.linalg.norm(x) + 1e-12) for x in axes]
            Ax = np.array(axes); dots = n_ @ Ax.T; asg = dots.argmax(1); bad = dots.max(1) < cosmax
            if w_[bad].sum() <= 0.05 * w_.sum() or len(axes) >= 6: break
            nb = (n_[bad] * w_[bad, None]).sum(0); axes.append(nb / (np.linalg.norm(nb) + 1e-12))
        key[fk] = nk + asg; nk += len(axes)
    # suavizado de la particion (una cara cuyos vecinos coinciden en otra parte del mismo grupo se pasa)
    nb = np.full((nF, 3), -1, np.int64); cntn = np.zeros(nF, np.int64)
    for e0_, e1_ in ((0, 1), (1, 0)):
        ff = adj[:, e0_]; gg = adj[:, e1_]
        o_ = np.argsort(ff, kind='stable'); ff = ff[o_]; gg = gg[o_]
        first = np.searchsorted(ff, ff); rank = np.arange(len(ff)) - first + cntn[ff]
        okr = rank < 3; nb[ff[okr], rank[okr]] = gg[okr]
        np.add.at(cntn, ff, 1)
    for it in range(6):
        K = np.where(nb >= 0, key[np.maximum(nb, 0)], -2)
        for a0, b0 in ((0, 1), (0, 2), (1, 2)):
            ch = (key >= 0) & (K[:, a0] == K[:, b0]) & (K[:, a0] >= 0) & (K[:, a0] != key) & (grp[np.maximum(nb[:, a0], 0)] == grp)
            key[ch] = K[ch, a0]
    # partes chicas de un grupo se suman a la parte vecina mas grande del mismo grupo
    ka = np.bincount(key[m], weights=area[m], minlength=nk)
    for it in range(4):
        moved_ = 0
        for k_ in np.nonzero((ka > 0) & (ka < A.isla_min * 2))[0]:
            fk = np.nonzero(key == k_)[0]; g_ = grp[fk[0]]
            others = np.unique(key[(grp == g_) & (key != k_) & (key >= 0)])
            if not len(others): continue
            # la parte del grupo mas cercana (por centroides)
            cc = C[fk].mean(0)
            best = min(others, key=lambda o: np.linalg.norm(C[key == o].mean(0) - cc) - 0.01 * ka[o])
            key[fk] = best; ka[best] += ka[k_]; ka[k_] = 0; moved_ += 1
        if not moved_: break
    # zapatillas: un solo detalle por color y zapatilla (la parte mas grande, la que se ve de frente/costado);
    # lo que queda en otras orientaciones toma el color de la zapatilla (azul) para no llenarla de piezas chicas
    ka = np.bincount(key[key >= 0], weights=area[key >= 0], minlength=nk)
    for g_ in zapa_g:
        ks = np.unique(key[(grp == g_) & (key >= 0)])
        if len(ks) < 2: continue
        kb = ks[np.argmax(ka[ks])]
        rm = (grp == g_) & (key >= 0) & (key != kb)
        add0 = float(area[rm].sum()); dropped['zapatilla: otras caras del detalle (quedan azul)'] = dropped.get('zapatilla: otras caras del detalle (quedan azul)', 0) + add0
        key[rm] = -1; inl[rm] = 0
    fi = np.nonzero(key >= 0)[0]; o_ = fi[np.argsort(key[fi], kind='stable')]
    patches = np.split(o_, np.nonzero(np.diff(key[o_]))[0] + 1)
    log('incrustaciones: %d grupos de color, %d piezas candidatas (partidas por orientacion)' % (len(np.unique(grp[grp >= 0])), len(patches)))
    treeS = cKDTree(C); crest = SC['crest']
    r = 0.1; R = A.ancho_min / 2; D = A.inlay_prof; j = A.juego; Bt = A.puente_alto; Bw = A.puente_ancho
    pieces = []; widened = 0; occl = 0.0; nbridges = 0
    def add_drop(k_, v_): dropped[k_] = dropped.get(k_, 0) + float(v_)
    DBG = os.environ.get('PC_DEBUG')
    for p_ in patches:
        colr = int(inl[p_[0]]); ar = float(area[p_].sum())
        if DBG: log('  parche %s %.0f mm2 en %s' % (FIL[colr], ar, np.round(C[p_].mean(0) - [S['ax'], S['ay'], 0], 0)))
        if os.environ.get('PC_ONLY'):
            tgt = np.array([float(x) for x in os.environ['PC_ONLY'].split(',')])
            if np.linalg.norm(C[p_].mean(0) - [S['ax'], S['ay'], 0] - tgt) > 8: continue
        qq = np.clip(((C[p_] - lo) / h).astype(int), 0, np.array(L.shape) - 1)
        und = L[qq[:, 0], qq[:, 1], qq[:, 2]]; und = und[und > 0]
        host = int(np.bincount(und).argmax()) if len(und) else CUERPO
        a = (N[p_] * area[p_, None]).sum(0); u, w, a = _basis(a)
        T = V[F[p_]]; T2 = np.stack([T @ u, T @ w], -1); E = T @ a
        mg = R + Bw + 1.5
        o2 = T2.reshape(-1, 2).min(0) - mg; sh = np.ceil((T2.reshape(-1, 2).max(0) + mg - o2) / r).astype(int) + 1
        Mr = raster_tris(T2, o2, r, sh)
        rc = 3
        gs = np.stack(np.meshgrid(np.arange(0, sh[0], rc), np.arange(0, sh[1], rc), indexing='ij'), -1).reshape(-1, 2)
        st2 = o2 + (gs + 0.5) * r
        base = st2[:, :1] * u + st2[:, 1:] * w
        e_hi = (V @ a).max() + 1; e0 = march_entry(I, lo, h, base, a, e_hi, E.min() - D - 4)
        ok = np.isfinite(e0)
        dP = np.full(len(gs), np.inf); nS = np.zeros(len(gs), int)
        pe = base[ok] + e0[ok, None] * a
        dP[ok] = cKDTree(C[p_]).query(pe)[0]
        nS[ok] = treeS.query(pe)[1]
        vis = (dP <= 0.9); wok = (dP <= R + 1.0) & ~crest[nS] & ok
        gsh = ((sh[0] + rc - 1) // rc, (sh[1] + rc - 1) // rc)
        def up(b):
            g = np.zeros(gsh, bool); g[gs[:, 0] // rc, gs[:, 1] // rc] = b
            return np.repeat(np.repeat(g, rc, 0), rc, 1)[:sh[0], :sh[1]]
        Mv = Mr & up(vis)
        occl += max(0, Mr.sum() - Mv.sum()) * r * r
        # ancho minimo: los trazos mas finos que ancho_min se engrosan desde su eje
        ed = ndimage.distance_transform_edt(Mv) * r
        sk = skeletonize(Mv) & (ed < R - 0.05)
        Mf = Mv.copy()
        if sk.any():
            Mf |= (ndimage.distance_transform_edt(~sk) * r <= R) & up(wok); widened += 1
        lb, nl = ndimage.label(Mf, np.ones((3, 3)))
        keep = np.zeros_like(Mf)
        for k in range(1, nl + 1):
            comp = lb == k
            if (comp & Mv).sum() * r * r < A.area_min: add_drop('restos < %.0f mm2' % A.area_min, (comp & Mv).sum() * r * r); continue
            keep |= comp
        if DBG: log('    visible %.0f mm2 de %.0f rasterizado, final %.0f' % (Mv.sum() * r * r, Mr.sum() * r * r, keep.sum() * r * r))
        if keep.sum() * r * r < A.isla_min: add_drop('islas < %.0f mm2 (ruido)' % A.isla_min, ar); continue
        cs = mask_to_cs(keep, o2, r)
        if cs is None: continue
        bb2 = cs.bounds()
        if min(bb2[2] - bb2[0], bb2[3] - bb2[1]) < A.lado_min:
            add_drop('menor lado < %.0f mm' % A.lado_min, ar); continue
        emin = float(E.min()) - 0.5               # fondo de la losa: lo mas hondo de la propia superficie
        # losa por columna: solo hasta (superficie de esa columna - D - puente - 2 mm); evita capas de otras partes mas hondas
        G2 = np.full(gsh, np.nan); G2[gs[:, 0] // rc, gs[:, 1] // rc] = e0
        okg = np.isfinite(G2)
        if not okg.all():
            _, ind = ndimage.distance_transform_edt(~okg, return_indices=True); G2 = G2[ind[0], ind[1]]
        G2 = ndimage.minimum_filter(G2, size=7) - (D + Bt + j + 2.0)
        # losa en grilla de ~1 mm (la de 0.3 mm hacia rebajes de cientos de miles de triangulos y cortes lentos)
        sb = max(1, int(round(1.0 / (rc * r))))
        G2c = ndimage.minimum_filter(G2, size=2 * sb + 1)[::sb, ::sb]
        G2c = np.pad(G2c, ((0, 1), (0, 1)), mode='edge')
        Hs = hf_solid(o2[0] + 0.5 * r, o2[1] + 0.5 * r, rc * r * sb, G2c, e_hi + 5 + D + Bt + j, u, w, a)
        Smf_l = Smf ^ Hs
        pr = prism(cs, u, w, a, emin - D - 1.0, e_hi + 2)
        Sc = Smf_l ^ pr
        piece = Sc - Sc.translate(tuple(-D * a))
        csp = cs.offset(j, M_JT())
        prp = prism(csp, u, w, a, emin - D - j - 1.0, e_hi + 2)
        Scp = Smf_l ^ prism(csp.offset(0.3, M_JT()), u, w, a, emin - 2.0, e_hi + 3 + D + j)
        # el rebaje queda dentro de la losa de cada columna (Hs): sin esto el prisma llegaba hasta lo mas hondo de toda
        # la pieza y vaciaba el interior de la estructural en las columnas mas altas
        rec = (prp ^ Hs) - Scp.translate(tuple(-(D + j) * a))
        # puentes ocultos entre partes separadas (letras): barras bajo la superficie, de D a D+Bt de profundidad
        lb2, n2 = ndimage.label(keep, np.ones((3, 3)))
        bars = None
        if n2 > 1:
            pts = [np.argwhere(lb2 == k)[::7] for k in range(1, n2 + 1)]
            Dm = np.full((n2, n2), np.inf); best = {}
            for i_ in range(n2):
                ti = cKDTree(pts[i_])
                for j_ in range(i_ + 1, n2):
                    dd, ii = ti.query(pts[j_]); kk = int(dd.argmin())
                    Dm[i_, j_] = dd[kk] + 1e-3; best[(i_, j_)] = (pts[i_][ii[kk]], pts[j_][kk])
            mst = minimum_spanning_tree(np.where(np.isfinite(Dm), Dm, 0)).tocoo()
            rects = []
            for i_, j_ in zip(mst.row, mst.col):
                pa, pb = best[(min(i_, j_), max(i_, j_))]
                pa = o2 + (pa + 0.5) * r; pb = o2 + (pb + 0.5) * r
                dv = pb - pa; L_ = np.linalg.norm(dv) + 1e-9; dv /= L_; nv = np.array([-dv[1], dv[0]])
                pa = pa - dv * 1.5; pb = pb + dv * 1.5
                rc_ = np.array([pa - nv * Bw / 2, pb - nv * Bw / 2, pb + nv * Bw / 2, pa + nv * Bw / 2], np.float64)
                x_, y_ = rc_[:, 0], rc_[:, 1]
                if 0.5 * np.sum(x_ * np.roll(y_, -1) - np.roll(x_, -1) * y_) < 0: rc_ = rc_[::-1].copy()
                rects.append(rc_)
            nbridges += len(rects)
            bcs = M.CrossSection(rects, M.FillRule.Positive)
            Sb = Smf_l ^ prism(bcs.offset(0.3, M_JT()), u, w, a, emin - D - Bt - 3, e_hi + 3 + D + Bt)
            bars = (Sb.translate(tuple(-D * a)) - Sb.translate(tuple(-(D + Bt) * a))) ^ prism(bcs, u, w, a, emin - D - Bt - 2, e_hi + 2)
            bcp = bcs.offset(j, M_JT())
            Sbp = Smf_l ^ prism(bcp.offset(0.3, M_JT()), u, w, a, emin - D - Bt - j - 3, e_hi + 3 + D + Bt + j)
            rec_b = (Sbp.translate(tuple(-(D - 0.5) * a)) - Sbp.translate(tuple(-(D + Bt + j) * a))) ^ prism(bcp, u, w, a, emin - D - Bt - j - 2, e_hi + 2)
            if bars.status() == M.Error.NoError and rec_b.status() == M.Error.NoError and bars.volume() > 0:
                piece = piece + bars; rec = rec + rec_b
            else:
                log('    AVISO: no se pudo armar el puente oculto (%s); la pieza queda en %d partes' % (bars.status(), n2)); n2 = -n2
        if DBG: log('    estados', pr.status(), Sc.status(), (Sc - Sc.translate(tuple(-D * a))).volume(), None if bars is None else (bars.status(), bars.volume()), piece.status(), 'cs area', cs.area(), 'Sc vol', Sc.volume())
        if DBG: log('    pieza vol %.0f (cuerpos %d), emin %.1f, e_hi %.1f, partes %d' % (piece.volume(), len(piece.decompose()), emin, e_hi, n2))
        piece = keep_big(piece)
        if piece is None or piece.volume() < 1.0: continue
        pieces.append(dict(color=colr, mf=piece, rebaje=rec, eje=a, area=float(cs.area()), anfitrion=host,
                           ensanchada=bool(sk.any()), partes=int(n2), puentes=int(max(0, n2 - 1)),
                           huella_mm=[round(bb2[2] - bb2[0], 1), round(bb2[3] - bb2[1], 1)]))
    log('incrustaciones: %d piezas; descartadas (mm2) %s; engrosadas %d; puentes ocultos %d; tapado por otra parte %.0f mm2'
        % (len(pieces), {k_: round(v_, 1) for k_, v_ in dropped.items()}, widened, nbridges, occl))
    return pieces, dict(descartadas_mm2={k_: round(v_, 1) for k_, v_ in dropped.items()}, piezas_engrosadas=widened,
                        puentes_ocultos=nbridges, area_tapada_mm2=round(occl, 1))


def M_JT():
    import manifold3d as M
    return M.JoinType.Round


def keep_big(m):
    ps = m.decompose()
    if not ps: return None
    return max(ps, key=lambda x: x.volume())


def build_crest(S, SC, Smf, I, lo, h, A):
    from scipy import ndimage
    V, F = S['V'], S['F']; N, area = SC['N'], SC['area']
    cr = SC['crest']; yel = cr & (S['c'] == 4)
    a = (N[cr] * area[cr, None]).sum(0); u, w, a = _basis(a)
    r = 0.1
    T = V[F[cr]]; T2 = np.stack([T @ u, T @ w], -1)
    o2 = T2.reshape(-1, 2).min(0) - 2; sh = np.ceil((T2.reshape(-1, 2).max(0) + 2 - o2) / r).astype(int) + 1
    Ty = V[F[yel]]; Y = raster_tris(np.stack([Ty @ u, Ty @ w], -1), o2, r, sh)
    out = ndimage.binary_fill_holes(ndimage.binary_closing(Y, iterations=4))
    lb, nl = ndimage.label(out); szs = np.bincount(lb.ravel()); szs[0] = 0; out = lb == szs.argmax()
    out = ndimage.binary_opening(out, iterations=3)
    Y &= out
    lb, nl = ndimage.label(Y); szs = np.bincount(lb.ravel()); Y &= (szs[lb] * r * r >= 0.3)
    gs = np.argwhere(out[::2, ::2]) * 2; st2 = o2 + (gs + 0.5) * r
    base = st2[:, :1] * u + st2[:, 1:] * w
    e_hi = (V @ a).max() + 1
    e0 = march_entry(I, lo, h, base, a, e_hi, (V @ a).min())
    e0 = e0[np.isfinite(e0)]
    e_min = float(np.percentile(e0, 1)); e_max = float(np.percentile(e0, 99))
    e_front = min(e_max, e_min + 1.5)          # sobresale a lo sumo 1.5 mm en los bordes; donde el pecho abulta, queda embutido
    e_back = min(e_front - A.parche_prof, e_min - 1.0)
    cs_out = mask_to_cs(out, o2, r, 0.02); cs_y = mask_to_cs(Y, o2, r, 0.02)
    base_m = prism(cs_out, u, w, a, e_back, e_front)
    relief = prism(cs_y, u, w, a, e_front - 0.01, e_front + A.parche_relieve)
    patch = base_m + relief
    j = A.juego
    pocket = prism(cs_out.offset(j, M_JT()), u, w, a, e_back - j, e_hi + 2)
    bb = cs_out.bounds()
    info = dict(eje=[round(x, 3) for x in a], ancho_mm=round(bb[2] - bb[0], 1), alto_mm=round(bb[3] - bb[1], 1),
                espesor_base_mm=round(e_front - e_back, 2), relieve_mm=A.parche_relieve,
                sobresale_max_mm=round(e_front - e_min, 2), embutido_max_mm=round(max(0, e_max - e_front), 2), cambio_color_altura_mm=round(e_front - e_back, 2))
    log('escudo: parche %.1f x %.1f mm, base %.2f mm + relieve %.1f, sobresale hasta %.1f mm del pecho'
        % (info['ancho_mm'], info['alto_mm'], info['espesor_base_mm'], A.parche_relieve, info['sobresale_max_mm']))
    return dict(mf=patch, pocket=pocket, eje=a, info=info, e_back=e_back, e_front=e_front)


# ---------------------------------------------------------------- armado, validacion y salida
def zona(cen, S):
    x, y, z = cen[0] - S['ax'], cen[1] - S['ay'], cen[2]
    H = S['sz']                       # mm por unidad del modelo original
    alt = 'zapatilla' if z < 9.5 * H else 'pierna' if z < 14.5 * H else 'torso' if z < 37 * H else 'cabeza'
    lado = 'frente' if y < -abs(x) * 0.6 else 'espalda' if y > abs(x) * 0.6 else ('der' if x > 0 else 'izq')
    return '%s_%s' % (alt, lado)


def orient_print(mf, cands):
    """Elige la orientacion de impresion con menos voladizo (>45 grados). Devuelve (R, nombre, voladizo_mm2, area_mm2)."""
    import trimesh
    m = mf.to_mesh(); V = np.asarray(m.vert_properties)[:, :3].astype(float); F = np.asarray(m.tri_verts).astype(np.int64)
    tm = trimesh.Trimesh(V, F, process=False); n_ = tm.face_normals; ar = tm.area_faces; c_ = tm.triangles_center
    best = None
    for nm, up in cands:
        up = np.asarray(up, float); up /= np.linalg.norm(up)
        hgt = c_ @ up; base = (V @ up).min()
        ov = (n_ @ up < -0.707) & (hgt > base + 0.4)
        o = float(ar[ov].sum()); key = o + 0.002 * ((V @ up).max() - base) * ar.sum() / 100
        if best is None or key < best[0]:
            u, w, a = _basis(up); best = (key, np.stack([u, w, a]), nm, o)
    return best[1], best[2], best[3], float(ar.sum())


def mesh_arrays(mf):
    m = mf.to_mesh()
    return np.asarray(m.vert_properties)[:, :3].astype(np.float64), np.asarray(m.tri_verts).astype(np.int64)


def obj_model_xml(V, F):
    import io
    b = io.StringIO()
    b.write('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n <resources>\n'
            '  <object id="1" type="model">\n   <mesh>\n    <vertices>\n')
    np.savetxt(b, V, fmt='     <vertex x="%.4f" y="%.4f" z="%.4f"/>')
    b.write('    </vertices>\n    <triangles>\n')
    np.savetxt(b, F, fmt='     <triangle v1="%d" v2="%d" v3="%d"/>')
    b.write('    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build/>\n</model>\n')
    return b.getvalue()


def write_bambu(path, plates, A, cambios=None):
    """plates: lista de (nombre_placa, [(nombre, V, F, extrusor, (x, y))]); V ya en orientacion de impresion, centrado en XY y z>=0.
    cambios: {indice_placa: [(z, extrusor)]} cambios de color por altura (escudo)."""
    import json, zipfile
    cols_ = int(np.ceil(np.sqrt(len(plates)))); stride = A.cama * 1.2
    objs, builds, rels, cfg_objs, cfg_plates, files = [], [], [], [], [], []
    oi = 0
    for pi, (pnm, items) in enumerate(plates):
        ox = (pi % cols_) * stride; oy = -(pi // cols_) * stride
        inst = []
        for (nm, V, F, ext, (x, y)) in items:
            oi += 1; oid = 2 * oi; path_i = '/3D/Objects/object_%d.model' % oi
            files.append((path_i, V, F))
            objs.append(f'  <object id="{oid}" type="model">\n   <components>\n    <component p:path="{path_i}" objectid="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>\n   </components>\n  </object>\n')
            builds.append(f'  <item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 {ox + x:.3f} {oy + y:.3f} 0" printable="1"/>\n')
            rels.append(f' <Relationship Target="{path_i}" Id="rel-{oi}" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n')
            cfg_objs.append(f'''  <object id="{oid}">
    <metadata key="name" value="{nm}"/>
    <metadata key="extruder" value="{ext}"/>
    <part id="1" subtype="normal_part">
      <metadata key="name" value="{nm}"/>
      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>
      <mesh_stat face_count="{len(F)}" edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/>
    </part>
  </object>
''')
            inst.append(f'''    <model_instance>
      <metadata key="object_id" value="{oid}"/>
      <metadata key="instance_id" value="0"/>
      <metadata key="identify_id" value="{oi}"/>
    </model_instance>
''')
        cfg_plates.append(f'''  <plate>
    <metadata key="plater_id" value="{pi + 1}"/>
    <metadata key="plater_name" value="{pnm}"/>
    <metadata key="locked" value="false"/>
{''.join(inst)}  </plate>
''')
    main = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
            'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="Application">BambuStudio-02.03.01.00</metadata>\n'
            ' <metadata name="BambuStudio:3mfVersion">2</metadata>\n'
            ' <metadata name="Title">Choppera Goku Boca - una pieza por color</metadata>\n <resources>\n'
            + ''.join(objs) + ' </resources>\n <build>\n' + ''.join(builds) + ' </build>\n</model>\n')
    cfg = '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + ''.join(cfg_objs) + ''.join(cfg_plates) + '  <assemble>\n  </assemble>\n</config>\n'
    ps = json.load(open(os.path.join(A.meta, 'Metadata/project_settings.config')))
    ps['filament_colour'] = ['#FFFFFFFF', '#F7C1AEFF', '#0E4680FF', '#F1C02CFF', '#0B0C0DFF']
    ps['printer_model'] = 'Bambu Lab P2S'; ps['wipe_tower_x'] = ['15']; ps['wipe_tower_y'] = ['220']
    rd = lambda p_: open(os.path.join(A.meta, p_)).read()
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.writestr('[Content_Types].xml', rd('[Content_Types].xml'))
        z.writestr('_rels/.rels', rd('_rels/.rels'))
        z.writestr('3D/_rels/3dmodel.model.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n' + ''.join(rels) + '</Relationships>\n')
        z.writestr('3D/3dmodel.model', main)
        for path_i, V, F in files:
            z.writestr(path_i.lstrip('/'), obj_model_xml(V, F))
        z.writestr('Metadata/model_settings.config', cfg)
        z.writestr('Metadata/project_settings.config', json.dumps(ps, indent=4))
        if cambios:
            x = '<?xml version="1.0" encoding="utf-8"?>\n<custom_gcodes_per_layer>\n'
            for pi, lst in cambios.items():
                x += '<plate>\n<plate_info id="%d"/>\n' % (pi + 1)
                for zc, ex in lst:
                    x += '<layer top_z="%.2f" type="2" extruder="%d" color="%s" extra="" gcode="tool_change"/>\n' % (zc, ex, HEX[ex])
                x += '<mode value="MultiAsSingle"/>\n</plate>\n'
            x += '</custom_gcodes_per_layer>\n'
            z.writestr('Metadata/custom_gcode_per_layer.xml', x)


def pack(items, A, sep=6.0, margin=8.0):
    """items: lista de (clave, ancho, prof). Estantes simples; devuelve lista de placas [(clave, x, y)] (centros, coords de placa)."""
    W = A.cama - 2 * margin
    items = sorted(items, key=lambda t: -t[2]); plates = []; cur = []; x = 0; y = 0; rowh = 0
    for k, w, d in items:
        if x + w > W and x > 0: x = 0; y += rowh + sep; rowh = 0
        if y + d > W and cur: plates.append(cur); cur = []; x = 0; y = 0; rowh = 0
        cur.append((k, margin + x + w / 2, margin + y + d / 2)); x += w + sep; rowh = max(rowh, d)
    if cur: plates.append(cur)
    return plates


_CUT_DATA = None


def _marr(m):
    mm = m.to_mesh(); return (np.asarray(mm.vert_properties, np.float32)[:, :3].copy(), np.asarray(mm.tri_verts, np.uint32).copy())


def _mfa(arr):
    import manifold3d as M
    return M.Manifold(M.Mesh(vert_properties=arr[0], tri_verts=arr[1]))


def _cut_job(job):
    import manifold3d as M
    ix, later = job
    mf = _mfa(_CUT_DATA[ix][0])
    later = [jx for jx in later if (mf ^ _mfa(_CUT_DATA[jx][1])).volume() > 1e-3]
    if not later: return ix, None, 0
    mf = mf - M.Manifold.batch_boolean([_mfa(_CUT_DATA[jx][1]) for jx in later], M.OpType.Add)
    return ix, _marr(mf), len(later)


def finish(S, A, SC, Smf, I, L, lo, h, steps, pins, SM, info, thin, lost):
    import manifold3d as M, json, trimesh
    inl, inl_info = build_inlays(S, SC, Smf, I, L, lo, h, A)
    cr = build_crest(S, SC, Smf, I, lo, h, A)
    inl.sort(key=lambda d_: -d_['area'])
    # cortes entre incrustaciones vecinas: la que va despues se lleva su rebaje de la anterior
    bR = [np.array(d_['rebaje'].bounding_box()) for d_ in inl]; ncut = 0; jobs = []
    for ix in range(len(inl)):
        bi = np.array(inl[ix]['mf'].bounding_box())
        later = [jx for jx in range(ix + 1, len(inl)) if np.all(bi[:3] <= bR[jx][3:]) and np.all(bR[jx][:3] <= bi[3:])]
        jobs.append((ix, later))
    # en paralelo (una incrustacion por proceso): las restas entre superficies casi coincidentes son lentas
    import multiprocessing as mp
    global _CUT_DATA
    _CUT_DATA = [(_marr(d_['mf']), _marr(d_['rebaje'])) for d_ in inl]
    with mp.get_context('fork').Pool(max(1, min(4, os.cpu_count() or 1))) as pool:
        res = pool.map(_cut_job, [jb for jb in jobs if jb[1]])
    for ix, arr, nc in res:
        if arr is not None: inl[ix]['mf'] = _mfa(arr)
        ncut += nc
    log('cortes entre incrustaciones vecinas: %d' % ncut)
    bp = np.array(cr['pocket'].bounding_box())
    for d_ in inl:
        b_ = np.array(d_['mf'].bounding_box())
        if np.all(b_[:3] <= bp[3:]) and np.all(bp[:3] <= b_[3:]):
            d_['mf'] = keep_big(d_['mf'] - cr['pocket'])
    inl = [d_ for d_ in inl if d_['mf'] is not None and d_['mf'].volume() > 1.0]
    # todos los rebajes se tallan una sola vez en el solido exacto; despues cada estructural (malla suavizada,
    # sin caras coincidentes) se interseca con ese solido tallado: mucho mas rapido que restar rebaje por pieza
    U = M.Manifold.batch_boolean([d_['rebaje'] for d_ in inl] + [cr['pocket']], M.OpType.Add)
    Smf_r = Smf - U
    log('rebajes tallados en el solido (%d)' % (len(inl) + 1))
    SM, lost = struct_meshes(L, I, lo, h, Smf_r, A)
    for pn in pins:
        pin, hole = pin_solids(pn, A)
        SM[pn["de"]] = SM[pn["de"]] + (pin - U)
        SM[pn['a']] = SM[pn['a']] - hole
    log('astillas descartadas (mm3)', lost)
    # solapes chicos entre estructurales (uniones triples del suavizado): la que se arma despues cede
    order0 = [CUERPO] + [[k for k, v in ST_NAME.items() if v == st_['pieza']][0] for st_ in steps[::-1]]
    for ik, k in enumerate(order0):
        for e in order0[:ik]:
            if k in SM and e in SM:
                ov = (SM[k] ^ SM[e]).volume()
                if ov > 0.02:
                    SM[k] = keep_big(SM[k] - SM[e]); log('  solape %s/%s %.2f mm3 resuelto' % (ST_NAME[e], ST_NAME[k], ov))
    # ---- lista de piezas en orden de armado
    order_st = [CUERPO] + [[k for k, v in ST_NAME.items() if v == st_['pieza']][0] for st_ in steps[::-1]]
    salida_st = {CUERPO: np.zeros(3)}
    for st_ in steps:
        d = np.zeros(3); d[st_['eje'][0]] = st_['eje'][1]; salida_st[[k for k, v in ST_NAME.items() if v == st_['pieza']][0]] = d
    piezas = []
    for k in order_st:
        if k not in SM or SM[k] is None: continue
        piezas.append(dict(nombre=ST_NAME[k], tipo='estructural', color=ST_COL[k], mf=SM[k], salida=salida_st[k],
                           explota=0 if k == CUERPO else (140 if k == PELO else 70 if k == CARA else 45)))
    piezas.append(dict(nombre='escudo_parche', tipo='parche', color=3, mf=cr['mf'], salida=cr['eje'], explota=35))
    cnt = {}
    for d_ in inl:
        b = np.array(d_['mf'].bounding_box()); cen = (b[:3] + b[3:]) / 2
        nm = '%s_%s' % (FIL[d_['color']], zona(cen, S)); cnt[nm] = cnt.get(nm, 0) + 1
        piezas.append(dict(nombre='%s_%02d' % (nm, cnt[nm]), tipo='incrustacion', color=d_['color'], mf=d_['mf'], salida=d_['eje'],
                           explota=22, anfitrion=ST_NAME.get(d_['anfitrion']), ensanchada=d_['ensanchada'], partes_unidas=d_['partes'], huella_mm=d_['huella_mm']))
    for i, p_ in enumerate(piezas): p_['num'] = i + 1
    log('piezas: %d (%s)' % (len(piezas), {FIL[c]: sum(1 for p_ in piezas if p_['color'] == c) for c in FIL}))
    for p_ in piezas:
        b = np.array(p_['mf'].bounding_box()); log('   %2d %-28s %-9s %5.1f x %5.1f x %5.1f mm' % (p_['num'], p_['nombre'], FIL[p_['color']], *(b[3:] - b[:3])))
    # ---- validacion
    # astillas de contacto (bordes de parches vecinos, puentes ocultos): la pieza que se arma despues cede
    bbs = [np.array(p_['mf'].bounding_box()) for p_ in piezas]; ced = []
    for j in range(len(piezas)):
        for i in range(j):
            bi, bj = bbs[i], bbs[j]
            if not all(bi[k] <= bj[k + 3] and bj[k] <= bi[k + 3] for k in range(3)): continue
            ov = (piezas[i]['mf'] ^ piezas[j]['mf']).volume()
            if ov > 0.01:
                v0 = piezas[j]['mf'].volume(); nm = keep_big(piezas[j]['mf'] - piezas[i]['mf'])
                if nm is not None and nm.volume() > 0.9 * v0:
                    piezas[j]['mf'] = nm; ced.append((piezas[i]['nombre'], piezas[j]['nombre'], round(ov, 3)))
    log('astillas de contacto resueltas: %d %s' % (len(ced), ced[:6]))
    val = dict(piezas_no_estancas=[], interferencias=[], juego_min_mm={}, astillas_estructurales_mm3=lost,
               voxeles_finos_residuales=thin)
    bbs = [np.array(p_['mf'].bounding_box()) for p_ in piezas]
    for p_ in piezas:
        V_, F_ = mesh_arrays(p_['mf'])
        tm = trimesh.Trimesh(V_, F_, process=False)
        p_['estanca'] = bool(tm.is_watertight and p_['mf'].status() == M.Error.NoError)
        p_['volumen_cm3'] = round(p_['mf'].volume() / 1000, 2)
        if not p_['estanca']: val['piezas_no_estancas'].append(p_['nombre'])
    gaps = []
    for i in range(len(piezas)):
        for j in range(i + 1, len(piezas)):
            bi, bj = bbs[i], bbs[j]
            if not all(bi[k] <= bj[k + 3] + 0.5 and bj[k] <= bi[k + 3] + 0.5 for k in range(3)): continue
            inter = (piezas[i]['mf'] ^ piezas[j]['mf']).volume()
            if inter > 0.05: val['interferencias'].append([piezas[i]['nombre'], piezas[j]['nombre'], round(inter, 3)])
            if piezas[i]['tipo'] != 'estructural' or piezas[j]['tipo'] != 'estructural' or True:
                g = piezas[i]['mf'].min_gap(piezas[j]['mf'], 0.6)
                if g < 0.6: gaps.append((g, piezas[i]['nombre'], piezas[j]['nombre']))
    log('interferencias y juego revisados'); gaps.sort()
    val['juego_min_mm'] = dict(minimo=round(gaps[0][0], 3) if gaps else None, entre=gaps[0][1:] if gaps else None,
                               pares_en_contacto_cercano=len(gaps),
                               percentil_5=round(float(np.percentile([g[0] for g in gaps], 5)), 3) if gaps else None)
    vol_sum = sum(p_['mf'].volume() for p_ in piezas)
    val['volumen_figura_cm3'] = round(Smf.volume() / 1000, 1); val['volumen_piezas_cm3'] = round(vol_sum / 1000, 1)
    union = M.Manifold.batch_boolean([p_['mf'] for p_ in piezas], M.OpType.Add)
    val['material_fuera_de_la_figura_cm3'] = round((union - Smf).volume() / 1000, 2)
    val['huecos_de_juego_cm3'] = round((Smf - union).volume() / 1000, 2)
    log('validacion', json.dumps(val, ensure_ascii=False)[:1500])
    # ---- orientacion de impresion, exportacion
    outdir = os.path.splitext(A.out)[0]; os.makedirs(outdir, exist_ok=True)
    AX6 = [(k_, v_) for k_, v_ in AXES.items()]
    printed = {}
    for p_ in piezas:
        if p_['tipo'] == 'parche': cands = [('base apoyada (relieve arriba)', p_['salida'])]
        elif p_['tipo'] == 'incrustacion': cands = [('cara vista arriba', p_['salida']), ('cara vista abajo', -p_['salida'])] + AX6
        else: cands = AX6
        R, onm, ov, ar = orient_print(p_['mf'], cands)
        V_, F_ = mesh_arrays(p_['mf']); Vp = V_ @ R.T
        Vp[:, :2] -= (Vp[:, :2].max(0) + Vp[:, :2].min(0)) / 2; Vp[:, 2] -= Vp[:, 2].min()
        bb = Vp.max(0) - Vp.min(0)
        p_.update(orientacion=onm, voladizo_mm2=round(ov, 1),
                  soportes='no' if ov < max(15, 0.01 * ar) else ('minimos (arbol, solo en voladizos)' if ov < 0.06 * ar else 'si (arbol)'),
                  medidas_mm=[round(x, 1) for x in bb], entra_en_cama=bool(bb.max() <= A.cama))
        printed[p_['num']] = (Vp, F_)
        write_bambu(os.path.join(outdir, '%02d_%s.3mf' % (p_['num'], p_['nombre'])),
                    [(p_['nombre'], [(p_['nombre'], Vp, F_, p_['color'], (A.cama / 2, A.cama / 2))])], A,
                    cambios={0: [(cr['info']['cambio_color_altura_mm'], 4)]} if p_['tipo'] == 'parche' else None)
    plates = []; cambios = {}
    for c in (3, 5, 2, 4, 1):
        its = [(p_['num'], p_['medidas_mm'][0], p_['medidas_mm'][1]) for p_ in piezas if p_['color'] == c and p_['tipo'] != 'parche']
        for k_, pl in enumerate(pack(its, A)):
            plates.append(('%s %d' % (FIL[c], k_ + 1), [(next(q for q in piezas if q['num'] == n_)['nombre'], printed[n_][0], printed[n_][1], c, (x, y)) for n_, x, y in pl]))
    pp = [p_ for p_ in piezas if p_['tipo'] == 'parche'][0]
    cambios[len(plates)] = [(cr['info']['cambio_color_altura_mm'], 4)]
    plates.append(('escudo (azul + cambio a amarillo)', [(pp['nombre'], printed[pp['num']][0], printed[pp['num']][1], 3, (A.cama / 2, A.cama / 2))]))
    for pnm, its in plates:
        for (nm_, *_r) in its:
            next(q for q in piezas if q['nombre'] == nm_)['placa'] = pnm
    write_bambu(A.out, plates, A, cambios)
    log('escrito', A.out, 'con', len(plates), 'placas')
    rep = dict(escala=[S['sxy'], S['sz']], parametros={k_: getattr(A, k_) for k_ in ('voxel', 'suavizado', 'inlay_prof', 'juego', 'ancho_min', 'area_min', 'perno_d', 'perno_holgura', 'perno_largo', 'parche_prof', 'parche_relieve', 'pared_color', 'isla_min', 'unir_mm', 'cono', 'cono_zapa', 'unir_zapa', 'lado_min', 'puente_alto', 'puente_ancho')},
               clases_superficie=info, desarme=steps, incrustaciones=inl_info, escudo=cr['info'],
               pernos=[dict(de=ST_NAME[pn['de']], a=ST_NAME[pn['a']], diametro=pn['diam'], punto=[round(float(x), 1) for x in pn['p']], direccion=[int(x) for x in pn['d']]) for pn in pins],
               validacion=val, placas=[(pnm, len(its)) for pnm, its in plates],
               piezas=[{k_: (v_.tolist() if isinstance(v_, np.ndarray) else v_) for k_, v_ in p_.items() if k_ not in ('mf',)} for p_ in piezas])
    json.dump(rep, open(os.path.join(outdir, 'reporte.json'), 'w'), indent=1, ensure_ascii=False, default=float)
    arm = [dict(nombre=p_['nombre'], tipo=p_['tipo'], color=p_['color'], salida=np.asarray(p_['salida'], float), explota=p_['explota'], anfitrion=p_.get('anfitrion'),
                V=mesh_arrays(p_['mf'])[0], F=mesh_arrays(p_['mf'])[1]) for p_ in piezas]
    pickle.dump(dict(piezas=arm, pernos=[pn['p'] for pn in pins], S={k_: S[k_] for k_ in ('ax', 'ay', 'z_top', 'z_bot', 'sz')}),
                open(os.path.join(outdir, 'armado.pkl'), 'wb'), protocol=4)
    log('listo: reporte y armado en', outdir)


def core(S, A):
    import manifold3d as M
    from scipy.spatial import cKDTree
    from scipy import ndimage
    V, F = S['V'], S['F']
    Smf = M.Manifold(M.Mesh(vert_properties=V.astype(np.float32), tri_verts=F.astype(np.uint32)))
    assert Smf.status() == M.Error.NoError
    SC, info = surface_classes(S, A)
    RES = os.environ.get('PC_RESUME')
    if RES and os.path.exists(RES):
        d = pickle.load(open(RES, 'rb'))
        lo, n, h, I, L, steps, pins, thin, lost = (d.get(k, {}) for k in ('lo', 'n', 'h', 'I', 'L', 'steps', 'pins', 'thin', 'lost'))
        SM = None
        log('estructurales retomados de', RES)
    else:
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
        SM = None; lost = {}
        if os.environ.get('PC_STAGE'):
            pickle.dump(dict(SC={k: v for k, v in SC.items() if k not in ('tm', 'comps')}, info=info, lo=lo, n=n, h=h, I=I, L=L, steps=steps, pins=pins, thin=thin, lost=lost, SM={}),
                        open(os.environ['PC_STAGE'], 'wb'), protocol=4)

    finish(S, A, SC, Smf, I, L, lo, h, steps, pins, SM, info, thin, lost)


if __name__ == '__main__':
    import argparse
    S, a = pickle.load(open(sys.argv[1], 'rb'))
    A = argparse.Namespace(**a)
    for k_, v_ in dict(cono_zapa=60.0, unir_zapa=20.0).items(): A.__dict__.setdefault(k_, v_)
    for kv in sys.argv[2:]:
        k, val = kv.split('='); setattr(A, k, type(getattr(A, k))(val) if getattr(A, k) is not None else val)
    core(S, A)
