"""Mapa rapido frente/espalda de colores por cara. Uso: python3 -I quickmap.py MESH_PKL OUT_PNG"""
import sys, pickle, numpy as np
from PIL import Image
v, f, col = pickle.load(open(sys.argv[1], 'rb')); tri = v[f]
pal = np.array([[255,0,255],[250,250,250],[247,193,174],[14,70,128],[241,192,44],[20,20,22]], np.uint8)
S = 12; X0, X1, Z1 = -35, 35, 76; W, H = 70 * S, 76 * S
outs = []
for side in (-1, 1):
    depth = np.full((H, W), np.inf); img = np.full((H, W, 3), 255, np.uint8)
    for b in np.random.default_rng(1).dirichlet([1, 1, 1], 12):
        p = np.einsum('k,fkd->fd', b, tri)
        px = ((p[:, 0] - X0) * S).astype(int); pz = ((Z1 - p[:, 2]) * S).astype(int)
        d = p[:, 1] * (1 if side < 0 else -1)
        ok = (px >= 0) & (px < W) & (pz >= 0) & (pz < H)
        fi = np.nonzero(ok)[0]; fi = fi[np.argsort(-d[fi])]
        fi = fi[d[fi] < depth[pz[fi], px[fi]]]
        depth[pz[fi], px[fi]] = d[fi]; img[pz[fi], px[fi]] = pal[col[fi]]
    outs.append(img if side < 0 else img[:, ::-1])
Image.fromarray(np.concatenate(outs, 1)).save(sys.argv[2])
