"""用 Blender 后台模式渲染 STL 预览图。
运行：blender -b -P render.py -- l_bracket.stl preview.png
"""
import math
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
import os

stl, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])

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
bpy.context.view_layer.objects.active = obj
bpy.ops.object.shade_smooth()
if hasattr(obj.data, "use_auto_smooth"):  # Blender < 4.1
    obj.data.use_auto_smooth = True
    obj.data.auto_smooth_angle = math.radians(30)
else:  # Blender >= 4.1
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(30))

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
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.57, 0.6, 1)
gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
ground.data.materials.append(gm)

# 灯光
for loc, energy, size in [((2, -2, 3), 120, 2), ((-3, -1, 1.5), 40, 3), ((0.5, 3, 2), 60, 2)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.data.energy, L.data.size = energy, size
    L.rotation_euler = (Vector((0, 0, 0.25)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

# 世界光
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.9, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.15

# 相机：从前右上方看，能同时看到两组沉头孔和加强筋
# 按模型对角线缩放相机距离，镜头对准半高处
dims = [max(v[i] for v in bb) - min(v[i] for v in bb) for i in range(3)]
k = 1.05 * (sum(d * d for d in dims) ** 0.5) / 0.877  # 0.877 = 40x60x50 mm 模型的对角线
bpy.ops.object.camera_add(location=(1.15 * k, 1.05 * k, 0.85 * k))
cam = bpy.context.object
cam.rotation_euler = (Vector((0, 0, 0.45 * dims[2])) - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.lens = 50
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.samples = int(os.environ.get("SAMPLES", 256))
scene.cycles.use_denoising = False  # Ubuntu 的 Blender 没有编译 OpenImageDenoise
scene.cycles.device = "CPU"
scene.render.resolution_x, scene.render.resolution_y = 1600, 1200
scene.render.resolution_percentage = int(os.environ.get("RES_PCT", 100))
scene.view_settings.view_transform = "Filmic"
scene.render.filepath = out
bpy.ops.render.render(write_still=True)
print("rendered", out)
