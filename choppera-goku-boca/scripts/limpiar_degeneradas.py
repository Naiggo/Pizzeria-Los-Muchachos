"""Elimina triangulos degenerados (area ~0) de una malla cerrada sin abrirla.
1) manifold.simplify(eps): colapsa aristas cortas y astillas de las booleanas.
2) Agujas colineales restantes: flip de su arista mas larga con el triangulo vecino."""
import numpy as np
import manifold3d as M


def _areas(V, F):
    t = V[F]
    return np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2


def _flips(V, F, amin, it=20):
    F = F.copy()
    for _ in range(it):
        bad = np.nonzero(_areas(V, F) < amin)[0]
        if not len(bad): break
        # mapa arista dirigida -> cara
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        fid = np.tile(np.arange(len(F)), 3)
        emap = dict(zip(map(tuple, e.tolist()), fid.tolist()))
        used = set(); n = 0
        for f in bad:
            if f in used: continue
            a, b, c = F[f]
            L = [np.linalg.norm(V[b] - V[a]), np.linalg.norm(V[c] - V[b]), np.linalg.norm(V[a] - V[c])]
            k = int(np.argmax(L)); tri = [a, b, c]
            p, q, r = tri[k], tri[(k + 1) % 3], tri[(k + 2) % 3]      # arista larga p->q, vertice opuesto r
            g = emap.get((q, p))
            if g is None or g in used: continue
            s = [x for x in F[g] if x != p and x != q]
            if len(s) != 1 or s[0] == r: continue
            s = s[0]
            n1, n2 = [p, s, r], [s, q, r]                              # (p,q,r)+(q,p,s) -> (p,s,r)+(s,q,r)
            if _areas(V, np.array([n1, n2])).min() < amin * 0.5 and L[k] > 0:
                pass
            F[f] = n1; F[g] = n2; used.update((f, g)); n += 1
        if n == 0: break
    return F


def _colapsos(V, F, amin):
    """Colapsa la arista mas corta de cada degenerado; solo si cumple la condicion de enlace
    (los vecinos comunes de p y q son exactamente los 2 vertices opuestos), asi la malla sigue cerrada."""
    V = V.copy(); F = F.copy()
    bad = np.nonzero(_areas(V, F) < amin)[0]
    if not len(bad): return V, F
    from collections import defaultdict
    vf = defaultdict(set)
    for fi, t in enumerate(F.tolist()):
        for v in t: vf[v].add(fi)
    dead = np.zeros(len(F), bool); touched = set()
    def nb(v): return {x for fi in vf[v] for x in F[fi].tolist()} - {v}
    for f in bad:
        if dead[f]: continue
        a, b, c = F[f].tolist()
        if len({a, b, c} & touched): continue
        L = [np.linalg.norm(V[b] - V[a]), np.linalg.norm(V[c] - V[b]), np.linalg.norm(V[a] - V[c])]
        k = int(np.argmin(L)); tri = [a, b, c]; p, q = tri[k], tri[(k + 1) % 3]
        shared = vf[p] & vf[q]
        if len(shared) != 2: continue
        opp = {x for fi in shared for x in F[fi].tolist()} - {p, q}
        if nb(p) & nb(q) != opp: continue
        for fi in shared: dead[fi] = True
        for fi in vf[q] - shared:
            F[fi][F[fi] == q] = p; vf[p].add(fi)
        vf[p] -= shared; V[p] = (V[p] + V[q]) / 2
        touched.update(nb(p) | {p, q})
    F = F[~dead]
    used = np.unique(F); remap = -np.ones(len(V), np.int64); remap[used] = np.arange(len(used))
    return V[used], remap[F]


def limpiar(V, F, eps=1e-3, amin=1e-5):
    mf = M.Manifold(M.Mesh(np.asarray(V, np.float32), np.asarray(F, np.uint32)))
    g = mf.simplify(eps).to_mesh()
    V2 = np.asarray(g.vert_properties[:, :3], float); F2 = np.asarray(g.tri_verts, np.int64)
    V2 = np.round(V2.astype(np.float32).astype(float), 4)      # precision con la que se exporta (3MF %.4f, float32)
    F2 = _flips(V2, F2, amin)
    for _ in range(30):
        if not (_areas(V2, F2) < amin).any(): break
        V2, F2 = _colapsos(V2, F2, amin); V2 = np.round(V2, 4)
        F2 = _flips(V2, F2, amin)
    ok = M.Manifold(M.Mesh(V2.astype(np.float32), F2.astype(np.uint32))).status()
    return V2, F2, ok


if __name__ == '__main__':
    import sys, trimesh
    m = trimesh.load(sys.argv[1], force='mesh')
    print('antes', int((_areas(m.vertices, m.faces) < 1e-6).sum()))
    V, F, ok = limpiar(m.vertices, m.faces)
    t = trimesh.Trimesh(V, F, process=False)
    print('despues', int((_areas(V, F) < 1e-6).sum()), 'estanca', t.is_watertight, 'status', ok, 'vol', round(t.volume, 1))
    if len(sys.argv) > 2: t.export(sys.argv[2])
