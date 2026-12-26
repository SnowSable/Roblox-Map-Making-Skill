-- Client. assetRoot holds pre-imported, pivot-correct templates named by loadout asset path.
-- Call before revealing the region. Never expose an unverified or partial far set.
local Run = game:GetService("RunService")
return function(world, loadout, assetRoot, maxSwaps)
    assert(Run:IsClient() and loadout.allTiersVerified)
    local folder = Instance.new("Folder")
    folder.Name = "ResidentGrass"
    local states = {}
    local function prepare(cell, tier)
        local group = Instance.new("Folder")
        group.Name = tier
        local items = cell.levels[tier]
        if not items or #items == 0 then group:Destroy() return end
        for _,item in ipairs(items) do
            local source = assetRoot:FindFirstChild(item.asset)
            if not source or not item.verified or not source.Archivable or not source:IsA("PVInstance")
                or source:GetAttribute("VerifiedTriangles") ~= item.triangles then
                group:Destroy()
                return
            end
            local copy = source:Clone()
            local parts = copy:GetDescendants()
            table.insert(parts,copy)
            local found = false
            for _,p in ipairs(parts) do
                if p:IsA("LuaSourceContainer") then copy:Destroy() group:Destroy() return end
                if p:IsA("BasePart") then
                    found = true
                    p.Anchored = true
                    p.CanCollide, p.CanQuery, p.CanTouch = false,false,false
                end
            end
            if not found then copy:Destroy() group:Destroy() return end
            copy:PivotTo(CFrame.new(table.unpack(item.base))*copy:GetPivot().Rotation)
            copy.Parent = group
        end
        return group
    end
    for key,cell in pairs(loadout.cells) do
        local far = prepare(cell,"far")
        if not far then folder:Destroy() return nil,"Far set incomplete for "..key end
        local slot = Instance.new("Folder")
        slot.Name,slot.Parent = key,folder
        far.Parent = slot
        table.insert(states,{slot=slot,cell=cell,far=far,current=far,tier="far",nextTry=0})
    end
    folder.Parent = world
    local cursor = 0
    local connection = Run.Heartbeat:Connect(function()
        local cam = workspace.CurrentCamera
        if not cam then return end
        local limit = math.clamp(maxSwaps or 3,1,16)
        for _=1,#states do
            cursor = cursor % #states + 1
            local s = states[cursor]
            local delta = (Vector3.new(table.unpack(s.cell.center))-cam.CFrame.Position):Abs()
            local d = Vector3.new(math.max(0,delta.X-16),delta.Y,math.max(0,delta.Z-16)).Magnitude
            local px = math.min(.101,.145*s.cell.rise)*771/math.max(1,d)
            if delta.Y < 2.5 then px *= 1.35 end
            local want = if px > (if s.tier=="near" then 6.8 else 9.2) then "near"
                elseif px >= (if s.tier=="far" then 2.3 else 1.7) then "mid" else "far"
            -- No yielding between admission and retirement. Retry only the latest request.
            if s.want ~= want then s.want,s.nextTry = want,0 end
            if want~=s.tier and time()>=s.nextTry then
                local nextGroup = if want=="far" then s.far else prepare(s.cell,want)
                if nextGroup then
                    nextGroup.Parent=s.slot
                    if s.current==s.far then s.far.Parent=nil else s.current:Destroy() end
                    s.current,s.tier=nextGroup,want
                else
                    s.nextTry=time()+.2
                end
                limit-=1
                if limit==0 then break end
            end
        end
    end)
    local shutdown
    local function stop()
        connection:Disconnect()
        if shutdown then shutdown:Disconnect() end
        for _,s in ipairs(states) do if not s.far.Parent then s.far:Destroy() end end
        folder:Destroy()
    end
    shutdown=world.Destroying:Connect(stop)
    return stop
end

