-- Optional server module. Call once after WorldSetup on an origin-aligned import.
local RunService = game:GetService("RunService")
local function vec(t)
    return Vector3.new(t[1], t[2], t[3])
end

local function transform(m, t)
    local pivot = CFrame.new(vec(m.pivot))
    if m.mode == "slide" then
        return CFrame.new(-m.side * m.travel * t, 0, 0)
    elseif m.mode == "lift" then
        return CFrame.new(0, (m.opening[2] + 0.13) * t, 0)
    elseif m.mode == "roll" then
        return CFrame.new(0, (m.opening[2] + 0.25 + m.index * 0.045 - m.center[2]) * t, 0)
    elseif m.mode == "fold" then
        local a = math.rad(88 * t)
        local x = m.center[1]
        local w = m.opening[1]
        local nextCenter = Vector3.new(-w/2 + (x+w/2)*math.cos(a), m.center[2], m.center[3]-w/4*math.sin(a))
        return CFrame.new(nextCenter) * CFrame.Angles(0, a*m.side, 0) * CFrame.new(-vec(m.center))
    end
    return pivot * CFrame.Angles(0, math.rad(m.side * m.angle * t), 0) * pivot:Inverse()
end

return function(world, data, authorize, onState)
    assert(RunService:IsServer(), "Doors require server authority")
    local folder = assert(world:FindFirstChild("MapCollision"), "Run WorldSetup first")
    local sets, connections, anchors = {}, {}, {}
    local live = true
    local parts = world:GetDescendants()
    for _, m in ipairs(data.doors or {}) do
        local proxy = assert(folder:FindFirstChild(m.proxy), "Missing collision " .. m.proxy)
        local frame = CFrame.new(vec(m.base)) * CFrame.Angles(0, math.rad(m.yaw), 0)
        local leaf = {m=m, proxy=proxy, origin=frame, rest={[proxy]=proxy.CFrame}}
        local count = 0
        for _, p in ipairs(parts) do
            if p:IsA("BasePart") and p.Name:sub(1,#m.node) == m.node then
                leaf.rest[p] = p.CFrame
                count += 1
            end
        end
        assert(count > 0, "Preserve GLB part prefix " .. m.node)
        sets[m.id] = sets[m.id] or {leaves={}, t=0, busy=false, revision=0}
        table.insert(sets[m.id].leaves, leaf)
    end

    local function apply(group, t, check)
        local offsets = {}
        for _, a in ipairs(group.leaves) do
            local move = transform(a.m, t)
            local delta = a.origin * (CFrame.new(move.Position*a.m.scale) * move.Rotation) * a.origin:Inverse()
            offsets[a] = delta
            if check then
                local cf = delta * a.rest[a.proxy]
                for _, part in ipairs(workspace:GetPartBoundsInBox(cf, a.proxy.Size + Vector3.new(.06,.02,.06))) do
                    local model = part:FindFirstAncestorOfClass("Model")
                    if model and model:FindFirstChildOfClass("Humanoid") then return false end
                end
            end
        end
        for a, delta in pairs(offsets) do
            for p, rest in pairs(a.rest) do
                if p.Parent then p.CFrame = delta * rest end
            end
        end
        group.t = t
        return true
    end

    for id, group in pairs(sets) do
        local first = group.leaves[1]
        local m = first.m
        local anchor = Instance.new("Part")
        anchor.Name = id .. "_Interaction"
        anchor.Anchored = true
        anchor.CanCollide, anchor.CanTouch, anchor.CanQuery = false, false, false
        anchor.Size = Vector3.one * .1
        anchor.CastShadow = false
        anchor.Transparency = 1
        anchor.CFrame = first.origin * CFrame.new(0, math.min(4, m.opening[2]*.45)*m.scale, 0)
        anchor.Parent = folder
        table.insert(anchors, anchor)
        local prompt = Instance.new("ProximityPrompt")
        prompt.ActionText = "Open"
        prompt.ObjectText = id
        prompt.MaxActivationDistance = 8
        prompt.RequiresLineOfSight = false
        prompt.Parent = anchor
        local function move(target)
            if not live or group.busy or not anchor.Parent then return end
            group.busy = true
            group.revision += 1
            local revision = group.revision
            prompt.Enabled = false
            local start = group.t
            local elapsed = 0
            local seconds = math.max(.1,m.seconds*math.abs(target-start))
            local blocked = false
            while live and elapsed < seconds and anchor.Parent do
                elapsed += RunService.Heartbeat:Wait()
                if not live then return end
                local u = math.min(1,elapsed/seconds)
                local value = start+(target-start)*u*u*(3-2*u)
                local steps = math.max(1, math.ceil(math.abs(value-group.t)*m.opening[1]*m.scale*6))
                local last = group.t
                for i=1,steps do
                    if not apply(group,last+(value-last)*i/steps,true) then blocked = true break end
                end
                if blocked then break end
            end
            if not live then return end
            group.busy = false
            group.next = if blocked then 1-target else target
            prompt.ActionText = if group.next == 1 then "Close" else "Open"
            prompt.Enabled = true
            if onState then task.spawn(onState,id,group.t,blocked,anchor) end
            if not blocked and target == 1 and m.autoClose > 0 then
                task.delay(m.autoClose,function()
                    if live and group.revision==revision then move(0) end
                end)
            end
        end
        table.insert(connections,prompt.Triggered:Connect(function(player)
            if group.busy or not live then return end
            if m.team ~= "" and (not player.Team or player.Team.Name~=m.team) then return end
            local revision = group.revision
            if authorize then
                if authorize(player,id,m) ~= true then return end
            elseif m.locked or m.key ~= "" then return end
            local character = player.Character
            local root = character and character:FindFirstChild("HumanoidRootPart")
            local human = character and character:FindFirstChildOfClass("Humanoid")
            if not root or not human or human.Health<=0 or (root.Position-anchor.Position).Magnitude>8 then return end
            if group.revision==revision then move(if group.next==1 then 0 else 1) end
        end))
    end
    return function()
        live = false
        for _, link in ipairs(connections) do link:Disconnect() end
        for _, anchor in ipairs(anchors) do anchor:Destroy() end
        for _, group in pairs(sets) do apply(group,0,false) end
    end
end
