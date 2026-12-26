"""Generate a separate, measurable underside from the actual trimmed top.
Re-use every perimeter edge including holes. Never bridge gaps across objects.
"""
from collections import Counter
from kit_geometry import tint

def support(kit,role,depth):
    faces=kit.groups.get(role,[])
    if not faces:return
    if not 0<depth<=5:raise ValueError("section depth")
    if kit.uv.get(role):raise ValueError("author UV sidewall before extending "+role)
    rim={}
    counts=Counter()
    for points,n,c in faces:
        if n[1]<=1e-6:raise ValueError("Expected upward "+role)
        for a,b in zip(points,points[1:]+points[:1]):
            edge=tuple(sorted((a,b)))
            counts[edge]+=1
            if counts[edge]>2 or (a,b) in rim:raise ValueError("Duplicate section edge "+role)
            if (b,a) in rim:del rim[b,a]
            else:rim[a,b]=c
    def down(p):return (p[0],p[1]-depth,p[2])
    def tone(c):return tint(c[0] if isinstance(c[0],tuple) else c,.73)
    base=role+"Support"
    for points,_,c in faces:kit.face(base,tone(c),*map(down,reversed(points)))
    for (a,b),c in rim.items():kit.face(base,tone(c),b,a,down(a),down(b))

