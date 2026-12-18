-- Supply upright, fully assembled playable forms in their largest supported poses.
local Http = game:GetService("HttpService")
return function(rigs, confirmed, scales)
	local rows, seen = {}, {}
	for _, rig in ipairs(rigs) do
		assert(rig:IsA("Model"), "Expected a playable Model")
		local id = rig:GetFullName()
		assert(not seen[id], "Give variants unique names")
		seen[id] = true
		local root = rig:FindFirstChild("HumanoidRootPart", true) or rig.PrimaryPart
		local origin = if root then root.CFrame else rig:GetPivot()
		local lo = Vector3.new(math.huge, math.huge, math.huge)
		local hi = -lo
		local radius = 0
		for _, part in ipairs(rig:GetDescendants()) do
			if part:IsA("BasePart") and not part:FindFirstAncestorOfClass("Tool") then
				for _, x in ipairs({ -1, 1 }) do
					for _, y in ipairs({ -1, 1 }) do
						for _, z in ipairs({ -1, 1 }) do
							local point = origin:PointToObjectSpace(
								part.CFrame:PointToWorldSpace(part.Size * Vector3.new(x, y, z) * 0.5)
							)
							lo = lo:Min(point)
							hi = hi:Max(point)
							radius = math.max(radius, Vector2.new(point.X, point.Z).Magnitude)
						end
					end
				end
			end
		end
		assert(radius > 0, "Empty rig " .. id)
		local size = hi - lo
		table.insert(rows, {
			id = id,
			width = size.X,
			height = size.Y,
			depth = size.Z,
			turnDiameter = radius * 2,
			maxScale = scales and scales[rig] or 1,
		})
	end
	assert(#rows > 0, "Choose the actual playable roster")
	return Http:JSONEncode({ characters = rows, complete = confirmed == true, margin = { 0.25, 0.5 } })
end
