-- For a fresh world import at the original pivot, orientation and scale. Keep the payload separate.
local Lighting = game:GetService("Lighting")
local function vec(p)
	return Vector3.new(table.unpack(p))
end
return function(world, data, environment, useFixturePool, galaxyIds, reducedEffects)
	assert(world:IsA("Model") and world:IsDescendantOf(workspace))
	assert(not world:FindFirstChild("MapCollision"), "Already configured")
	local optimize = script.Parent:FindFirstChild("Optimize")
	assert(optimize, "Include Optimize beside WorldSetup")
	local animals
	if data.animals and #data.animals > 0 then
		assert(not world:FindFirstChild("MapAnimals"), "Animals already configured")
		local rigModule =
			assert(script.Parent:FindFirstChild("RiggedAnimals"), "Include RiggedAnimals beside WorldSetup")
		animals = require(rigModule)(data)
	end
	local parts, ground = {}, false
	local function surface(name)
		return name:find("Landscape__Ground")
			or (data.course and name:find("^Zone%d+_%d+__Ground"))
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
			if row.id:match("_step%d+$") then
				p:SetAttribute("KyronixTread", true)
			end
			if row.id:match("_slab%d+$") then
				p:SetAttribute("KyronixSlab", true)
			end
			p.Size = vec(row.size)
			p.CFrame = CFrame.new(vec(row.base) + Vector3.yAxis * p.Size.Y / 2) * CFrame.Angles(0, math.rad(row.yaw), 0) * CFrame.Angles(0, 0, math.rad(row.slope or 0))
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
		if v.Name:match("^Grass") then
			v.CanCollide = false
			v.CanQuery = false
		end
		if not v.CanCollide then
			v:SetAttribute("MapNeverTouch", true)
		end
		if
			v:IsA("MeshPart")
			and (v.Name:find("__Foliage") or v.Name:find("__Sprig") or v.Name:find("__Shingle") or v.Name:find("Glass") or v.Name:find("__Voile") or v.Name:find("__Slat"))
		then
			if not v.DoubleSided then
				local ok = pcall(function()
					v.DoubleSided = true
				end)
				if not ok then
					warn("Enable double-sided geometry on import for " .. v.Name)
				end
			end
			if v.Name:find("Glass") then
				v.CastShadow = false
				if not v:FindFirstChildOfClass("SurfaceAppearance") and v.Transparency == 0 then
					v.Transparency = 0.68
				end
			end
		end
		if v.Name:find("__Water") then
			v.Reflectance = if data.features.water == "low" then 0.04 else 0.23
		end
		if v.Name:find("__Pulse") or v.Name:find("__StarFalls") or v.Name:find("__Orbit") then
			v.CastShadow = false
			v.Material = Enum.Material.Neon
		end
		if data.lighting.galaxy and not v.CanCollide and v.Name:find("^Celestial") then
			v.CanQuery = false
		end
		if
			(v.Name:find("__Glow") or v.Name:find("__Bulb") or v.Name:find("__Shade"))
			and not v:FindFirstChildOfClass("SurfaceAppearance")
		then
			v.Material = Enum.Material.Neon
		end
	end
	folder.Parent = world
	if environment then
		local sky = data.lighting
		if sky.galaxy then
			local module = assert(script.Parent:FindFirstChild("Galaxy"), "Include Galaxy beside WorldSetup")
			require(module)(folder, data, galaxyIds, reducedEffects)
		elseif sky.solar then
			local old = {
				Lighting.Ambient,
				Lighting.ClockTime,
				Lighting.Brightness,
				Lighting.ExposureCompensation,
				Lighting.OutdoorAmbient,
			}
			local owned = {}
			local function effect(className)
				local e = Instance.new(className)
				e.Name = "MapSolar" .. className
				e.Parent = Lighting
				table.insert(owned, e)
				return e
			end
			local solar = sky.solar
			Lighting.Ambient = Color3.new(table.unpack(solar.shade)):Lerp(Color3.new(), 0.43)
			local fog = Lighting:FindFirstChildOfClass("Atmosphere")
			local previous
			if solar.rays > 0 then
				if fog then
					previous = { fog.Density, fog.Haze, fog.Glare, fog.Color, fog.Decay }
				else
					fog = effect("Atmosphere")
				end
				fog.Density = if solar.volume > 0 then 0.315 else 0.235
				fog.Haze = if solar.volume > 0 then 2.25 else 1.4
				fog.Glare = solar.glare
				fog.Color = Color3.fromRGB(255, 224, 189)
				fog.Decay = Color3.fromRGB(144, 159, 186)
				local rays = effect("SunRaysEffect")
				rays.Intensity = solar.rays
				rays.Spread = 0.81
				local bloom = effect("BloomEffect")
				bloom.Intensity = solar.bloom
				bloom.Threshold = 1.12
				bloom.Size = 32
			end
			local grade = effect("ColorCorrectionEffect")
			grade.TintColor = Color3.fromRGB(255, 241, 220)
			grade.Contrast = 0.055
			grade.Saturation = 0.045
			folder.Destroying:Connect(function()
				for _, e in ipairs(owned) do
					e:Destroy()
				end
				if previous and fog.Parent then
					fog.Density, fog.Haze, fog.Glare, fog.Color, fog.Decay = table.unpack(previous)
				end
				Lighting.Ambient, Lighting.ClockTime, Lighting.Brightness, Lighting.ExposureCompensation, Lighting.OutdoorAmbient =
					table.unpack(old)
			end)
		end
		for i, lamp in ipairs(if sky.galaxy and sky.galaxy.scope == "sky" then {} else sky.localLights or {}) do
			if i > ((data.limits and data.limits.lights) or 12) then
				break
			end
			if lamp.owner and useFixturePool then
				continue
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
		if not sky.galaxy then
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
			if
				not cfg
				and (
					data.features.quality == "low"
					or data.features.quality == "slop"
					or data.features.quality == "studlow"
					or data.features.quality == "studslop"
				)
			then
				local oldLayer = workspace.Terrain:FindFirstChild("KyronixSky")
				if oldLayer and oldLayer:IsA("Clouds") then
					oldLayer.Enabled = false
				end
			end
			Lighting.Brightness = sky.sun
			Lighting.ExposureCompensation = sky.exposure or 0
			Lighting.ClockTime = if sky.clock
				then sky.clock
				elseif data.features.mood == "evil" then 0.3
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
	end
	if data.plan.void then
		folder:SetAttribute("FallY", data.plan.void.fallY)
		folder:SetAttribute("SpawnFloor", vec(data.plan.void.spawn))
	end
	local audit = require(optimize).audit(world, true)
	-- Optional reviewed SurfaceAppearance templates, named by finish key.
	-- Never replace an existing user-authored material.
	local library = script.Parent:FindFirstChild("MapSurfaces")
	local missing, seen, unchecked = {}, {}, {}
	local metallic = {}
	for _, finish in ipairs(data.metalFinishes or {}) do
		metallic[finish] = true
	end
	local function assetNumber(value)
		local raw = tostring(value or "")
		return raw:match("^rbxassetid://(%d+)$") or raw:match("[?&]id=(%d+)") or raw:match("^(%d+)$")
	end
	for _, part in ipairs(parts) do
		local original = part.Name:gsub("_Studio%d+$", "")
		local key = data.surfaces and (data.surfaces[part.Name] or data.surfaces[original])
		if key and part:IsA("MeshPart") then
			seen[original] = true
			local mat = part:FindFirstChildOfClass("SurfaceAppearance")
			local source = library and library:FindFirstChild(key)
			if not mat and source and source:IsA("SurfaceAppearance") then
				mat = source:Clone()
				mat.Parent = part
			end
			local ids = (data.materialIds or {})[key] or {}
			local channels = {color = "ColorMap", normal = "NormalMap", roughness = "RoughnessMap"}
			if metallic[key] or ids.metalness then
				channels.metalness = "MetalnessMap"
			end
			for channel, property in pairs(channels) do
				local actual = mat and mat[property]
				local expected = ids[channel]
				if not expected and source and source:IsA("SurfaceAppearance") then
					expected = source[property]
				end
				local label = part.Name .. " -> " .. key .. "." .. channel
				if not actual or actual == "" then
					table.insert(missing, label)
				elseif not assetNumber(expected) then
					table.insert(unchecked, label)
				elseif assetNumber(actual) ~= assetNumber(expected) then
					table.insert(missing, label .. " differs from approved asset")
				end
			end
		end
	end
	for name, key in pairs(data.surfaces or {}) do
		if not seen[name] then
			table.insert(missing, "Check imported name " .. name .. " -> " .. key)
		end
	end
	audit.missingSurfaces = missing
	audit.unverifiedSurfaceIds = unchecked
	audit.surfaceIdsMatch = #unchecked == 0 and #missing == 0 and next(seen) ~= nil
	audit.needsNormalOrientationCheck = true
	if #unchecked > 0 then
		warn("Supply approved materialIds or MapSurfaces for identity checks", #unchecked)
	end
	if #missing > 0 then
		warn("Review surfaces.json and imported materials", missing)
	end
	if #audit.failed > 0 then
		warn("Review fidelity settings in Studio Properties", audit.failed)
	end
	if animals then
		animals.Parent = world
	end
	return folder, audit
end
