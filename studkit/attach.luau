--[[ Attach StudKit collision boxes to an imported model.
Select the model in Studio, paste this whole script in the Command Bar, run it.
Undo once to revert. Block comments keep the script valid on a single line. ]]

local DATA = "@@DATA@@"

--[[ Neon makes a glow mesh bright as a whole. Use Enum.Material.SmoothPlastic
to keep ordinary shading, or nil to leave the material alone. ]]
local GLOW_MATERIAL = Enum.Material.Neon

--[[ Leave nil to work out the orientation. Set 0, 90, 180 or 270 to force a
turn from the exported orientation when a symmetric model gets turned boxes.
A normal import is a turn of 180. ]]
local YAW = nil

--[[ Matrices hold nine numbers by row. Bounds hold three minima, three maxima. ]]
local ZERO = { 0, 0, 0 }

local function multiply(a, b)
	local result = {}
	for row = 0, 2 do
		for column = 1, 3 do
			local sum = 0
			for k = 1, 3 do
				sum += a[row * 3 + k] * b[(k - 1) * 3 + column]
			end
			result[row * 3 + column] = sum
		end
	end
	return result
end

local function transpose(m)
	return { m[1], m[4], m[7], m[2], m[5], m[8], m[3], m[6], m[9] }
end

local function moved(m, point, scale, offset)
	local result = {}
	for row = 0, 2 do
		local sum = offset[row + 1]
		for axis = 1, 3 do
			sum += m[row * 3 + axis] * scale * point[axis]
		end
		result[row + 1] = sum
	end
	return result
end

local function moved_bounds(m, bounds, scale, offset)
	local result = {}
	for row = 0, 2 do
		local middle, half = offset[row + 1], 0
		for axis = 1, 3 do
			local factor = m[row * 3 + axis] * scale
			middle += factor * (bounds[axis] + bounds[axis + 3]) / 2
			half += math.abs(factor) * (bounds[axis + 3] - bounds[axis]) / 2
		end
		result[row + 1], result[row + 4] = middle - half, middle + half
	end
	return result
end

local function merged(a, b)
	if not a then
		return b
	end
	local result = {}
	for axis = 1, 3 do
		result[axis] = math.min(a[axis], b[axis])
		result[axis + 3] = math.max(a[axis + 3], b[axis + 3])
	end
	return result
end

local function merged_layers(layers)
	local result = nil
	for _, bounds in layers do
		result = merged(result, bounds)
	end
	return result
end

local function extents(bounds)
	return { bounds[4] - bounds[1], bounds[5] - bounds[2], bounds[6] - bounds[3] }
end

local function length(v)
	return math.sqrt(v[1] * v[1] + v[2] * v[2] + v[3] * v[3])
end

--[[ The 24 axis-aligned turns without mirrors, starting with no turn. ]]
local function turns(yaw)
	if yaw then
		local c = math.round(math.cos(math.rad(yaw)))
		local s = math.round(math.sin(math.rad(yaw)))
		return { { c, 0, s, 0, 1, 0, -s, 0, c } }
	end
	local result = {}
	local orders = { { 1, 2, 3 }, { 2, 3, 1 }, { 3, 1, 2 }, { 1, 3, 2 }, { 3, 2, 1 }, { 2, 1, 3 } }
	for index, order in orders do
		for signs = 0, 7 do
			local m = { 0, 0, 0, 0, 0, 0, 0, 0, 0 }
			local flips = if index > 3 then 1 else 0
			for row = 0, 2 do
				local flip = bit32.btest(signs, bit32.lshift(1, row))
				m[row * 3 + order[row + 1]] = if flip then -1 else 1
				flips += if flip then 1 else 0
			end
			if flips % 2 == 0 then
				table.insert(result, m)
			end
		end
	end
	return result
end

--[[ Find a uniform scale and an offset that put every exported layer on its
measured bounds. Return nil when an edge is off by more than the tolerance. ]]
local function fit(layers, measured, turn)
	local source = moved_bounds(turn, merged_layers(layers), 1, ZERO)
	local target = merged_layers(measured)
	local size = extents(source)
	local tolerance = math.min(0.1, math.max(size[1], size[2], size[3]) / 100)
	for _, scale in { 1, length(extents(target)) / length(size) } do
		local offset = {}
		for axis = 1, 3 do
			offset[axis] = (target[axis] + target[axis + 3] - scale * (source[axis] + source[axis + 3])) / 2
		end
		local worst = 0
		for name, bounds in layers do
			local placed = moved_bounds(turn, bounds, scale, offset)
			for edge = 1, 6 do
				worst = math.max(worst, math.abs(placed[edge] - measured[name][edge]))
			end
		end
		if worst <= tolerance * scale then
			return { turn = turn, scale = scale, offset = offset }
		end
	end
	return nil
