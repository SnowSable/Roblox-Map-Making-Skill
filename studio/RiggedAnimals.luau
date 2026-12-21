-- Build detached scenery before WorldSetup changes the map. Import the original
-- CatchingAnimalsPack folder under ServerStorage. Never run code from the pack.
local allowed = { low = true, slop = true, studhigh = true, studmedium = true, studlow = true, studslop = true }

return function(data)
	assert(allowed[data.features.quality], "Animal pack is disabled for this quality")
	local storage = game:GetService("ServerStorage")
	local result = Instance.new("Folder")
	result.Name = "MapAnimals"
	for _, row in ipairs(data.animals) do
		assert(
			row.path[1] == "CatchingAnimalsPack"
				and row.path[2] == "Animals"
				and #row.path == 5
				and row.path[5] == row.species,
			"Invalid rig path"
		)
		local source = storage
		for _, child in ipairs(row.path) do
			source = assert(source:FindFirstChild(child), "Import animal pack under ServerStorage. Missing " .. child)
		end
		assert(
			source:IsA("Model")
				and source:FindFirstChildOfClass("AnimationController")
				and source:FindFirstChild("Root"),
			"Incomplete animal rig " .. row.species
		)
		local rig = source:Clone()
		rig.Name = row.id
		rig:SetAttribute("Species", row.species)
		local root = rig.Root
		rig.PrimaryPart = root
		local joints, meshes = 0, 0
		for _, part in ipairs(rig:GetDescendants()) do
			assert(not part:IsA("LuaSourceContainer"), "Unexpected code in animal rig")
			if part:IsA("BasePart") then
				part.Anchored = part == root
				part.CanCollide, part.CanQuery, part.CanTouch = false, false, false
				if part:IsA("MeshPart") then
					meshes += 1
				end
			elseif part:IsA("Motor6D") then
				assert(
					part.Part0 and part.Part1 and part.Part0:IsDescendantOf(rig) and part.Part1:IsDescendantOf(rig),
					"Broken joint on " .. row.species
				)
				joints += 1
			elseif part:IsA("Light") or part:IsA("ParticleEmitter") or part:IsA("Trail") then
				part.Enabled = false
			end
		end
		assert(joints == row.joints and meshes == row.meshes, "Check source rig " .. row.species)
		rig:ScaleTo(rig:GetScale() * row.scale)
		rig:PivotTo(CFrame.new(table.unpack(row.base)) * CFrame.Angles(0, math.rad(row.yaw), 0))
		-- Seat the lowest visible mesh. Root can be below the feet.
		local bottom = math.huge
		for _, mesh in ipairs(rig:GetDescendants()) do
			if mesh:IsA("MeshPart") and mesh.Transparency < 1 then
				local cf, s = mesh.CFrame, mesh.Size
				local half = (
					math.abs(cf.RightVector.Y) * s.X
					+ math.abs(cf.UpVector.Y) * s.Y
					+ math.abs(cf.LookVector.Y) * s.Z
				) / 2
				bottom = math.min(bottom, cf.Y - half)
			end
		end
		assert(bottom < math.huge, "No visible mesh " .. row.species)
		rig:PivotTo(rig:GetPivot() + Vector3.new(0, row.base[2] - bottom, 0))
		rig.Parent = result
	end
	return result
end
