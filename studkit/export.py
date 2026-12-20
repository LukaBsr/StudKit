import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

source, mode = sys.argv[sys.argv.index("--") + 1 :]
D = Path(source).parent
data = json.loads(Path(source).read_text(encoding="utf-8"))
name = data["name"]
palette = data["palette"]
glow = data["glow"]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def rgb(m):
    return [int(palette[m][i : i + 2], 16) for i in (0, 2, 4)]


def linear(m):
    return [(x / 255) ** 2.2 for x in rgb(m)]


materials = {}
for m in palette:
    mat = bpy.data.materials.new(m)
    mat.diffuse_color = (*linear(m), 1)
    mat.use_nodes = True
    sh = mat.node_tree.nodes.get("Principled BSDF")
    sh.inputs["Base Color"].default_value = mat.diffuse_color
    sh.inputs["Roughness"].default_value = 0.55
    if m in glow:
        sh.inputs["Emission Color"].default_value = mat.diffuse_color
        sh.inputs["Emission Strength"].default_value = 2.2
    materials[m] = mat
models = {name: []}
objects = {name: []}
if data["groups"]:
    col = bpy.data.collections.new(name)
    sc.collection.children.link(col)
    for layer, (v, f, c) in enumerate(data["groups"]):
        if not f:
            models[name].append([[], []])
            continue
        mesh = bpy.data.meshes.new(name + ("Glow" if layer else "Stone"))
        mesh.from_pydata([(x, -z, y) for x, y, z in v], [], f)
        for m in materials.values():
            mesh.materials.append(m)
        for face, m in zip(mesh.polygons, c):
            face.material_index = list(palette).index(m)
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj = bpy.data.objects.new(mesh.name, mesh)
        col.objects.link(obj)
        objects[name].append(obj)
        verts = [
            [round(x, 4), round(z, 4), round(-y, 4)]
            for x, y, z in [v.co for v in mesh.vertices]
        ]
        faces = [
            [i + 1 for i in p.vertices] + [p.material_index + 1] for p in mesh.polygons
        ]
        models[name].append([verts, faces])
    assert sum(len(f) for v, f in models[name]) == data["triangles"]
data = {"colors": [rgb(m) for m in palette], "models": models}
(D / "Shapes.json").write_text(json.dumps(data, separators=(",", ":")))


def look(o, p):
    o.rotation_euler = (Vector(p) - o.location).to_track_quat("-Z", "Y").to_euler()


pts = [v.co for o in objects[name] for v in o.data.vertices]
center = (
    sum(
        (Vector([fn(p[i] for p in pts) for i in range(3)]) for fn in (min, max)),
        Vector(),
    )
    / 2
)
radius = max((p - center).length for p in pts)
bpy.ops.object.camera_add(location=center + Vector((0.85, -2.85, 0.85)) * radius)
cam = bpy.context.object
sc.camera = cam
cam.data.type = "ORTHO"
cam.data.ortho_scale = radius * 2.7
cam.data.clip_end = max(1000, radius * 10)
look(cam, center)
world = bpy.data.worlds.new("Dusk")
sc.world = world
world.use_nodes = True
world.node_tree.nodes.get("Background").inputs[0].default_value = (
    0.042,
    0.029,
    0.092,
    1,
)
world.node_tree.nodes.get("Background").inputs[1].default_value = 0.65
for pos, power, tint, size in [
    ((-32, -48, 66), 78000, (1, 0.79, 0.64), 30),
    ((35, -22, 35), 37000, (0.54, 0.66, 1), 30),
    ((0, 21, 49), 95000, (0.74, 0.44, 1), 28),
]:
    bpy.ops.object.light_add(type="AREA", location=center + Vector(pos) * radius / 35)
    o = bpy.context.object
    o.data.energy = power * (radius / 35) ** 2
    o.data.color = tint
    o.data.shape = "DISK"
    o.data.size = size * radius / 35
    look(o, center)
bpy.ops.mesh.primitive_plane_add(
    size=radius * 30, location=(center.x, center.y, min(p.z for p in pts) - 0.03)
)
bpy.context.object.data.materials.append(materials["ink"])
sc.render.engine = "CYCLES"
sc.cycles.samples = 6
sc.cycles.use_denoising = True
sc.render.resolution_x = 1100
sc.render.resolution_y = 900
sc.render.resolution_percentage = 100
sc.render.filepath = str(D / (name + ".png"))
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.image_settings.file_format = "PNG"
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.wm.save_as_mainfile(filepath=str(D / (name + ".blend")))
if mode in ("all", "render"):
    bpy.ops.render.render(write_still=True)
if mode in ("all", "export"):
    # One shared palette, indexed by face. Each export has a solid and luminous mesh.
    tex = bpy.data.images.new("Palette", width=128, height=128, alpha=False)
    pixels = []
    for y in range(128):
        for x in range(128):
            m = list(palette)[min(len(palette) - 1, (y // 32) * 4 + x // 32)]
            pixels.extend([v / 255 for v in rgb(m)] + [1])
    tex.pixels = pixels
    tex.filepath_raw = str(D / "Palette.png")
    tex.file_format = "PNG"
    tex.save()
    paint = bpy.data.materials.new("Palette")
    paint.use_nodes = True
    nodes = paint.node_tree.nodes
    sample = nodes.new("ShaderNodeTexImage")
    sample.image = tex
    paint.node_tree.links.new(
        sample.outputs["Color"], nodes.get("Principled BSDF").inputs["Base Color"]
    )
    for name, parts in objects.items():
        bpy.ops.object.select_all(action="DESELECT")
        for obj in parts:
            obj.location = (0, 0, 0)
            obj.scale = (1, 1, 1)
            mesh = obj.data
            uv = mesh.uv_layers.new(name="Palette")
            for p in mesh.polygons:
                idx = p.material_index
                for j, k in enumerate(p.loop_indices):
                    dx, dy = [(0.26, 0.26), (0.74, 0.26), (0.5, 0.74)][j]
                    uv.data[k].uv = ((idx % 4 + dx) / 4, (idx // 4 + dy) / 4)
            mesh.materials.clear()
            mesh.materials.append(paint)
            obj.select_set(True)
        bpy.context.view_layer.objects.active = parts[0]
        bpy.ops.export_scene.fbx(
            filepath=str(D / (name + ".fbx")),
            use_selection=True,
            apply_unit_scale=True,
            axis_forward="-Z",
            axis_up="Y",
            bake_anim=False,
            path_mode="COPY",
            embed_textures=True,
        )
