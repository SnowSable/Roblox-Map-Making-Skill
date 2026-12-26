"""Independent camera exercises for time, proportion, and relative skyline scale."""
from pathlib import Path
import json,math,sys
from environment_sites import view
import tower,fabricate,ranges

def make(root):
    for label,diameter,time in [('standard',8,'10:10'),('compact',6,'10:10'),('large',9.6,'10:10'),
                               ('half',8,'06:30'),('quarter',8,'03:15'),('noon',8,'12:00'),
                               ('summit',8,'10:10'),('shelf',8,'10:10')]:
        obj=tower.build('Civic',0,0,dict(diameter=diameter,time=time))
        kit=fabricate.mesh(obj,dict(props='high'))
        views=[view('Read',[0,9,-49],[0,19,0],57)]
        if label=='standard':
            for i in range(8):
                a=i*math.pi/4
                views.append(view('Orbit'+str(i*45),[-68*math.sin(a),21,-68*math.cos(a)],[0,21,0],68))
            views.append(view('Soffit',[8,6,-12],[5,31,-6],68))
        if label in ('summit','shelf'):
            top=label=='summit'
            boundary=dict(landform='plateau',bearing=0 if top else 24,radius=115,riseScale=.54 if top else 1.95,seed=12)
            ranges.make(kit,boundary,'medium')
            # The same tower and eye above the approach, either above or below the shelf.
            depth=26 if top else 2
            kit.box('Bench',(132,89,63),(0,-depth/2,0),(44,depth,48))
            kit.box('Path',(202,169,117),(0,-depth-.5,-28),(108,1,164))
            if top:
                for j in range(13):
                    kit.box('Ledge',(157,111,73),(0,-depth+j*2+1,-49+2*j),(12,2,2))
            views=[view('Read',[27,6-depth,-106],[0,12,0],60)]
        f=root/label/'Build'/'pass_00'
        f.mkdir(exist_ok=True,parents=True)
        (f/'World.glb').write_bytes(kit.glb())
        (f/'manifest.json').write_text(json.dumps(dict(views=views,lighting={},section=obj['section'])),'utf8')

if __name__=='__main__':make(Path(sys.argv[1]))
