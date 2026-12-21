-- Own one environment per client. Call the returned function before changing maps.
-- Provide local reviewed image IDs, in Ft/Bk/Lf/Rt/Up/Dn order by name.
local Lighting = game:GetService("Lighting")
local RunService = game:GetService("RunService")
local active
return function(owner, data, ids, reduced)
	local c = assert(data.lighting.galaxy, "Missing galaxy brief")
	ids = ids or c.ids or {}
	local sky = Instance.new("Sky")
	sky.Name = "KyronixGalaxy"
	sky.CelestialBodiesShown = false
	sky.StarCount = 0
	local ready = true
	for _, face in ipairs({ "Ft", "Bk", "Lf", "Rt", "Up", "Dn" }) do
		local id = tostring(ids[face])
		if not string.match(id, "^[1-9]%d*$") then
			ready = false
			break
		end
		sky["Skybox" .. face] = "rbxassetid://" .. id
	end
	if not ready then
		sky:Destroy()
		warn("Galaxy sky unchanged. Import the six Galaxy/*.png files and supply matching image IDs.")
	end
	if active then
		active()
	end
	local owned, saved, connections = {}, {}, {}
	local function replace(obj, key, value)
		local old = obj[key]
		obj[key] = value
		local applied = obj[key]
		table.insert(saved, function()
			if obj[key] == applied then
				obj[key] = old
			end
		end)
	end
	local function add(obj, parent)
		table.insert(owned, obj)
		obj.Parent = parent
		return obj
	end
	local done = false
	local function restore()
		if done then
			return
		end
		done = true
		for _, link in ipairs(connections) do
			link:Disconnect()
		end
		for _, obj in ipairs(owned) do
			obj:Destroy()
		end
		for i = #saved, 1, -1 do
			pcall(saved[i])
		end
		active = nil
	end
	active = restore
	table.insert(connections, owner.Destroying:Connect(restore))
	if ready then
		for _, prev in ipairs(Lighting:GetChildren()) do
			if prev:IsA("Sky") then
				replace(prev, "Parent", nil)
			end
		end
		add(sky, Lighting)
		local layer = workspace.Terrain:FindFirstChildOfClass("Clouds")
		if layer then
			replace(layer, "Enabled", false)
		end
	end
	if c.scope == "sky" then
		return restore, ready
	end
	local ambient = Color3.new(table.unpack(c.ambient))
	replace(Lighting, "Ambient", ambient:Lerp(Color3.new(), 0.43))
	replace(Lighting, "OutdoorAmbient", ambient)
	replace(Lighting, "ClockTime", 19.4)
	replace(Lighting, "Brightness", data.lighting.sun)
	replace(Lighting, "ExposureCompensation", data.lighting.exposure or 0)
	replace(Lighting, "ColorShift_Top", Color3.new(table.unpack(c.tint)):Lerp(Color3.new(), 0.56))
	local fog = Lighting:FindFirstChildOfClass("Atmosphere") or add(Instance.new("Atmosphere"), Lighting)
	replace(fog, "Density", 0.09)
	replace(fog, "Glare", 0)
	replace(fog, "Haze", 0.18)
	replace(fog, "Color", ambient)
	if reduced then
		return restore, ready
	end
	local bloom = Lighting:FindFirstChildOfClass("BloomEffect") or add(Instance.new("BloomEffect"), Lighting)
	replace(bloom, "Intensity", c.bloom)
	replace(bloom, "Size", 21)
	replace(bloom, "Threshold", 1.08)
	local orbit = {}
	for _, fx in ipairs(c.effects or {}) do
		local name = fx.name
		local p = Instance.new("Part")
		p.Name = "Galaxy_" .. name
		p.Anchored = true
		p.CanCollide, p.CanTouch, p.CanQuery, p.CastShadow = false, false, false, false
		p.Transparency = 1
		p.Size = if name == "dust"
			then Vector3.new(56, 12, 56)
			elseif name == "mist" or name == "aurora" then Vector3.new(38, 3, 10)
			else Vector3.new(0.3, 0.3, 0.3)
		p.Position = Vector3.new(table.unpack(fx.at))
		add(p, owner)
		local e = Instance.new("ParticleEmitter")
		e.Color = ColorSequence.new(Color3.fromRGB(table.unpack(fx.color)))
		e.Rate = fx.rate
		e.Lifetime = NumberRange.new(fx.life * 0.65, fx.life)
		e.Size = NumberSequence.new(fx.size, fx.size * 0.16)
		e.LightEmission = if name == "fragment" then 0 else 0.83
		e.LightInfluence = 0
		e.Speed = NumberRange.new(fx.speed * 0.8, fx.speed)
		e.SpreadAngle = Vector2.new(fx.spread, fx.spread)
		e.Acceleration = Vector3.new(0, fx.gravity, 0)
		local soft = name == "mist" or name == "aurora"
		e.Texture = if soft
			then "rbxasset://textures/particles/smoke_main.dds"
			else "rbxasset://textures/particles/sparkles_main.dds"
		if c.sprites and c.sprites[name] then
			e.Texture = "rbxassetid://" .. c.sprites[name]
		end
		e.Transparency = NumberSequence.new({
			NumberSequenceKeypoint.new(0, 1),
			NumberSequenceKeypoint.new(0.16, if soft then 0.86 else 0.08),
			NumberSequenceKeypoint.new(1, 1),
		})
		if name == "shootingStar" or name == "meteor" or name == "waterfall" or name == "lightning" then
			e.EmissionDirection = if name == "shootingStar" then Enum.NormalId.Right else Enum.NormalId.Bottom
			e.Orientation = Enum.ParticleOrientation.VelocityParallel
			e.Squash = NumberSequence.new(-0.8)
		elseif name == "vortex" or name == "portal" then
			table.insert(orbit, { p, p.Position, name == "portal" })
		end
		e.Parent = p
	end
	local moving = {}
	if c.motion and owner.Parent and RunService:IsRunning() and RunService:IsClient() then
		for _, part in ipairs(owner.Parent:GetDescendants()) do
			local id = part.Name:match("^(.-)__")
			local track = id and c.motion[id]
			if track and part:IsA("BasePart") and part.Anchored and not part.CanCollide then
				local home = part.CFrame
				local pivot = CFrame.new(Vector3.new(table.unpack(track.center)))
				table.insert(moving, { part, pivot, pivot:ToObjectSpace(home), track })
				table.insert(saved, function()
					if part.Parent then
						part.CFrame = home
					end
				end)
			end
		end
	end
	if (#orbit > 0 or #moving > 0) and RunService:IsRunning() and RunService:IsClient() then
		local elapsed = 0
		table.insert(
			connections,
			RunService.Heartbeat:Connect(function(dt)
				elapsed += dt
				local t = elapsed * 3.2
				for _, m in ipairs(moving) do
					if m[1].Parent then
						m[1].CFrame = m[2]
							* CFrame.new(0, m[4].drift * math.sin(elapsed * 0.53), 0)
							* CFrame.Angles(0, elapsed * m[4].speed, 0)
							* m[3]
					end
				end
				for _, a in ipairs(orbit) do
					a[1].Position = a[2]
						+ Vector3.new(math.cos(t), if a[3] then math.sin(t) else 0, if a[3] then 0 else math.sin(t))
							* 3
				end
			end)
		)
	end
	return restore, ready
end
