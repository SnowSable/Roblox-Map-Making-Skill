-- Named camera-local grading zones, optional clock, storm, water flow and pooled contact ripples.
local RunService = game:GetService("RunService")
local Lighting = game:GetService("Lighting")
return function(world, data, opts)
	assert(RunService:IsClient(), "Run from a LocalScript")
	opts = opts or {}
	local oldClock = Lighting.ClockTime
	local fx = Instance.new("ColorCorrectionEffect")
	fx.Name = "MapZoneGrade"
	fx.Parent = Lighting
	local start = time()
	local folder = Instance.new("Folder")
	folder.Name = "LocalWeather"
	folder.Parent = world
	local low = data.features.effects == "low"
	local emitters = {}
	local function point(p)
		local a = Instance.new("Part")
		a.Size = Vector3.new(0.1, 0.1, 0.1)
		a.Anchored = true
		a.Transparency = 1
		a.CanCollide = false
		a.CanTouch = false
		a.CanQuery = false
		a.CastShadow = false
		a.Position = p
		a.Parent = folder
		return a
	end
	local function plume(p, texture, rate, velocity, color)
		if not texture or low then
			return
		end
		local anchor = point(p)
		local e = Instance.new("ParticleEmitter")
		e.Texture = texture
		e.Speed = NumberRange.new(velocity)
		e.Lifetime = NumberRange.new(0.55, 1.4)
		e.Transparency = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0.72), NumberSequenceKeypoint.new(1, 1) })
		e.Size = NumberSequence.new(0.4, 2.4)
		e.Color = ColorSequence.new(color)
		e.SpreadAngle = Vector2.new(38, 38)
		e.Rate = rate
		e.Parent = anchor
		table.insert(emitters, e)
		return e
	end
    if not low and data.pockets then
        local plan=data.pockets
        for i,item in ipairs(plan.effects) do
            if i>math.min(plan.limit,if opts.mobile then 2 else 8) then break end
            local a=Vector3.new(table.unpack(item.at))
            if item.kind=="mist" then
                local e=plume(a,opts.mist,5,0,Color3.fromRGB(192,206,217))
                if e then e.Size=NumberSequence.new(item.radius*2) end
            elseif item.kind=="shaft" then
                local b=Vector3.new(table.unpack(item["end"]))
                local part=point((a+b)/2)
                local beam=Instance.new("Beam")
                local one=Instance.new("Attachment")
                local two=Instance.new("Attachment")
                one.Parent,two.Parent=part,part
                one.Position,two.Position=a-part.Position,b-part.Position
                beam.Attachment0,beam.Attachment1=one,two
                beam.Width0,beam.Width1=item.radius*2,item.radius
                beam.Transparency=NumberSequence.new(.93,.99)
                beam.FaceCamera=true
                beam.Parent=part
            end
        end
    end
    -- Local rolling clouds are separate from the scene-wide Terrain.Clouds layer.
	local cfg = data.lighting and data.lighting.clouds
	if cfg and cfg.banks and #cfg.banks > 0 and not low then
		if not opts.cloudTexture then
			warn("Local mist disabled. Supply a permitted asset URI for CloudBank.png in cloudTexture.")
		else
			local rng = Random.new(cfg.seed)
			local remaining = if opts.mobile then 9 else 24
			for _, bank in ipairs(cfg.banks) do
				if remaining < 1 then break end
				local w,h,d = table.unpack(bank.size)
				local center = Vector3.new(table.unpack(bank.center))
				local count = math.clamp(math.ceil(w / h * 1.7), 1, remaining)
				remaining -= count
				for i = 1,count do
					local offset = ((i - 0.5) / count - 0.5) * w
					local a = point(center + Vector3.new(offset,rng:NextNumber(-0.21,0.15)*h,rng:NextNumber(-0.21,0.21)*d))
					local e = Instance.new("ParticleEmitter")
					e.Name = "RollingMist"
					e.Texture = opts.cloudTexture
					e.Size = NumberSequence.new(h*rng:NextNumber(0.79,1.23))
					e.Lifetime = NumberRange.new(4.5,6)
					e.Rate = math.clamp(1.8 * (bank.density or 0.48),0.45,2)
					e.Speed = NumberRange.new(0)
					e.Acceleration = Vector3.new(cfg.wind[1]*0.021,0.035,cfg.wind[3]*0.021)
					e.Rotation = NumberRange.new(-35,35)
					e.RotSpeed = NumberRange.new(-7,7)
					e.LightInfluence = 0.72
					e.Color = ColorSequence.new(Color3.new(table.unpack(bank.color or {1,0.95,0.86})))
					e.Transparency = NumberSequence.new({
						NumberSequenceKeypoint.new(0,1),NumberSequenceKeypoint.new(0.2,0.69),
						NumberSequenceKeypoint.new(0.66,0.59),NumberSequenceKeypoint.new(1,1)})
					e.Enabled = false
					e.Parent = a
					table.insert(emitters,e)
				end
			end
		end
	end
	for _, r in ipairs(data.water or {}) do
		for _, fall in ipairs(r.falls or {}) do
			plume(Vector3.new(fall[1], r.level + 0.18, fall[2] + 1), opts.mist, 14, 2, Color3.fromRGB(199, 224, 235))
		end
		if r.flow and r.points and opts.foam then
			local dir = Vector3.new(r.flow[1], 0, r.flow[2]).Unit
			for i, p in ipairs(r.points) do
				if i > 18 then
					break
				end
				local e =
					plume(Vector3.new(p[1], r.level + 0.058, p[2]), opts.foam, 4, 0, Color3.fromRGB(196, 233, 245))
				if e then
					e.Acceleration = dir * 5
				end
			end
		end
	end
	local rings = {}
	if opts.ripple and not low then
		for _ = 1, 12 do
			local part = point(Vector3.zero)
			local decal = Instance.new("Decal")
			decal.Face = Enum.NormalId.Top
			decal.Texture = opts.ripple
			decal.Transparency = 1
			decal.Parent = part
			table.insert(rings, { part = part, decal = decal, birth = -100 })
		end
	end
	local index = 0
	local function ripple(position)
		if #rings == 0 then
			return
		end
		index = index % #rings + 1
		local ring = rings[index]
		ring.birth = time()
		ring.part.Position = position + Vector3.yAxis * 0.035
        ring.origin=ring.part.Position
	end
	local dtSum = 0
	local connection = RunService.Heartbeat:Connect(function(dt)
		dtSum += dt
		if dtSum < 1 / 24 then
			return
		end
		dtSum = 0
		local camera = workspace.CurrentCamera
		if not camera then
			return
		end
		local t = time() - start
		local pos = camera.CFrame.Position
		if opts.daySeconds and opts.daySeconds > 0 then
			Lighting.ClockTime = (oldClock + t * 24 / opts.daySeconds) % 24
		end
		local tint = Color3.new(1, 1, 1)
		local brightness = 0
		local contrast = 0
		for _, zone in ipairs(data.zones or {}) do
			local d = (pos - Vector3.new(table.unpack(zone.center))).Magnitude
			local amount = math.clamp((zone.radius - d) / (zone.fade or 4), 0, 1)
			tint = tint:Lerp(Color3.new(table.unpack(zone.tint)), amount)
			brightness += amount * (zone.brightness or 0)
			contrast += amount * (zone.contrast or 0)
		end
		if opts.storm and not low and t % 17.2 < 0.094 then
			brightness += 0.23
		end
		fx.TintColor = tint
		fx.Brightness = math.clamp(brightness, -1, 1)
		fx.Contrast = math.clamp(contrast, -1, 1)
		for _, e in ipairs(emitters) do
			e.Enabled = (e.Parent.Position - pos).Magnitude < 110
		end
		for _, ring in ipairs(rings) do
			local age = math.clamp((time() - ring.birth) / 1.4, 0, 1)
            if age < 1 and data.life and ring.origin then
                local wind=Vector3.new(table.unpack(data.life.wind))
                local phase=workspace:GetServerTimeNow()*1.48+(data.life.gustPhase or 0)
                local drift=Vector3.new(wind.X,0,wind.Z)
                ring.part.Position=ring.origin+drift*math.min(1,1/math.max(.001,drift.Magnitude))*age*.18*(.56+.44*math.sin(phase))
            end
            if age < 1 then
				ring.part.Size = Vector3.new(0.2 + age * 4, 0.02, 0.2 + age * 4)
			end
			ring.decal.Transparency = 0.33 + 0.67 * age
		end
	end)
	return {
		ripple = ripple,
		stop = function()
			connection:Disconnect()
			if opts.daySeconds then
				Lighting.ClockTime = oldClock
			end
			fx:Destroy()
			folder:Destroy()
		end,
	}
end
