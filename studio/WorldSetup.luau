-- For a fresh world import at the original pivot, orientation and scale. Keep the payload separate.
local Lighting = game:GetService("Lighting")
local function vec(p)
	return Vector3.new(table.unpack(p))
end
return function(world, data, environment)
	assert(world:IsA("Model") and world:IsDescendantOf(workspace))
	assert(not world:FindFirstChild("MapCollision"), "Already configured")
	local optimize = script.Parent:FindFirstChild("Optimize")
	assert(optimize, "Include Optimize beside WorldSetup")
	local parts, ground = {}, false
	local function surface(name)
		return name:find("Landscape__Ground")
			or name:find("Landscape__Road")
			or name:find("Landscape__Paving")
			or name:find("Landscape__Curb")
	end
	for _, v in ipairs(world:GetDescendants()) do
		if v:IsA("BasePart") then
			table.insert(parts, v)
			if v.Name:find("Landscape__Ground") then
				ground = true
			end
		end
	end
	assert(ground, "Import with node names intact. Check scale, pivot and collision decomposition manually.")
	local folder = Instance.new("Folder")
	folder.Name = "MapCollision"
	for _, row in ipairs(data.plan.objects) do
		if row.solid then
			local p = Instance.new("Part")
			p.Name = row.id
			if row.id:match("_step%d+$") then p:SetAttribute("KyronixTread",true) end
			if row.id:match("_slab%d+$") then p:SetAttribute("KyronixSlab",true) end
			p.Size = vec(row.size)
			p.CFrame = CFrame.new(vec(row.base) + Vector3.yAxis * p.Size.Y / 2) * CFrame.Angles(0, math.rad(row.yaw), 0)
			p.Anchored = true
			p.Transparency = 1
			p.CastShadow = false
			p.Parent = folder
		end
	end
	for _, v in ipairs(parts) do
		v.Anchored = true
		v.CanCollide = surface(v.Name) ~= nil
		v.CanTouch = false
		if not v.CanCollide then
			v:SetAttribute("MapNeverTouch", true)
		end
		if v.Name:find("__Water") then
			v.Reflectance = if data.features.water == "low" then 0.04 else 0.23
		end
		if v.Name:find("__Glow") and not v:FindFirstChildOfClass("SurfaceAppearance") then
			v.Material = Enum.Material.Neon
		end
	end
	folder.Parent = world
	if environment then
		local sky = data.lighting
		for i, lamp in ipairs(sky.localLights or {}) do
			if i > ((data.limits and data.limits.lights) or 12) then
				break
			end
			local anchor = Instance.new("Part")
			anchor.Anchored = true
			anchor.Size = Vector3.new(0.1, 0.1, 0.1)
			anchor.CanCollide = false
			anchor.CanTouch = false
			anchor.CanQuery = false
			anchor.CastShadow = false
			anchor.Transparency = 1
			anchor.Position = vec(lamp.at)
			anchor.Parent = folder
			local light = Instance.new("PointLight")
			light.Color = Color3.new(table.unpack(lamp.color or { 1, 0.77, 0.38 }))
			light.Brightness = lamp.brightness or 1.5
			light.Range = lamp.range or 14
			light.Shadows = lamp.shadows == true
			light.Parent = anchor
		end
		-- Only opt in for an environment setup. Reuse an existing sky layer.
		local cfg = sky.clouds
		if cfg then
			local layer = workspace.Terrain:FindFirstChildOfClass("Clouds")
			if not layer then
				layer = Instance.new("Clouds")
				layer.Name = "KyronixSky"
				layer.Parent = workspace.Terrain
			end
			layer.Cover = math.clamp(cfg.cover, 0, 1)
			layer.Density = math.clamp(cfg.density, 0, 1)
			layer.Color = Color3.fromRGB(table.unpack(cfg.color))
			layer.Enabled = true
			if cfg.applyWind ~= false then
				workspace.GlobalWind = vec(cfg.wind)
			end
		end
        if not cfg and (data.features.quality=="low" or data.features.quality=="slop") then
            local oldLayer=workspace.Terrain:FindFirstChild("KyronixSky")
            if oldLayer and oldLayer:IsA("Clouds") then oldLayer.Enabled=false end
        end
		Lighting.Brightness = sky.sun
		Lighting.ExposureCompensation = sky.exposure or 0
		Lighting.ClockTime = if sky.clock then sky.clock elseif data.features.mood == "evil"
			then 0.3
			elseif data.features.mood == "twilight" then 18.1
			else 14
		Lighting.OutdoorAmbient = Color3.new(table.unpack(sky.sky))
			:Lerp(Color3.new(), math.clamp(1 - sky.ambient, 0, 1))
		if not Lighting:FindFirstChildOfClass("Atmosphere") and data.features.effects ~= "low" then
			local fog = Instance.new("Atmosphere")
			fog.Density = if data.weather == "fog" then 0.51 else 0.24
			fog.Haze = if data.weather == "rain" then 2 else 1
			fog.Parent = Lighting
		end
	end
	local audit = require(optimize).audit(world, true)
	-- Optional reviewed SurfaceAppearance templates, named by finish key.
	-- Never replace an existing user-authored material.
	local library = script.Parent:FindFirstChild("MapSurfaces")
	local missing, seen = {}, {}
	for _, part in ipairs(parts) do
		local key = data.surfaces and data.surfaces[part.Name]
		if key and part:IsA("MeshPart") then
			seen[part.Name] = true
			local mat = part:FindFirstChildOfClass("SurfaceAppearance")
			local source = library and library:FindFirstChild(key)
			if not mat and source and source:IsA("SurfaceAppearance") then
				mat = source:Clone()
				mat.Parent = part
			end
			if not mat or mat.ColorMap == "" or mat.NormalMap == "" or mat.RoughnessMap == "" then
				table.insert(missing, part.Name .. " -> " .. key)
			end
		end
	end
	for name, key in pairs(data.surfaces or {}) do
		if not seen[name] then table.insert(missing, "Check imported name " .. name .. " -> " .. key) end
	end
	audit.missingSurfaces = missing
	if #missing > 0 then warn("Review surfaces.json and imported materials", missing) end
	if #audit.failed > 0 then
		warn("Review fidelity settings in Studio Properties", audit.failed)
	end
	return folder, audit
end
