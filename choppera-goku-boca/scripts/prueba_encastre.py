"""Pieza de prueba de encastre para las espigas de las puntas del pelo (Ø5 mm, agujeros de 7 mm de profundidad).
Un taco con 5 agujeros, cada uno con otra holgura (diametro del agujero = 5 + holgura): 0.25, 0.30, 0.35, 0.40, 0.45 mm.
Las muescas del costado dicen cual es cual: 1 muesca = 0.25 ... 5 muescas = 0.45. Mas 1 espiga de prueba.
Uso: python3 -I prueba_encastre.py salida.3mf"""
import sys, zipfile
import numpy as np, manifold3d as M
TOL = [0.25, 0.30, 0.35, 0.40, 0.45]; D, PROF, PASO = 5.0, 7.0, 13.0
taco = M.Manifold.cube((PASO * len(TOL), 14, 10))
for i, t in enumerate(TOL):
    x = PASO * (i + 0.5)
    taco -= M.Manifold.cylinder(PROF + 0.01, (D + t) / 2, (D + t) / 2, 48).translate((x, 7, 10 - PROF))
    for k in range(i + 1):   # muescas en la cara de adelante
        taco -= M.Manifold.cube((0.8, 1.2, 3)).translate((x - (i + 1) * 0.8 + k * 1.6, -0.6, 7.01))
r = D / 2; ch = 0.5; L = 13.4
esp = (M.Manifold.cylinder(ch, r - ch, r, 48) + M.Manifold.cylinder(L - 2 * ch, r, r, 48).translate((0, 0, ch))
       + M.Manifold.cylinder(ch, r, r - ch, 48).translate((0, 0, L - ch)))
esp = esp.rotate((0, 90, 0)).translate((0, 24, r)) ^ M.Manifold.cube((100, 100, 100)).translate((-50, -50, 0.4))
esp = esp.translate((0, 0, -0.4))
pieza = taco + esp
mg = pieza.to_mesh(); V = np.asarray(mg.vert_properties)[:, :3]; F = np.asarray(mg.tri_verts)
V = V - [(V[:, 0].max() + V[:, 0].min()) / 2 - 128, (V[:, 1].max() + V[:, 1].min()) / 2 - 128, V[:, 2].min()]
xml = ['<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
       ' <resources>\n  <object id="1" type="model">\n   <mesh>\n    <vertices>\n']
xml += ['     <vertex x="%.4f" y="%.4f" z="%.4f"/>\n' % tuple(p) for p in V]
xml += ['    </vertices>\n    <triangles>\n'] + ['     <triangle v1="%d" v2="%d" v3="%d"/>\n' % tuple(f) for f in F]
xml += ['    </triangles>\n   </mesh>\n  </object>\n </resources>\n <build>\n  <item objectid="1"/>\n </build>\n</model>\n']
with zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
               '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
               '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
               '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    z.writestr('3D/3dmodel.model', ''.join(xml))
import trimesh
print('prueba de encastre: %.0f x %.0f x %.0f mm, estanca=%s' % (*(V.max(0) - V.min(0)), trimesh.Trimesh(V, F).is_watertight))
