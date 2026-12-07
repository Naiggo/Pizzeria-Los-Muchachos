import pickle, numpy as np, trimesh, sys
from shapely.geometry import Point
v,f,col=pickle.load(open(sys.argv[1],'rb'))
m=trimesh.Trimesh(v,f,process=False)
print('watertight',m.is_watertight,'winding',m.is_winding_consistent,'bodies',len(m.split(only_watertight=False)) if len(f)<0 else '?')
for z in np.arange(2,75,3):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
    if s is None: print(z,'none'); continue
    p,_=s.to_2D(to_3D=np.eye(4))  # identity -> xy
    polys=p.polygons_full
    big=max(polys,key=lambda q:q.area)
    c=big.representative_point(); cen=big.centroid
    # best center: max inscribed circle approx via polylabel
    from shapely.ops import polylabel
    pl=polylabel(big,0.05)
    print(f"z={z:5.1f} n={len(polys)} bounds={np.round(big.bounds,1)} centroid=({cen.x:.1f},{cen.y:.1f}) r_at_(0,0)={big.exterior.distance(Point(0,0)) if big.contains(Point(0,0)) else -1:.1f} polylabel=({pl.x:.1f},{pl.y:.1f}) r={big.exterior.distance(pl):.1f}")
