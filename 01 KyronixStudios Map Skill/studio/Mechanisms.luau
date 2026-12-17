-- Attach to an imported model before its first move. All offsets are relative to the ground pivot.
return function(model, metadata)
	local origin = model:GetPivot()
	local states = {}
	local matched = {}
	for _, v in ipairs(model:GetDescendants()) do
		if not v:IsA("BasePart") then
			continue
		end
		local key = v.Name:gsub("_Node$", "")
		local record = metadata.assemblies and metadata.assemblies[key]
		if not record then
			continue
		end
		local group = record.group
		local m = metadata.motions[group]
		if not m then
			continue
		end
		assert(v.Anchored, "Moving visuals must be anchored")
		local axis = Vector3.new(table.unpack(m.axis))
		assert(axis.Magnitude > 0, "Invalid motion axis")
		matched[group] = true
		table.insert(states, {
			part = v,
			rest = origin:ToObjectSpace(v.CFrame),
			pivot = CFrame.new(table.unpack(m.pivot)),
			axis = axis.Unit,
			m = m,
		})
	end
	for name in pairs(metadata.motions or {}) do
		assert(matched[name], "Check imported assembly names for " .. name)
	end
	return function(time)
		local base = model:GetPivot()
		for _, s in ipairs(states) do
			local m = s.m
			local phase = time * math.pi * 2 * (m.hz or 0.5) + (m.phase or 0)
			local offset
			if m.type == "slide" or m.type == "bob" then
				offset = CFrame.new(s.axis * m.amplitude * math.sin(phase))
			else
				local angle = if m.type == "spin" then phase else math.rad(m.angle or 35) * math.sin(phase)
				offset = s.pivot * CFrame.fromAxisAngle(s.axis, angle) * s.pivot:Inverse()
			end
			s.part.CFrame = base * offset * s.rest
		end
	end
end
