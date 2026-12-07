"""Renders de un PKL (V,F,col) con three.js + Playwright.
Uso: python3 -I render.py PKL OUT_PREFIX [vista=angulo,elev,zoom,ty ...]
Requiere node_modules/three en la carpeta de view.html (npm install three@0.170.0)."""
import sys, os, pickle, subprocess, json, numpy as np, trimesh
here = os.path.dirname(os.path.abspath(__file__))
V, F, col = pickle.load(open(sys.argv[1], 'rb')); pre = sys.argv[2]
pal = {1: [245, 245, 245], 2: [247, 193, 174], 3: [14, 70, 128], 4: [241, 192, 44], 5: [25, 25, 28]}
c = np.zeros((len(F), 4), np.uint8)
for k, p in pal.items(): c[col == k] = p + [255]
m = trimesh.Trimesh(V, F, process=False); m.visual = trimesh.visual.ColorVisuals(m, face_colors=c)
m.unmerge_vertices(); m.export(os.path.join(here, '_tmp.glb'))
views = sys.argv[3:] or ['frente=0,8,1,0', 'espalda=180,8,1,0', 'tres_cuartos=35,15,1,0', 'cenital=20,70,1,0']
jobs = []
for vw in views:
    name, p = vw.split('='); a, el, z, ty = p.split(',')
    jobs.append([os.path.abspath(f'{pre}_{name}.png'), f'f=_tmp.glb&zup=1&a={a}&el={el}&z={z}&ty={ty}'])
srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8766'], cwd=here, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    subprocess.run(['node', os.path.join(here, 'shot.js'), json.dumps(jobs)], cwd=here, check=True)
finally:
    srv.kill(); os.remove(os.path.join(here, '_tmp.glb'))