end

--[[ Return the chosen fit and how many other turns also match, or nil and the
number of turns that match when none can be preferred. Studio turns the vertices
of a GLB by 180 degrees around Y, so prefer that turn, then no turn. ]]
local function align(layers, measured, yaw)
	local matches = {}
	for _, turn in turns(yaw) do
		local found = fit(layers, measured, turn)
		if found then
			local upright = turn[5] == 1
			found.expected = yaw ~= nil or (upright and math.abs(turn[1]) == 1)
			table.insert(matches, if upright and turn[1] == -1 then 1 else #matches + 1, found)
		end
	end
	if #matches == 1 or (matches[1] and matches[1].expected) then
		return matches[1], #matches - 1
	end
	return nil, #matches
end

--[[ Work out the TrussPart of one ladder. Its size must be 2 by 2 by an even
length up to 512, so it cannot follow the scale of the model. The top stays level
with the upper floor and any excess length goes into the lower one. The truss
starts at the foot of the ladder, but it must also touch the wall at the top and
stay out of the room behind it. Return the center and the length. ]]
local TRUSS = 2

local function truss(ladder, scale)
	local out = { ladder[1] - ladder[4], ladder[3] - ladder[6] }
	local run = math.sqrt(out[1] * out[1] + out[2] * out[2])
	local rise = (ladder[5] - ladder[2]) * scale
	local size = TRUSS * math.ceil((rise - 0.05) / TRUSS)
	local wall = (ladder[7] - run) * scale
	local front = math.max(math.min(run * scale, TRUSS), TRUSS - wall)
	local shift = (front - TRUSS / 2) / run
	local center = {
		ladder[4] * scale + out[1] * shift,
		ladder[5] * scale - size / 2,
		ladder[6] * scale + out[2] * shift,
	}
	return center, size
end

--[[ Everything below reads or changes the Studio data model. ]]
local function complain(message)
	warn("StudKit: " .. message)
end

local function describe(v)
	return string.format("%.2f x %.2f x %.2f", v[1], v[2], v[3])
end

--[[ A GLB import nests each MeshPart in a Model named after its node, and may
append _Node. Look at the mesh first, then at its parents below the root. ]]
local function layer_name(mesh, root)
	local item = mesh
	while item and item ~= root do
		local name = string.gsub(item.Name, "_Node$", "")
		name = string.gsub(name, "[%d_%. ]*$", "")
		for _, layer in { "Glow", "Stone" } do
			if string.sub(name, -#layer) == layer then
				return layer
			end
		end
		item = item.Parent
	end
	return nil
end

local function find_visuals(root)
	local named, others = {}, {}
	for _, item in root:GetDescendants() do
		if item:IsA("MeshPart") then
			local layer = layer_name(item, root)
			table.insert(if layer then named else others, { mesh = item, layer = layer or "All" })
		end
	end
	if #named > 0 then
		return named, #others, true
	end
	return others, 0, false
end

--[[ An Open Cloud upload can leave an emissive mask that names a small internal
number instead of an asset. The whole surface then turns gray. Asset IDs are far
larger, so a manual import never matches. ]]
local function broken_surface(mesh)
	local surface = mesh:FindFirstChildOfClass("SurfaceAppearance")
	local ok, uri = pcall(function()
		return surface.EmissiveMaskContent.Uri
	end)
	local id = if ok and uri then tonumber(string.match(uri, "(%d+)$")) else nil
	return if id and id < 1000 then surface else nil
end

--[[ Each glow mesh of this export holds one color. Return nil for a mesh of an
older export or with a changed name. ]]
local function glow_color(mesh, root)
	local item = mesh
	while item and item ~= root do
		local name = string.gsub(item.Name, "_Node$", "")
		name = string.gsub(name, "[%d_%. ]*$", "")
		name = string.gsub(string.gsub(name, "Glow$", ""), "Part%d+$", "")
		for _, row in DATA.glow do
			if row[1] == "" or row[1] == name or row[1] == item.Name then
				return if row[2] then Color3.fromRGB(row[2], row[3], row[4]) else nil
			end
		end
		item = item.Parent
	end
	return nil
end

--[[ Replace a broken surface. A plain colored mesh can glow as Neon. An unknown
color needs the texture, which Neon does not light up. ]]
local function repair(mesh, surface, root)
	local color = glow_color(mesh, root)
	mesh.TextureID = if color then "" else surface.ColorMapContent.Uri
	if color then
		mesh.Color = color
	end
	surface.Parent = nil
	return color ~= nil
end

local function components(cframe)
	local x, y, z, a, b, c, d, e, f, g, h, i = cframe:GetComponents()
	return { x, y, z }, { a, b, c, d, e, f, g, h, i }
end

--[[ Return the axes of the model. Scenes contain turned meshes, so look for the
instance whose exported turn is known. Otherwise use the axes of the first mesh. ]]
local function model_axes(visuals, root)
	local known = DATA.reference
	for _, visual in visuals do
		local item = visual.mesh
		while known and item and item ~= root do
			local rest = string.sub(item.Name, #known[1] + 1)
			if string.sub(item.Name, 1, #known[1]) == known[1] and not string.match(rest, "^%d") then
				local _, frame = components(visual.mesh.CFrame)
				return multiply(frame, transpose(turns(known[2])[1]))
			end
			item = item.Parent
		end
	end
	local _, frame = components(visuals[1].mesh.CFrame)
	return frame
end

--[[ Measure in the axes of the model so that a moved or turned one fits. ]]
local function measure(visuals, root)
	local frame = model_axes(visuals, root)
	local inverse = transpose(frame)
	local layers = {}
	for _, visual in visuals do
		local position, rotation = components(visual.mesh.CFrame)
		local size = visual.mesh.Size
		local bounds = { -size.X / 2, -size.Y / 2, -size.Z / 2, size.X / 2, size.Y / 2, size.Z / 2 }
		local offset = moved(inverse, position, 1, ZERO)
		bounds = moved_bounds(multiply(inverse, rotation), bounds, 1, offset)
		layers[visual.layer] = merged(layers[visual.layer], bounds)
	end
	return layers, frame
end

local function attach(root, visuals, previous, found, frame)
	local r = multiply(frame, found.turn)
	local origin = moved(frame, found.offset, 1, ZERO)
	local folder = Instance.new("Folder")
	folder.Name = "Collisions"
	folder:SetAttribute("StudKit", true)
	local function add(class, name, center, scale, size)
		local p = moved(r, center, scale, origin)
		local part = Instance.new(class)
		part.Name = name
		part.Size = Vector3.new(size[1], size[2], size[3])
		part.CFrame = CFrame.new(p[1], p[2], p[3], r[1], r[2], r[3], r[4], r[5], r[6], r[7], r[8], r[9])
		part.Anchored = true
		part.CanCollide = true
		part.Transparency = 1
		part.CastShadow = false
		part.Parent = folder
	end
	for _, box in DATA.boxes do
		local size = { box[5] * found.scale, box[6] * found.scale, box[7] * found.scale }
		add("Part", box[1], { box[2], box[3], box[4] }, found.scale, size)
	end
	for _, ladder in DATA.ladders do
		local center, size = truss(ladder, found.scale)
		add("TrussPart", "ladder", center, 1, { TRUSS, size, TRUSS })
	end
	local repaired = { [true] = 0, [false] = 0 }
	for _, visual in visuals do
		local mesh = visual.mesh
		local surface = if visual.layer == "Glow" then broken_surface(mesh) else nil
		if surface then
			repaired[repair(mesh, surface, root)] += 1
		end
		mesh.Anchored = true
		mesh.CanCollide = false
		mesh.CanQuery = false
		mesh.CanTouch = false
		if visual.layer == "Glow" and GLOW_MATERIAL then
			mesh.Material = GLOW_MATERIAL
		end
	end
	--[[ Destroy would lock Parent, so detach the old folder to keep Undo possible. ]]
	for _, item in previous do
		item.Parent = nil
	end
	folder.Parent = root
	return repaired
end

local function main()
	if game:GetService("RunService"):IsRunning() then
		return complain("stop the playtest first. Changes made while it runs are lost.")
	end
	if YAW and YAW % 90 ~= 0 then
		return complain("YAW must be nil, 0, 90, 180 or 270.")
	end
	local selection = game:GetService("Selection"):Get()
	local root = selection[1]
	if #selection ~= 1 or not root:IsA("Model") or root:IsA("WorldRoot") then
		return complain("select exactly one Model, the top level of the imported " .. DATA.name .. ".")
	end

	local previous = {}
	for _, item in root:GetChildren() do
		if item.Name == "Collisions" then
			if not item:GetAttribute("StudKit") then
				return complain("the model already has its own Collisions. Rename or delete it, then run again.")
			end
			table.insert(previous, item)
		end
	end

	local visuals, ignored, named = find_visuals(root)
	if #visuals == 0 then
		return complain("no MeshPart in the selected Model. Import the GLB again without Merge Meshes.")
	end
	local measured, frame = measure(visuals, root)
	local layers = if named then DATA.layers else { All = merged_layers(DATA.layers) }
	for _, name in { "Stone", "Glow" } do
		if named and (layers[name] == nil) ~= (measured[name] == nil) then
			return complain(
				"the selection and the recipe do not have the same "
					.. name
					.. " meshes. Select the top-level Model of a complete import."
			)
		end
	end
	local found, matches = align(layers, measured, YAW)
	if not found and matches > 0 then
		return complain(
			"the import is turned and its bounds match several orientations. Import with "
				.. "World Forward set to Front and World Up set to Top, or set YAW in this script."
		)
	elseif not found then
		return complain(
			"the meshes do not match the exported bounds, so nothing changed. Measured "
				.. describe(extents(merged_layers(measured)))
				.. " studs, exported "
				.. describe(extents(merged_layers(DATA.layers)))
				.. ". Check that the model and this script come from the same export and were not stretched."
		)
	end
	for _, box in DATA.boxes do
		for axis = 5, 7 do
			local size = box[axis] * found.scale
			if size < 0.001 or size > 2048 then
				return complain("a box would leave the Part size range of 0.001 to 2048 studs. Check the import scale.")
			end
		end
	end

	for _, ladder in DATA.ladders do
		local _, size = truss(ladder, found.scale)
		if size > 512 then
			return complain("a ladder would need a TrussPart longer than 512 studs. Check the import scale.")
		end
	end

	local history = game:GetService("ChangeHistoryService")
	local recording = history:TryBeginRecording("StudKitCollisions", "Attach StudKit collisions")
	local ok, result = pcall(attach, root, visuals, previous, found, frame)
	if recording then
		local operation = Enum.FinishRecordingOperation
		history:FinishRecording(recording, if ok then operation.Commit else operation.Cancel)
	end
	if not ok then
		return complain("failed, use Undo if anything changed: " .. tostring(result))
	end

	local ladders = if #DATA.ladders > 0 then string.format(" and %d ladder(s)", #DATA.ladders) else ""
	print(
		string.format("StudKit: attached %d box(es)%s to %s at scale %.4g.", #DATA.boxes, ladders, root.Name, found.scale)
	)
	if not recording then
		print("StudKit: no separate undo recording was available, so Undo relies on the Command Bar's own.")
	end
	if result[true] > 0 then
		print(string.format("StudKit: replaced the broken emissive texture of %d glow mesh(es).", result[true]))
	end
	if result[false] > 0 then
		complain(
			string.format("%d glow mesh(es) lost their light in the upload and match no color of this ", result[false])
				.. "script. Their texture is back. Export and upload the model again with this script."
		)
	end
	if math.abs(found.scale - 1) > 0.001 then
		complain("the model is not at its exported size. Set Scale Unit to Studs unless this is intended.")
	end
	if not found.expected then
		complain("the import turned the meshes in an unusual way. Check the entrance and stairs.")
	elseif matches > 0 then
		complain("bounds alone also match another orientation. Check the entrance, or set YAW in this script.")
	end
	if not named then
		complain("mesh names do not end in Stone or Glow, so no glow material was set.")
	elseif ignored > 0 then
		complain(ignored .. " other MeshParts were ignored and left unchanged.")
	end
	return nil
end

main()
