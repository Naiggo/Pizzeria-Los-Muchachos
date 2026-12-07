import pickle, numpy as np
from PIL import Image, ImageDraw, ImageFont
v,f,col=pickle.load(open('mesh.pkl','rb')); col=col.copy()
WHITE,SKIN,BLUE,YEL,BLACK=1,2,3,4,5
tri=v[f]; cen=tri.mean(1)
n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
S=20; x0,x1,z0,z1=-35,35,0,76; W,H=(x1-x0)*S,(z1-z0)*S
def P(x,z): return ((x-x0)*S,(z1-z)*S)
def depthmap(side):
    depth=np.full((H,W),np.inf)
    for b in np.array([[1/3,1/3,1/3],[.6,.2,.2],[.2,.6,.2],[.2,.2,.6],[.5,.5,0],[0,.5,.5],[.5,0,.5],[.8,.1,.1],[.1,.8,.1],[.1,.1,.8]]):
        p=np.einsum('k,fkd->fd',b,tri); px=((p[:,0]-x0)*S).astype(int); pz=((z1-p[:,2])*S).astype(int)
        d=p[:,1] if side<0 else -p[:,1]
        ok=(px>=0)&(px<W)&(pz>=0)&(pz<H)
        np.minimum.at(depth,(pz[ok],px[ok]),d[ok])
    return depth
def visible(side,dirmin=0.15):
    depth=depthmap(side)
    px=((cen[:,0]-x0)*S).astype(int).clip(0,W-1); pz=((z1-cen[:,2])*S).astype(int).clip(0,H-1)
    d=cen[:,1] if side<0 else -cen[:,1]
    facing=(-n[:,1] if side<0 else n[:,1])>dirmin
    return facing&(d<=depth[pz,px]+0.25),px,pz
F=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',int(s*S))
def text(dr,cx,cz,cap,s,fill,narrow=False):
    font=ImageFont.truetype('/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf',int(cap*1.39*S)) if narrow else F(cap*1.37); l,t,r,b=dr.textbbox((0,0),s,font=font,anchor='ls')
    X,Y=P(cx,cz-cap/2); dr.text((X-(r-l)/2-l,Y),s,font=font,anchor='ls',fill=fill)
KEY={(255,255,255):WHITE,(0,0,255):BLUE,(255,255,0):YEL,(1,1,1):BLACK}
def apply(img,vis,px,pz,only=None):
    a=np.array(img); key=np.zeros(a.shape[:2],np.int8)
    for c,k in KEY.items(): key[(a[...,0]==c[0])&(a[...,1]==c[1])&(a[...,2]==c[2])&(a[...,3]>0)]=k
    k=key[pz,px]; m=vis&(k>0)
    if only is not None: m&=np.isin(col,only)
    col[m]=k[m]; return m.sum()
# ---------- FRONT ----------
vis,px,pz=visible(-1)
inbox=lambda xa,xb,za,zb:(cen[:,0]>xa)&(cen[:,0]<xb)&(cen[:,2]>za)&(cen[:,2]<zb)
# clear old belly letters "CAB" -> yellow band
m=vis&inbox(-12.6,15.2,14.4,21.0)&np.isin(col,[BLUE,BLACK]); col[m]=YEL
# clear old shield -> jacket blue
m=vis&inbox(4.4,13.4,24.6,34.8)&np.isin(col,[BLACK,YEL]); col[m]=BLUE
img=Image.new('RGBA',(W,H),(0,0,0,0)); dr=ImageDraw.Draw(img)
def shield(cx,top,w,h,inset):
    hw=w/2-inset; t=top-inset; bot=top-h+inset*1.4; side=top-h*0.45
    pts=[(cx-hw,t),(cx+hw,t),(cx+hw,side)]
    for i in range(1,12):
        u=i/12; pts.append((cx+hw*(1-u)**1.2, side+(bot-side)*np.sin(u*np.pi/2)))
    pts.append((cx,bot))
    pts+= [(2*cx-x,z) for x,z in reversed(pts[2:-1])]
    return [P(x,z) for x,z in pts]
cx,top,w=8.9,34.6,8.4
cr=np.array(Image.open('crest.png').convert('RGBA').crop((55,22,445,478))).astype(int)
h=w*cr.shape[0]/cr.shape[1]
q=np.zeros(cr.shape,np.uint8)
r_,g_,b_,a_=cr[...,0],cr[...,1],cr[...,2],cr[...,3]
yel=(a_>128)&(r_>150)&(b_<140); blu=(a_>128)&~yel
q[yel]=(255,255,0,255); q[blu]=(0,0,255,255)
crest=Image.fromarray(q).resize((int(w*S),int(h*S)),Image.NEAREST)
X,Y=P(cx-w/2,top); img.paste(crest,(int(X),int(Y)),crest)
n1=apply(img,vis,px,pz,only=[BLUE,YEL,BLACK])
# belly band text BO | CA
img=Image.new('RGBA',(W,H),(0,0,0,0)); dr=ImageDraw.Draw(img)
text(dr,-6.3,17.7,4.3,'BO',(0,0,255)); text(dr,8.3,17.7,4.3,'CA',(0,0,255))
n2=apply(img,vis,px,pz,only=[YEL])
# eye whites (only over skin)
img=Image.new('RGBA',(W,H),(0,0,0,0)); dr=ImageDraw.Draw(img)
for ex,ez,rx,rz in ((-3.8,47.3,3.0,1.85),(5.8,47.3,3.0,1.85)):
    X0,Y0=P(ex-rx,ez+rz); X1,Y1=P(ex+rx,ez-rz); dr.ellipse([X0,Y0,X1,Y1],fill=(255,255,255))
n3=apply(img,vis,px,pz,only=[SKIN])
# ---------- BACK ----------
visb,pxb,pzb=visible(+1)
img=Image.new('RGBA',(W,H),(0,0,0,0)); dr=ImageDraw.Draw(img)
text(dr,0,33.6,2.7,'XENEIZE',(255,255,0))
text(dr,0,23.6,9.0,'12',(255,255,0))
img=img.transpose(Image.FLIP_LEFT_RIGHT)   # back is seen mirrored in model X
n4=apply(img,visb,pxb,pzb,only=[BLUE])
# ---------- feet ----------
low=cen[:,2]<9.5
col[low&(col==SKIN)]=WHITE                 # laces
col[(col==WHITE)&(cen[:,2]<1.6)]=YEL       # grey sole bottom -> yellow
col[(col==WHITE)&(cen[:,2]>=1.6)&(cen[:,2]<9.5)&(~np.isin(np.arange(len(col)),np.nonzero(low)[0]))]=WHITE
print('painted',n1,n2,n3,n4, np.unique(col,return_counts=True))
pickle.dump((v,f,col),open('mesh_painted.pkl','wb'))
