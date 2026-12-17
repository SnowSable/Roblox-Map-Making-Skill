-- Use on an authored root in Studio edit mode. All writes are read back and failures reported.
local RunService = game:GetService("RunService")
local Optimize = {}
local function maybe(report, obj, field, value, apply)
	local ok, previous = pcall(function()
		return obj[field]
	end)
	if ok and previous == value then
		return
	end
	local entry = { object = obj:GetFullName(), field = field, wanted = tostring(value), was = tostring(previous) }
	table.insert(report.changes, entry)
	if apply then
		local success, why = pcall(function()
			obj[field] = value
			assert(obj[field] == value, "read-back mismatch")
		end)
		entry.applied = success
		if not success then
			entry.error = tostring(why)
			table.insert(report.failed, entry)
		end
	end
end
function Optimize.audit(root, apply, threshold)
	threshold = threshold or 0.5
	local report = {
		parts = 0,
		meshParts = 0,
		unanchored = 0,
		collidable = 0,
		shadows = 0,
		lights = 0,
		shadowLights = 0,
		emissionRate = 0,
		changes = {},
		failed = {},
		reviewContact = {},
		mergeGroups = {},
	}
	local function scan(v)
		if v:IsA("Tool") or v:IsA("Accessory") or v:FindFirstChildOfClass("Humanoid") then
			return
		end
		if v:IsA("BasePart") then
			report.parts += 1
			if not v.Anchored then
				report.unanchored += 1
			end
			if v.CanCollide then
				report.collidable += 1
			end
			if v.CastShadow then
				report.shadows += 1
			end
			if v.Transparency >= 1 or math.max(v.Size.X, v.Size.Y, v.Size.Z) <= threshold then
				maybe(report, v, "CastShadow", false, apply)
			end
			if v:IsA("MeshPart") or v:IsA("PartOperation") then
				report.meshParts += 1
				maybe(report, v, "RenderFidelity", Enum.RenderFidelity.Automatic, apply)
				local flag = v:GetAttribute("MapNeverTouch")
				local interactive = v:FindFirstChildWhichIsA("LuaSourceContainer", true)
					or v:FindFirstChildWhichIsA("ProximityPrompt", true)
					or v:FindFirstChildWhichIsA("ClickDetector", true)
					or v:FindFirstChildWhichIsA("TouchTransmitter", true)
				if
					not interactive
					and (
						flag == true
						or (flag == nil and v.Anchored and not v.CanCollide and not v.CanTouch and not v.CanQuery)
					)
				then
					maybe(report, v, "CollisionFidelity", Enum.CollisionFidelity.Box, apply)
				elseif v.CollisionFidelity ~= Enum.CollisionFidelity.Box then
					table.insert(report.reviewContact, v:GetFullName())
				end
			end
			local group = v:GetAttribute("MapRigidGroup")
			if group and v.Anchored then
				report.mergeGroups[group] = (report.mergeGroups[group] or 0) + 1
			end
		elseif v:IsA("Light") and v.Enabled then
			report.lights += 1
			if v.Shadows then
				report.shadowLights += 1
			end
		elseif v:IsA("ParticleEmitter") and v.Enabled then
			report.emissionRate += v.Rate
		end
		for _, child in ipairs(v:GetChildren()) do
			scan(child)
		end
	end
	scan(root)
	return report
end
-- Returns a fresh model containing the combined blocks. Source is untouched.
function Optimize.mergeBlocks(source)
	assert(not RunService:IsRunning(), "Use a disposable import in Studio edit mode")
	assert(source:IsA("Model"))
	local copy = source:Clone()
	local groups = {}
	for _, v in ipairs(copy:GetDescendants()) do
		local group = v:GetAttribute("MapRigidGroup")
		if
			group
			and v.ClassName == "Part"
			and v.Shape == Enum.PartType.Block
			and v.Anchored
			and not v.CanTouch
			and not v.CanQuery
			and not v.CanCollide
			and v.Transparency == 0
			and v ~= copy.PrimaryPart
			and #v:GetChildren() == 0
			and #v:GetTags() == 0
		then
			groups[group] = groups[group] or {}
			table.insert(groups[group], v)
		end
	end
	local n = 0
	local function join(a, b)
		if
			a.Parent ~= b.Parent
			or a.Material ~= b.Material
			or a.MaterialVariant ~= b.MaterialVariant
			or a.Color ~= b.Color
			or a.CastShadow ~= b.CastShadow
			or a.Reflectance ~= b.Reflectance
			or a.CFrame.Rotation ~= b.CFrame.Rotation
		then
			return false
		end
		local delta = a.CFrame:PointToObjectSpace(b.Position)
		local sum = (a.Size + b.Size) / 2
		for _, axis in ipairs({ Vector3.xAxis, Vector3.yAxis, Vector3.zAxis }) do
			local step = delta:Dot(axis)
			local sizeDiff = a.Size - b.Size
			if
				math.abs(math.abs(step) - sum:Dot(axis)) < 1e-4
				and (delta - axis * step).Magnitude < 1e-4
				and (sizeDiff - axis * sizeDiff:Dot(axis)).Magnitude < 1e-4
				and sum:Dot(axis) * 2 <= 256
			then
				local cf = a.CFrame
				local span = b.Size:Dot(axis)
				a.Size += axis * span
				a.CFrame = cf * CFrame.new(axis * math.sign(step) * span / 2)
				b:Destroy()
				return true
			end
		end
		return false
	end
	for _, parts in pairs(groups) do
		local changed = true
		while changed do
			changed = false
			for i, a in ipairs(parts) do
				if a.Parent then
					for j = i + 1, #parts do
						if parts[j].Parent and join(a, parts[j]) then
							n += 1
							changed = true
						end
					end
				end
			end
		end
	end
	return copy, n
end
-- Run on the client in Play while moving the camera through the same route before and after.
function Optimize.sample(seconds)
	assert(RunService:IsClient() and RunService:IsRunning() and seconds > 0)
	local times, total = {}, 0
	repeat
		local dt = RunService.RenderStepped:Wait()
		total += dt
		table.insert(times, dt * 1000)
	until total >= seconds
	table.sort(times)
	return {
		frames = #times,
		meanFPS = #times / total,
		p50ms = times[math.ceil(#times * 0.5)],
		p95ms = times[math.ceil(#times * 0.95)],
		p99ms = times[math.ceil(#times * 0.99)],
	}
end
return Optimize
