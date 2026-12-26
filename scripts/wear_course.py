"""Strip geometry on the same cross-sections as the walk surface. Colour varies by lane and drainage."""
from math import sin,cos,exp,ceil,dist
from kit_geometry import tint
def wearing(k,role,d,ring,col,width,span,travel,wet):
    # Share the top and bottom ring topology even at the end caps. No coplanar overlay.
    bands=[0,.067,.184,.264,.35,.5,.65,.736,.816,.933,1]
    if len(d)*44>5500:bands=[0,.21,.5,.79,1]
    if len(d)*20>5500:bands=[0,.5,1]
    n=len(bands)
    across=width/max(width,span)
    def emit(p0,p1,p2,p3,uv,tones):
        for a,b,c in ((0,1,2),(0,2,3)):
            pts=(p0,p1,p2,p3)
            k.face(role,(tones[a],tones[b],tones[c]),pts[a],pts[b],pts[c])
            k.uv[role].extend(uv[i] for i in (a,b,c))
    def section(s):
        a,b,c,e=ring(s)
        top=[];bottom=[];tones=[]
        for f in bands:
            blend=lambda p,q:tuple(u+(v-u)*f for u,v in zip(p,q))
            # Exact end points also meet the existing float32 collision guides.
            top.append(a if f==0 else b if f==1 else blend(a,b))
            bottom.append(e if f==0 else c if f==1 else blend(e,c))
            offset=f-.5
            noise=.48*sin(.87*s+f*14)+.33*cos(s*.42+f*6)+.17*sin(s*2.3-f*21)
            track=abs(offset)-.236 if travel=='wheels' else offset+.048*sin(s*.26)
            use=exp(-((track/(.063 if travel=='wheels' else .19))**2))
            low=exp(-((abs(offset)-.41)/.13)**2)*(1 if wet else .17)
            tones.append(tint(col,1.+.085*noise+.13*use-low*(.20+.09*noise)))
        return top,bottom,tones
    prev=section(d[0])
    for j,s in enumerate(d):
        t,b,c=section(s)
        if j in (0,len(d)-1):
            for i in range(n-1):
                u,v=bands[i]*across,bands[i+1]*across
                pts=[t[i],t[i+1],b[i+1],b[i]]
                uv=[(u,0),(v,0),(v,.444/span),(u,.444/span)]
                shades=[c[i],c[i+1],col,col]
                if not j:pts.reverse();uv.reverse();shades.reverse()
                emit(*pts,uv,shades)
        if j:
            T,B,C=prev
            phase=int((d[j-1]+s)*.5/span)
            x,y=max(0.,d[j-1]/span-phase),min(1.,s/span-phase)
            for i in range(n-1):
                u,v=bands[i]*across,bands[i+1]*across
                emit(T[i],T[i+1],t[i+1],t[i],[(x,u),(x,v),(y,v),(y,u)],[C[i],C[i+1],c[i+1],c[i]])
                emit(B[i+1],B[i],b[i],b[i+1],[(x,v),(x,u),(y,u),(y,v)],[col]*4)
            h=.444/span
            emit(T[-1],B[-1],b[-1],t[-1],[(x,0),(x,h),(y,h),(y,0)],[C[-1],col,col,c[-1]])
            emit(B[0],T[0],t[0],b[0],[(x,h),(x,0),(y,0),(y,h)],[col,C[0],c[0],col])
        prev=t,b,c

def fittings(strip,r,w,inset,settings,openings):
    details=[]
    if settings.get('drainage'):
        for sign in (-1,1):
            # Leave branch mouths flush. Dedicated channels sit below the pavers.
            intervals=[];p=0.
            for side,lo,hi in sorted(openings,key=lambda o:o[1]):
                if side!=sign:continue
                if lo-p>.1:intervals.append((p,lo))
                p=hi
            if r.length-p>.1:intervals.append((p,r.length))
            for start,end in intervals:
                mid=sign*(w-inset+.179)
                strip('Gutter',(128,125,113),mid-.153,mid+.153,.032,-.04,start,end,4)
                count=max(1,round((end-start)/2.6))
                for i in range(count):
                    a=start+i*(end-start)/count
                    b=start+(i+1)*(end-start)/count
                    if b-a<1.04:continue
                    metal=(i%6==2 or count<=2 and not i)
                    if metal:
                        for j in range(9):
                            u=a+(j+.5)*(b-a)/9
                            strip('Drain',(76,78,73),mid-.146,mid+.146,.054,.028,u-.045,u+.045,2.2)
                        details.append(dict(kind='inlet',side=sign,station=(a+b)*.5))
                    else:strip('KerbPan',(154,145,122),mid-.143,mid+.143,.042,.024,a+.025,b-.025,4.)
    if settings.get('tactile'):
        for side,lo,hi in openings:
            if hi-lo<1.2:continue
            mid=side*(w-inset-.51)
            strip('Tactile',(211,161,62),mid-.4,mid+.4,.078,.044,lo+.10,hi-.10,4)
            for j in range(1,int((hi-lo)/.32)):
                p=lo+.32*j
                if p+.065>=hi-.10:continue
                for offset in (-.24,0,.24):
                    strip('Tactile',(236,181,77),mid+offset-.061,mid+offset+.061,.103,.076,p-.062,p+.062,4)
            details.append(dict(kind='crossing',side=side,station=(lo+hi)*.5))
    return details

