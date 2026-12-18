-- Server-side controller for an anchored model. The game supplies valid team counts and round callbacks.
local function vec(a)
	return Vector3.new(table.unpack(a))
end
return function(model, route, speed, onCheckpoint, onDelivered)
	assert(#route.blockers == 0, "Resolve swept-volume blockers before moving")
	assert(speed > 0 and route.distance > 0 and model:IsA("Model"))
	local expected = vec(route.vehicle.size)
	for _, v in ipairs(model:GetDescendants()) do
		if v:IsA("BasePart") then
			assert(v.Anchored, "Anchor payload visuals before moving")
		end
	end
	-- Import with origin pivot. A bounds-center pivot would bury the model.
	local center, size = model:GetBoundingBox()
	assert((size - expected).Magnitude < 0.12, "Check import scale and axes")
	assert(
		(model:GetPivot():PointToObjectSpace(center.Position) - vec(route.vehicle.collider.center)).Magnitude < 0.12,
		"Check payload pivot"
	)
	local mechanism
	if route.vehicle.motions and next(route.vehicle.motions) then
		mechanism = require(script.Parent:WaitForChild("Mechanisms", 5) or error("Missing Mechanisms module"))(
			model,
			route.vehicle
		)
	end
	local poses = route.poses
	local controller = { distance = 0, checkpoint = 1, delivered = false }
	local function position()
		for i = 2, #poses do
			local a, b = poses[i - 1], poses[i]
			if controller.distance <= b.distance then
				local t = (controller.distance - a.distance) / (b.distance - a.distance)
				local pos = vec(a.point):Lerp(vec(b.point), t)
				model:PivotTo(CFrame.new(pos) * CFrame.Angles(0, math.rad(a.yaw), 0))
				if mechanism then
					mechanism(controller.distance / speed)
				end
				return
			end
		end
	end
	function controller:step(dt, attackers, defenders)
		if self.delivered or attackers <= 0 or defenders > 0 then
			return
		end
		self.distance = math.min(route.distance, self.distance + speed * math.clamp(dt, 0, 0.25))
		position()
		while
			self.checkpoint < #route.checkpoints
			and self.distance >= route.checkpoints[self.checkpoint + 1].distance
		do
			self.checkpoint += 1
			if onCheckpoint then
				onCheckpoint(self.checkpoint, self.distance)
			end
		end
		if self.distance >= route.distance then
			self.delivered = true
			if onDelivered then
				onDelivered()
			end
		end
	end
	position()
	return controller
end
