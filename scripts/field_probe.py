"""Print an isolated Studio edit-mode check from workshop JSON, without installing scripts."""
import json,sys
from pathlib import Path
def probe(folder):
    load=lambda name:json.loads((folder/name).read_bytes())
    boxes=load('collision.json')
    data=[]
    for route in load('alignment.json'):
        road=[[*p['center'],*p['size'],*sum([list(row) for row in zip(*p['axes'])],[])] for p in boxes
              if p['owner']==route['owner'] and p['role']=='Road' and p.get('deck',route['mesh'])==route['mesh']]
        if not road:raise ValueError("No collision")
        data.append([road,[v[1:] for v in route['rows']],route['owner']])
    if not data:raise ValueError("No alignment")
    def compact(v):return [compact(x) for x in v] if isinstance(v,list) else v if isinstance(v,str) else round(v,6)
    packed=json.dumps(compact(data),separators=(',',':'))
    return """local http=game:GetService('HttpService')
local cases=http:JSONDecode([=["""+packed+"""]=])
local results={tests=0,misses=0,worst=0,high=0,failures={}}
for _,case in ipairs(cases) do
    local world=Instance.new("WorldModel")
    for _,b in ipairs(case[1]) do
        local part=Instance.new("Part")
        part.Anchored=true
        part.Size=Vector3.new(b[4],b[5],b[6])
        part.CFrame=CFrame.new(b[1],b[2],b[3],table.unpack(b,7,15))
        part.Parent=world
    end
    world.Parent=game:GetService("ServerStorage")
    local ok,err=pcall(function()
    for i=2,#case[2] do
        for _,alpha in ipairs({.02,.25,.5,.75,.98}) do
            local function at(j)
                local row=case[2]
                return Vector3.new(table.unpack(row[i-1][j])):Lerp(Vector3.new(table.unpack(row[i][j])),alpha)
            end
            for j=1,3 do
                local p=at(j):Lerp(at(2),.02)
                local h=world:Raycast(p+Vector3.new(0,.75,0),Vector3.new(0,-1.5,0))
                results.tests+=1
                if not h then
                    results.misses+=1
                    table.insert(results.failures,{owner=case[3],segment=i-1,t=alpha,track=j,reason="miss"})
                else
                    local delta=math.abs(h.Position.Y-p.Y-.024)
                    results.worst=math.max(results.worst,delta)
                    if delta>.11 then
                        results.high+=1
                        table.insert(results.failures,{owner=case[3],segment=i-1,t=alpha,track=j,delta=delta})
                    end
                end
            end
        end
    end
    end)
    world:Destroy()
    assert(ok,err)
end
return http:JSONEncode(results)"""
if __name__=='__main__':print(probe(Path(sys.argv[1])))

