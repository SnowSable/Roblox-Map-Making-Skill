-- Server-side Play test. Project collision groups and dynamic controllers need live traversal too.
local P = game:GetService("PathfindingService")
local function vec(a)
	return Vector3.new(table.unpack(a))
end
return function(data, ignore, group)
	local failures, tests = {}, 0
	local params = RaycastParams.new()
	params.FilterDescendantsInstances = ignore or {}
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.RespectCanCollide = true
	params.CollisionGroup = group or "Default"
	local overlap = OverlapParams.new()
	overlap.FilterDescendantsInstances = ignore or {}
	overlap.FilterType = Enum.RaycastFilterType.Exclude
	overlap.RespectCanCollide = true
	overlap.CollisionGroup = params.CollisionGroup
	-- Vertical transitions use the actual tread supports. Ignore only the marked
	-- treads in the body query, retaining all rails, furniture and overhead boxes.
	local function indoor(person, route)
		local w, h = person.requiredWidth - 0.025, person.requiredHeight
		local seen = {}
		local function fail(reason, pos)
			if seen[reason] then return end
			seen[reason] = true
			table.insert(failures, {route=route.id, character=person.id, reason=reason, position=tostring(pos)})
		end
		for i = 2, #route.points do
			local a, b = vec(route.points[i-1]), vec(route.points[i])
			local samples = math.max(1, math.ceil((b-a).Magnitude / 0.6))
			for j = 0, samples do
				tests += 1
				local pos = a:Lerp(b, j/samples)
				local support = workspace:Raycast(pos + Vector3.yAxis * 0.74, -Vector3.yAxis * 1.48, params)
				if not support then fail("missing floor", pos) continue end
				local at = support.Position
				local frame = CFrame.new(at + Vector3.yAxis*(h/2+0.04))
				for _, v in ipairs(workspace:GetPartBoundsInBox(frame,Vector3.new(w,h-0.08,w),overlap)) do
					local step = v:GetAttribute("KyronixTread") == true
					local landing = v:GetAttribute("KyronixSlab") == true and a.Y ~= b.Y and v.Position.Y + v.Size.Y/2 <= at.Y + w*.36
					if not step and not landing then fail("inspect "..v:GetFullName(),pos) end
				end
			end
		end
	end
	for _, building in ipairs(data.interiors or {}) do
		for _, route in ipairs(building.routes) do
			for _, person in ipairs(data.profiles.characters) do indoor(person,route) end
		end
		for _, pair in ipairs(building.sight) do
			local a,b = vec(pair[1]),vec(pair[2])
			tests += 1
			if not workspace:Raycast(a,b-a,params) then
				table.insert(failures,{route=building.id,reason="spawn exposed",position=tostring(b)})
			end
		end
	end
	local function run(person, route)
		local w, h = person.requiredWidth, person.requiredHeight
		local ext = Vector3.new(w, h - 0.11, w)
		local offset = Vector3.yAxis * (h * 0.5 + 0.055)
		for i = 2, #route.points do
			tests += 1
			local a, b = vec(route.points[i - 1]), vec(route.points[i])
			local function fail(reason, where)
				table.insert(failures, {
					route = route.id,
					character = person.id,
					segment = i - 1,
					reason = reason,
					position = tostring(where),
				})
			end
			local delta = b - a
			local steps = math.max(1, math.ceil(delta.Magnitude / 1.5))
			for j = 0, steps do
				local pos = a:Lerp(b, j / steps)
				local floor = workspace:Raycast(pos + Vector3.yAxis * 0.66, -Vector3.yAxis * 1.38, params)
				if not floor then
					fail("missing floor", pos)
					break
				end
				local frame = CFrame.new(pos + offset)
				local start = workspace:GetPartBoundsInBox(frame, ext, overlap)
				if #start > 0 then
					fail("inspect bounds " .. start[1]:GetFullName(), pos)
					break
				end
				if j < steps and delta.Magnitude > 0 then
					local hit = workspace:Blockcast(frame, ext, delta / steps, params)
					if hit then
						fail("sweep " .. hit.Instance:GetFullName(), pos)
						break
					end
				end
			end
			local path =
				P:CreatePath({ AgentHeight = math.ceil(h), AgentRadius = math.ceil(w / 2), AgentCanJump = false })
			local success = pcall(function()
				path:ComputeAsync(a + Vector3.yAxis * 2, b + Vector3.yAxis * 2)
			end)
			if not success or path.Status ~= Enum.PathStatus.Success then
				fail("pathfinding", a)
			end
			path:Destroy()
		end
	end
	for _, route in ipairs(data.plan.routes) do
		if route.kind == "walk" then
			for _, person in ipairs(data.profiles.characters) do
				run(person, route)
			end
		elseif route.kind == "sight" then
			for i = 2, #route.points do
				local a, b = vec(route.points[i - 1]), vec(route.points[i])
				params.RespectCanCollide = false
				local hit = workspace:Raycast(a, b - a, params)
				params.RespectCanCollide = true
				if hit then
					table.insert(failures, { route = route.id, reason = hit.Instance:GetFullName() })
				end
			end
		end
	end
	return {
		tests = tests, buildId = data.buildId,
		completeRoster = data.profiles.complete,
		failures = failures,
		passed = data.profiles.complete and tests > 0 and #failures == 0,
	}
end
