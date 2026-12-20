-- Optional local-only wind, foam and precipitation. Call the returned function before unloading.
local RunService = game:GetService("RunService")
return function(world, data, texture)
	assert(RunService:IsClient(), "Run from a LocalScript")
	local targets = {}
	local camera = workspace.CurrentCamera
	local anchor
	if data.features.effects == "low" then
		return function() end
	end
	if data.weather == "rain" or data.weather == "snow" then
		anchor = Instance.new("Part")
		anchor.Size = Vector3.new(65, 0.25, 65)
		anchor.Anchored = true
		anchor.Transparency = 1
		anchor.CanCollide = false
		anchor.CanQuery = false
		anchor.CanTouch = false
		anchor.Parent = world
		local e = Instance.new("ParticleEmitter")
		if texture then
			e.Texture = texture
		end
		local rain = data.weather == "rain"
		e.Speed = NumberRange.new(if rain then 66 else 10)
		e.Lifetime = NumberRange.new(if rain then 0.82 else 5)
		e.Size = NumberSequence.new(if rain then 0.09 else 0.19)
		e.Rate = if rain then 700 else 110
		e.EmissionDirection = Enum.NormalId.Bottom
		e.Acceleration = Vector3.new(3, -4, 1)
		e.Parent = anchor
	end
	for _, v in ipairs(world:GetDescendants()) do
		if v:IsA("BasePart") and v.Anchored and not v.CanCollide then
			local foam = v.Name:find("__Foam")
			local curtain = data.curtainMotion and (v.Name:find("__Voile") or v:GetAttribute("CurtainMotion") == true)
			if curtain or foam or v.Name:find("__Foliage") or v.Name:find("__Grass_") then
				targets[v] = { v.CFrame, v.Position.X * 0.7 + v.Position.Z * 0.14, foam ~= nil, curtain }
			end
		end
	end
	local elapsed = 0
	local conn = RunService.Heartbeat:Connect(function(dt)
		elapsed += dt
		if elapsed < 1 / 25 then
			return
		end
		elapsed = 0
		camera = workspace.CurrentCamera
		if not camera then
			return
		end
		if anchor then
			anchor.Position = camera.CFrame.Position + Vector3.new(0, 26, 0)
		end
		for v, r in pairs(targets) do
			if v.Parent and (camera.CFrame.Position - v.Position).Magnitude < 95 then
				local sway = math.sin(time() * 1.73 + r[2])
				if r[4] then
					local half = v.Size.Y / 2
					v.CFrame = r[1] * CFrame.new(0, half, 0) * CFrame.Angles(0.005 * sway, 0, 0) * CFrame.new(0, -half, 0)
				else
					v.CFrame = r[1] * (if r[3] then CFrame.new(0, 0.019 * sway, 0) else CFrame.Angles(0, 0, 0.012 * sway))
				end
			end
		end
	end)
	return function()
		conn:Disconnect()
		for v, r in pairs(targets) do
			if v.Parent then
				v.CFrame = r[1]
			end
		end
		if anchor then
			anchor:Destroy()
		end
	end
end
