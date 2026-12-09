"""用 Blender 后台模式渲染 STL 预览图。
运行：blender -b -P render.py -- l_bracket.stl preview.png
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
stl, out = argv[0], argv[1]

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# 导入 STL（Blender 4.x 新导入器，旧版回退）
try:
    bpy.ops.wm.stl_import(filepath=stl)
except AttributeError:
    bpy.ops.import_mesh.stl(filepath=stl)
obj = bpy.context.selected_objects[0]
obj.scale = (0.01, 0.01, 0.01)  # mm -> 场景单位（模型约 0.6）
bpy.context.view_layer.update()
bpy.ops.object.shade_auto_smooth() if hasattr(bpy.ops.object, "shade_auto_smooth") else None

# 居中
bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
center = sum(bb, Vector()) / 8
obj.location -= Vector((center.x, center.y, min(v.z for v in bb)))

# 铝合金材质
mat = bpy.data.materials.new("Al")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.78, 0.80, 0.83, 1)
bsdf.inputs["Metallic"].default_value = 0.85
bsdf.inputs["Roughness"].default_value = 0.35
obj.data.materials.append(mat)

# 地面
bpy.ops.mesh.primitive_plane_add(size=20)
ground = bpy.context.object
gm = bpy.data.materials.new("Ground")
gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
ground.data.materials.append(gm)

# 灯光
for loc, energy, size in [((3, -3, 4), 600, 3), ((-4, -1, 2), 200, 4), ((0, 4, 3), 250, 3)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.data.energy, L.data.size = energy, size
    L.rotation_euler = (Vector((0, 0, 0.25)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

# 世界光
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6

# 相机：从前右上方看，能同时看到两组沉头孔和加强筋
bpy.ops.object.camera_add(location=(1.35, 1.25, 1.0))
cam = bpy.context.object
cam.rotation_euler = (Vector((0, 0, 0.2)) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 50
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.samples = 96
scene.cycles.device = "CPU"
scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
scene.view_settings.view_transform = "Standard"
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("rendered", out)
