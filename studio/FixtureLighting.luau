-- Client-side pool for local fixture lights. Reserve space for the permanent room lights.
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
return function(world,data)
    assert(RunService:IsClient(), "Start FixtureLighting from a LocalScript")
    local fixed=0
    for _,row in ipairs(data.lighting.localLights or {}) do
        if not row.owner then fixed+=1 end
    end
    local slots={}
    local count=math.min(#(data.fixtures or {}),math.max(0,data.limits.lights-fixed))
    for i=1,count do
        local anchor=Instance.new("Part")
        anchor.Anchored=true
        anchor.CanCollide=false
        anchor.CanQuery=false
        anchor.CanTouch=false
        anchor.CastShadow=false
        anchor.Transparency=1
        anchor.Size=Vector3.one*.1
        anchor.Name="FixturePool"..i
        local light=Instance.new("PointLight")
        light.Enabled=false
        light.Parent=anchor
        anchor.Parent=world
        slots[i]=light
    end
    local elapsed,sortTime=0,1
    local list={}
    local link=RunService.Heartbeat:Connect(function(dt)
        elapsed+=dt
        sortTime+=dt
        if elapsed < .08 or not workspace.CurrentCamera then return end
        elapsed=0
        local night=Lighting.ClockTime>=18 or Lighting.ClockTime<6
        if sortTime>=.36 then
            table.clear(list)
            sortTime=0
            local eye=workspace.CurrentCamera.CFrame.Position
            for i,v in ipairs(data.fixtures or {}) do
                local p=Vector3.new(table.unpack(v.at))
                local d=(eye-p).Magnitude
                if d<130+v.range and (night or not v.nightOnly) then
                    table.insert(list,{light=v,pos=p,rank=d/math.max(.1,v.priority or 1),index=i})
                end
            end
            table.sort(list,function(a,b) return a.rank<b.rank end)
        end
        for i,light in ipairs(slots) do
            local row=list[i]
            light.Enabled=row~=nil
            if row then
                local cfg=row.light
                light.Parent.Position=row.pos
                light.Color=Color3.new(table.unpack(cfg.color))
                light.Shadows=i<=2 and cfg.shadows==true
                light.Range=cfg.range
                local flicker=if cfg.flicker then 1+.095*math.noise(row.index,time()*4) else 1
                light.Brightness=cfg.brightness*flicker*(if night then 1 else .64)
            end
        end
    end)
    return function()
        link:Disconnect()
        for _,light in ipairs(slots) do light.Parent:Destroy() end
    end
end
