"""Generate a disposable Studio edit-mode floor test. No world changes or asset requests."""
import sys,json,math
from pathlib import Path
template="local d=game:GetService(\"HttpService\"):JSONDecode([=[PROBE_DATA]=])\nlocal w=Instance.new(\"WorldModel\")\nlocal tested,hits,miss=0,0,0\nfor _,p in ipairs(d[1]) do\n local item=Instance.new(\"Part\")\n item.Size=Vector3.new(p[5],p[6],p[7])\n item.CFrame=CFrame.new(p[2],p[3],p[4],table.unpack(p,8,16))\n item.Anchored=true\n item.Name=p[1]\n item.Parent=w\nend\nfor _,r in ipairs(d[2]) do\n local a,b=Vector3.new(r[1],r[2],r[3]),Vector3.new(r[4],r[5],r[6])\n local n=math.max(1,math.ceil((b-a).Magnitude*2))\n for j=0,n do\n  local pos=a:Lerp(b,j/n)\n  local found=false\n  for _,p in ipairs(w:GetChildren()) do\n   local o=p.CFrame:PointToObjectSpace(pos+Vector3.new(0,.55,0))\n   local dir=p.CFrame:VectorToObjectSpace(Vector3.new(0,-1,0))\n   local lo,hi=0,1.15\n   for _,axis in ipairs({\"X\",\"Y\",\"Z\"}) do\n    local h=p.Size[axis]/2\n    if math.abs(dir[axis])<1e-7 then\n      if math.abs(o[axis])>h+.0001 then lo=2 end\n    else\n     local v1,v2=(-h-o[axis])/dir[axis],(h-o[axis])/dir[axis]\n     lo=math.max(lo,math.min(v1,v2))\n     hi=math.min(hi,math.max(v1,v2))\n    end\n   end\n   if lo<=hi then found=true break end\n  end\n  tested+=1\n  if found then hits+=1 else miss+=1 end\n end\nend\nlocal count=#w:GetChildren()\nw:Destroy()\nreturn game:GetService(\"HttpService\"):JSONEncode({boxes=count,probes=tested,ground=hits,misses=miss})\n"
def script(path):
    parts,routes=json.loads(path.read_bytes())
    if not routes:raise ValueError('Add walkProbes or a walkable route before testing')
    for p in parts:
        if not isinstance(p[0],str) or len(p)!=16 or not all(math.isfinite(v) for v in p[1:]):raise ValueError('invalid proxy')
    for r in routes:
        if len(r)!=6 or not all(math.isfinite(v) for v in r):raise ValueError('invalid path')
    payload=json.dumps([parts,routes],separators=(',',':'))
    if ']=]' in payload:raise ValueError('invalid label')
    return template.replace('PROBE_DATA',payload)
if __name__=='__main__':print(script(Path(sys.argv[1])))

