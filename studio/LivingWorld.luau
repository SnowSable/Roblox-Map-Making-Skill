-- Client companion. Imports are static at the map origin. Clips map approved names to numeric asset IDs.
local Run = game:GetService("RunService")
local Players = game:GetService("Players")
local function vec(t) return Vector3.new(table.unpack(t)) end

return function(world,data,clips,farModel)
    assert(Run:IsClient(),"Use a LocalScript")
    local cfg = assert(data.life)
    clips = clips or {}
    local pool = Instance.new("Folder")
    pool.Name = "MapAmbience"
    pool.Parent = world
    local connections, saved, index, motion, fades = {}, {}, {}, {}, {}
    local function connect(signal, handler)
        table.insert(connections,signal:Connect(handler))
    end
    local response = {root=0,trunk=.12,branch=.45,tip=1,cloth=.75,tie=0}
    local wanted = {}
    for _,list in ipairs({cfg.motion,cfg.lod,cfg.zones}) do
        for _,v in ipairs(list) do wanted[v.id] = true end
    end
    local function register(p)
        if not p:IsA("BasePart") then return end
        local far = farModel and p:IsDescendantOf(farModel)
        local id = p.Name:match("^(.-)__")
        if far and id then id = id:gsub("^LOD_","") end
        if not id or not wanted[id] then return end
        local key = if far then "LOD_"..id else id
        index[key] = index[key] or {}
        saved[p] = {opacity=p.LocalTransparencyModifier, cf=p.CFrame, key=key}
        index[key][p]=true
        if far then p.LocalTransparencyModifier=1 end
    end
    local function forget(p)
        if not saved[p] then return end
        p.LocalTransparencyModifier=saved[p].opacity
        if motion[saved[p].key] then p.CFrame=saved[p].cf end
        index[saved[p].key][p]=nil
        saved[p]=nil
    end
    local function watch(root)
        for _,p in ipairs(root:GetDescendants()) do register(p) end
        connect(root.DescendantAdded,register)
        connect(root.DescendantRemoving,forget)
    end
    watch(world)
    if farModel and not farModel:IsDescendantOf(world) then watch(farModel) end
    local function show(key,enabled)
        for p in pairs(index[key] or {}) do
            p.LocalTransparencyModifier=if enabled then saved[p].opacity else 1
        end
    end
    local function holder()
        local p=Instance.new("Part")
        p.Name="LocalEffect"
        p.Size=Vector3.one*.1
        p.Anchored=true
        p.CanCollide=false
        p.CanQuery=false
        p.CanTouch=false
        p.CastShadow=false
        p.Transparency=1
        p.Parent=pool
        return p
    end
    local function clip(name)
        local value=clips[name]
        if value and tostring(value):match("^%d+$") then return "rbxassetid://"..tostring(value) end
        return nil
    end
    local audio,fx={},{}
    for i=1,math.min(cfg.audioCap,#cfg.audio) do
        local s=Instance.new("Sound")
        s.Looped=true
        s.Volume=0
        local verb=Instance.new("ReverbSoundEffect")
        verb.Enabled=false
        verb.Parent=s
        s.Parent=holder()
        table.insert(audio,{sound=s,verb=verb})
    end
    for i=1,math.min(cfg.fxCap,#cfg.ambient) do
        local e=Instance.new("ParticleEmitter")
        e.Enabled=false
        e.Parent=holder()
        table.insert(fx,{emitter=e})
    end
    local step=Instance.new("Sound")
    step.Volume=.25
    step.Parent=pool
    local elapsed,refresh,stride=0,1,0
    local function nearby(list,eye)
        local hits={}
        for _,v in ipairs(list) do
            local distance=(eye-vec(v.at)).Magnitude
            if distance<(v.radius or 85) then table.insert(hits,{dist=distance,source=v}) end
        end
        table.sort(hits,function(a,b) return a.dist<b.dist end)
        return hits
    end
    connect(Run.Heartbeat,function(dt)
        local axis = Vector3.new(cfg.wind[3],0,-cfg.wind[1])
        elapsed+=dt
        refresh+=dt
        local camera=workspace.CurrentCamera
        if elapsed<cfg.interval or not camera then return end
        local tickTime=elapsed
        elapsed=0
        local eye=camera.CFrame.Position
        local char=Players.LocalPlayer.Character
        local hum=char and char:FindFirstChildOfClass("Humanoid")
        if hum and hum.MoveDirection.Magnitude>.1 and hum.FloorMaterial~=Enum.Material.Air then
            stride+=tickTime*hum.WalkSpeed
            local sound=clip(cfg.steps[hum.FloorMaterial.Name])
            if stride>4.4 and sound then
                step.SoundId=sound
                step:Play()
                stride=0
            end
        end
        if refresh>.33 then
            refresh=0
            for _,v in ipairs(cfg.lod) do
                local d=(eye-vec(v.at)).Magnitude
                local farKey="LOD_"..v.id
                local far=d>v.distance+(if fades[v.id] then -3 else 3) and (v.hideOnly or next(index[farKey] or {})~=nil)
                fades[v.id]=far
                show(v.id,not far)
                show(farKey,far==true)
            end
            for _,v in ipairs(cfg.zones) do
                show(v.id,(eye-vec(v.at)).Magnitude<v.radius)
            end
            local sources=nearby(cfg.audio,eye)
            for i,slot in ipairs(audio) do
                local row=sources[i] and sources[i].source
                local s=slot.sound
                local url=row and clip(row.clip)
                if not url then s:Stop() slot.row=nil
                elseif slot.row~=row then
                    slot.row=row
                    s:Stop()
                    s.Parent.Position=vec(row.at)
                    s.SoundId=url
                    s.Volume=math.clamp(row.volume or .28,0,1)
                    s.RollOffMaxDistance=row.radius or 85
                    s.RollOffMinDistance=math.min(6,s.RollOffMaxDistance*.4)
                    slot.verb.Enabled=row.reverb==true
                    s:Play()
                end
            end
            local particles=nearby(cfg.ambient,eye)
            for i,slot in ipairs(fx) do
                local v=particles[i] and particles[i].source
                local e=slot.emitter
                if slot.row~=v then
                    slot.row=v
                    e.Enabled=false
                    e:Clear()
                    if v then
                        e.Parent.Position=vec(v.at)
                        local t=v.kind
                        local mist=t=="steam" or t=="smoke" or t=="spray"
                        local drop=t=="rain" or t=="snow" or t=="leaf" or t=="petal" or t=="fall"
                        e.Texture=clip(v.texture) or (if mist then "rbxasset://textures/particles/smoke_main.dds" else "rbxasset://textures/particles/sparkles_main.dds")
                        e.Color=ColorSequence.new(if t=="petal" then Color3.fromRGB(255,157,183) elseif t=="leaf" then Color3.fromRGB(142,167,80) elseif t=="firefly" then Color3.fromRGB(255,215,100) else Color3.fromRGB(212,226,236))
                        e.LightEmission=if t=="firefly" then 1 else .14
                        e.Rate=math.clamp(v.rate or 6,1,if cfg.fxCap>6 then 22 else 9)
                        e.Lifetime=NumberRange.new(1.4,3.1)
                        e.Speed=NumberRange.new(1,if t=="spray" then 6 else 3)
                        e.SpreadAngle=Vector2.new(50,50)
                        e.Size=if mist then NumberSequence.new(.33,2.5) else NumberSequence.new(.18,.04)
                        e.Transparency=NumberSequence.new(if mist then .7 else .17,1)
                        e.Acceleration=vec(cfg.wind)*.37+Vector3.new(0,if drop then -8 elseif t=="spray" then -6 else .2,0)
                        e.Enabled=true
                    end
                end
            end
        end
        for _,v in ipairs(cfg.motion) do
            local pivot=vec(v.pivot)
            local enabled=not fades[v.id] and (pivot-eye).Magnitude<90 and cfg.fxCap>0
            if enabled or motion[v.id] then
                local weight=response[v.kind] or 1
                local phase=workspace:GetServerTimeNow()*1.48+(cfg.gustPhase or 0)
                local rot=math.rad(v.degrees or 1)*weight*(.56+.44*math.sin(phase))*math.min(1,axis.Magnitude)
                local hinge=if v.tieAxis then vec(v.tieAxis) else axis
                if v.tieAxis and hinge:Dot(axis)<0 then rot=-rot end
                local cf=if enabled and axis.Magnitude>.01 and hinge.Magnitude>.01 then CFrame.new(pivot)*CFrame.fromAxisAngle(hinge.Unit,rot)*CFrame.new(-pivot) else CFrame.identity
                for p in pairs(index[v.id] or {}) do
                    if p.Anchored and not p.CanCollide then p.CFrame=cf*saved[p].cf end
                end
                motion[v.id]=enabled
            end
        end
    end)
    local function stop()
        for _,c in ipairs(connections) do c:Disconnect() end
        for p,v in pairs(saved) do
            if p.Parent then
                p.LocalTransparencyModifier=v.opacity
                if motion[v.key] then p.CFrame=v.cf end
            end
        end
        pool:Destroy()
    end
    connect(world.Destroying,stop)
    return stop
end

