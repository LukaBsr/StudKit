--[[ Small stand-ins for the Studio API used by studkit/attach.luau. They only
check property names and record values. They do not reproduce the engine. ]]

local PART = "Name Parent Size CFrame Anchored CanCollide CanQuery CanTouch Transparency CastShadow Material"
local CLASSES = {
	Part = { PART, "BasePart PVInstance" },
	TrussPart = { PART, "BasePart PVInstance" },
	MeshPart = { PART .. " TextureID Color", "BasePart PVInstance" },
	SurfaceAppearance = { "Name Parent ColorMapContent EmissiveMaskContent", "" },
	Folder = { "Name Parent", "" },
	Model = { "Name Parent", "PVInstance" },
	Workspace = { "Name Parent", "Model WorldRoot PVInstance" },
}
local METHODS = {}
local STATE = setmetatable({}, { __mode = "k" })

function METHODS.IsA(self, class)
	local actual = STATE[self].class
	return actual == class or table.find(string.split(CLASSES[actual][2], " "), class) ~= nil
end

function METHODS.GetChildren(self)
	return table.clone(STATE[self].children)
end

function METHODS.FindFirstChildOfClass(self, class)
	for _, child in STATE[self].children do
		if STATE[child].class == class then
			return child
		end
	end
	return nil
end

function METHODS.GetDescendants(self)
	local result = {}
	for _, child in STATE[self].children do
		table.insert(result, child)
		for _, item in child:GetDescendants() do
			table.insert(result, item)
		end
	end
	return result
end

function METHODS.SetAttribute(self, name, value)
	STATE[self].attributes[name] = value
end

function METHODS.GetAttribute(self, name)
	return STATE[self].attributes[name]
end

local META = {}

function META.__index(self, key)
	if METHODS[key] then
		return METHODS[key]
	end
	local state = STATE[self]
	assert(table.find(string.split(CLASSES[state.class][1], " "), key), "unknown property " .. key)
	return state.values[key]
end

function META.__newindex(self, key, value)
	local state = STATE[self]
	assert(table.find(string.split(CLASSES[state.class][1], " "), key), "unknown property " .. key)
	assert(FAIL ~= key and FAIL ~= state.class .. "." .. key, "simulated failure")
	if state.class == "TrussPart" and key == "Size" then
		--[[ The Roblox reference allows 2 by 2 by an even length up to 512. ]]
		assert(value.X == 2 and value.Z == 2, "truss section")
		assert(value.Y % 2 == 0 and value.Y >= 2 and value.Y <= 512, "truss length")
	end
	if key == "Parent" then
		local old = state.values.Parent
		if old then
			local siblings = STATE[old].children
			table.remove(siblings, table.find(siblings, self))
		end
		if value then
			table.insert(STATE[value].children, self)
		end
	end
	state.values[key] = value
end

Instance = {
	new = function(class)
		assert(CLASSES[class], "unknown class " .. class)
		local item = setmetatable({}, META)
		STATE[item] = { class = class, values = { Name = class }, children = {}, attributes = {} }
		return item
	end,
}

Vector3 = {
	new = function(x, y, z)
		return { X = x, Y = y, Z = z }
	end,
}

CFrame = {
	new = function(...)
		local values = { ... }
		assert(#values == 12)
		return {
			GetComponents = function()
				return table.unpack(values)
			end,
		}
	end,
}

Color3 = {
	fromRGB = function(r, g, b)
		return string.format("%d,%d,%d", r, g, b)
	end,
}

local function names(prefix)
	return setmetatable({}, {
		__index = function(_, key)
			return prefix .. key
		end,
	})
end

Enum = { Material = names("Material."), FinishRecordingOperation = names("") }

local selected = {}
RUNNING, RECORDING, FAIL = false, "recording", nil
local services = {
	RunService = {
		IsRunning = function()
			return RUNNING
		end,
	},
	Selection = {
		Get = function()
			return selected
		end,
	},
	ChangeHistoryService = {
		TryBeginRecording = function(_, name)
			print("begin", name)
			return RECORDING
		end,
		FinishRecording = function(_, identifier, operation)
			assert(identifier == "recording")
			print("finish", operation)
		end,
	},
}

game = {
	GetService = function(_, name)
		return assert(services[name], "unknown service " .. name)
	end,
}

function warn(message)
	print("warn", message)
end

function select_items(...)
	selected = { ... }
end

--[[ Build the documented GLB hierarchy, a Model with one MeshPart per node. The
optional group is the empty node of one scene instance. ]]
function import(name, meshes)
	local root = Instance.new("Model")
	root.Name = name
	local groups = {}
	for _, item in meshes do
		if item.group and not groups[item.group] then
			local group = Instance.new("Model")
			group.Name = item.group
			group.Parent = root
			groups[item.group] = group
		end
		local node = Instance.new("Model")
		node.Name = item[1] .. "_Node"
		node.Parent = groups[item.group] or root
		local mesh = Instance.new("MeshPart")
		mesh.Name = item[1]
		mesh.Size = Vector3.new(item[2], item[3], item[4])
		mesh.CFrame = CFrame.new(table.unpack(item, 5))
		mesh.Material = "Material.Plastic"
		mesh.TextureID = ""
		mesh.Color = "gray"
		mesh.Parent = node
	end
	select_items(root)
	return root
end

--[[ Give every glow mesh the surface that an import or an upload creates. ]]
function add_surfaces(root, mask)
	for _, item in root:GetDescendants() do
		if item:IsA("MeshPart") and string.match(item.Name, "Glow") then
			local surface = Instance.new("SurfaceAppearance")
			surface.ColorMapContent = { Uri = "rbxassetid://123456789" }
			surface.EmissiveMaskContent = { Uri = mask }
			surface.Parent = item
		end
	end
end

function dump(root)
	for _, item in root:GetDescendants() do
		if item:IsA("BasePart") then
			local size = item.Size
			print(
				if item:IsA("MeshPart") then "mesh" elseif item:IsA("TrussPart") then "truss" else "box",
				item.Name,
				item.Parent.Name,
				table.concat({ size.X, size.Y, size.Z, item.CFrame:GetComponents() }, " "),
				item.Anchored,
				item.CanCollide,
				item.CanQuery,
				item.CanTouch,
				item.Transparency,
				item.Material,
				if item:IsA("MeshPart") then item.TextureID else nil,
				if item:IsA("MeshPart") then item.Color else nil,
				item:FindFirstChildOfClass("SurfaceAppearance") ~= nil
			)
		end
	end
end
