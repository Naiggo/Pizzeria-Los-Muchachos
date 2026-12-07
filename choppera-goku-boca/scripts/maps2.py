import pickle, numpy as np
from PIL import Image
v,f,col=pickle.load(open(__import__('sys').argv[1],'rb'))
tri=v[f]; cen=tri.mean(1); n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); area=np.linalg.norm(n,axis=1)/2; n/= (2*area[:,None]+1e-12)
print('median edge',np.median(np.linalg.norm(tri[:,1]-tri[:,0],axis=1)))
pal={1:(255,255,255),2:(247,193,174),3:(14,70,128),4:(241,192,44),5:(11,12,13)}
S=20 # px per mm
x0,x1,z0,z1=-35,35,0,76
W,H=int((x1-x0)*S),int((z1-z0)*S)
def vis(side):  # side=-1 front(-Y), +1 back
    # rasterize triangles crudely via centroid + subsamples
    depth=np.full((H,W),np.inf); idx=np.full((H,W),-1)
    bary=np.array([[1/3,1/3,1/3],[.6,.2,.2],[.2,.6,.2],[.2,.2,.6],[.5,.5,0],[0,.5,.5],[.5,0,.5]])
    for b in bary:
        p=np.einsum('k,fkd->fd',b,tri)
        px=((p[:,0]-x0)*S).astype(int); pz=((z1-p[:,2])*S).astype(int)
        d=p[:,1]*(-side)*-1 if False else (p[:,1] if side<0 else -p[:,1])
        ok=(px>=0)&(px<W)&(pz>=0)&(pz<H)
        order=np.argsort(-d[ok])  # write far first, near last
        fi=np.nonzero(ok)[0][order]
        fi=fi[d[fi]<depth[pz[fi],px[fi]]]
        depth[pz[fi],px[fi]]=d[fi]
        idx[pz[fi],px[fi]]=fi
    return idx
for side,name in((-1,'front'),(1,'back')):
    idx=vis(side)
    img=np.full((H,W,3),255,np.uint8); m=idx>=0
    img[m]=np.array([pal[c] for c in col[idx[m]]])
    if side>0: img=img[:,::-1]; idx=idx[:,::-1]
    Image.fromarray(img).save(f'{__import__('sys').argv[2]}_{name}.png'); 
