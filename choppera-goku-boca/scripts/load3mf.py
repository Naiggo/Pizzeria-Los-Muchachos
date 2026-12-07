import re, numpy as np, sys, pickle
src=sys.argv[1]; out=sys.argv[2]
txt=open(src,'rb').read()
v=np.array(re.findall(rb'<vertex x="([^"]+)" y="([^"]+)" z="([^"]+)"',txt),dtype=np.float64)
tri=re.findall(rb'<triangle v1="(\d+)" v2="(\d+)" v3="(\d+)"(?: paint_color="([^"]*)")?',txt)
f=np.array([[int(a),int(b),int(c)] for a,b,c,_ in tri],dtype=np.int64)
codes=[p.decode() for *_,p in tri]
def decode(code):
    # Bambu TriangleSelector serialization: hex string read from the end, nibble stream.
    if not code: return {0:1}
    nib=[int(ch,16) for ch in reversed(code)]
    i=0; counts={}
    def node(w):
        nonlocal i
        n=nib[i]; i+=1
        split=n&3
        if split==0:
            st=n>>2
            if st==3:
                st=nib[i]+3; i+=1
            counts[st]=counts.get(st,0)+w
        else:
            k=split+1
            for _ in range(k): node(w/k)
    try:
        node(1.0)
    except IndexError:
        pass
    return counts
cache={}
col=np.zeros(len(f),dtype=np.int8)
for k,c in enumerate(codes):
    if c not in cache:
        d=decode(c); cache[c]=max(d,key=d.get)
    col[k]=cache[c]
pickle.dump((v,f,col),open(out,'wb'))
print(v.shape,f.shape,np.unique(col,return_counts=True))
print('min',v.min(0),'max',v.max(0))
