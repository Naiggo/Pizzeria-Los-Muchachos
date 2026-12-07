"""Color de textura por cara del GLB de Meshy (mismo orden de caras que el 3MF).
Uso: python3 -I facetex.py TEXTURED_GLB OUT_PKL"""
import sys, pickle, numpy as np, trimesh
g = list(trimesh.load(sys.argv[1]).geometry.values())[0]
img = np.array(g.visual.material.baseColorTexture.convert('RGB')); H, W = img.shape[:2]
fuv = g.visual.uv[g.faces].mean(1)
tc = img[((1 - fuv[:, 1] % 1) * (H - 1)).astype(int), (fuv[:, 0] % 1 * (W - 1)).astype(int)]
pickle.dump(tc, open(sys.argv[2], 'wb')); print(tc.shape)
