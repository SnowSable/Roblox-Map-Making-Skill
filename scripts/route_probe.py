"""Generate disposable ray tests for an empty local Studio edit place. No publishing."""
import sys,json
from pathlib import Path
def generate(folder,owner):
    tracks=next(a for a in json.loads((folder/'alignment.json').read_bytes()) if a['owner']==owner)
    proxies=json.loads((folder/'probe.json').read_bytes())[0]
    boxes=[p[1:] for p in proxies if p[0] in [owner+'/Road',owner+'/WetRoad']]
    if not boxes:raise ValueError('Missing collision')
    def trim(x):return [trim(v) for v in x] if isinstance(x,list) else round(x,6)
    data=json.dumps(trim([boxes,[r[1:] for r in tracks['rows']]]),allow_nan=False,separators=(',',':'))
    return """local d=game:GetService("HttpService"):JSONDecode([=[DATA]=])
assert(game.PlaceId==0 and not game:GetService("RunService"):IsRunning(),"Use disposable local edit place")
local root=Instance.new("Folder")
root.Name="TemporaryRouteCheck"
local ok,result=pcall(function()
 local filter=RaycastParams.new()
 filter.FilterType=Enum.RaycastFilterType.Include
 filter.FilterDescendantsInstances={root}
 local parts={}
 for _,p in ipairs(d[1]) do
  local item=Instance.new("Part")
  item.Anchored=true
  item.Size=Vector3.new(p[4],p[5],p[6])
  item.CFrame=CFrame.new(p[1],p[2],p[3],table.unpack(p,7,15))
  item.Parent=root
  table.insert(parts,item)
 end
 root.Parent=workspace
 local hits,miss,maxErr=0,0,0
 for pass=1,2 do
  if pass==2 then
   for i=1,math.floor(#parts/2) do parts[i].Parent=nil end
   for i=1,math.floor(#parts/2) do parts[i].Parent=root end
  end
  for j=1,#d[2]-1 do
   local i=if pass==1 then j else #d[2]-j
   local a,b=d[2][i],d[2][i+1]
   local function point(row,k)
    local mid=Vector3.new(table.unpack(row[2]))
    local delta=Vector3.new(table.unpack(row[k]))-mid
    return if k==2 then mid else mid+delta.Unit*(delta.Magnitude-.05)
   end
   for k=1,3 do
    for t=0,4 do
     local p=point(a,k):Lerp(point(b,k),if pass==1 then t/4 else 1-t/4)
     local hit=workspace:Raycast(p+Vector3.new(0,.6,0),Vector3.new(0,-1.2,0),filter)
     if hit then
      hits+=1
      maxErr=math.max(maxErr,math.abs(hit.Position.Y-p.Y-.024))
     else miss+=1 end
    end
   end
  end
 end
 return {parts=#parts,hits=hits,miss=miss,maxDeviation=maxErr}
end)
root:Destroy()
assert(ok,tostring(result))
return game:GetService("HttpService"):JSONEncode(result)""".replace("DATA",data)
if __name__=='__main__':print(generate(Path(sys.argv[1]),sys.argv[2]))

