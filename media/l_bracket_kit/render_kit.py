"""产品资料包渲染：透明背景产品图（带阴影）+ 360° 旋转帧。
运行：
  blender -b -P render_kit.py -- stills    <stl> <输出目录>
  blender -b -P render_kit.py -- turntable <stl> <输出目录>
环境变量：SAMPLES（采样数）、FRAMES（旋转帧数，默认 96）
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

mode, stl, outdir = sys.argv[sys.argv.index("--") + 1:][:3]
stl, outdir = os.path.abspath(stl), os.path.abspath(outdir)
os.makedirs(outdir, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ---------- 模型 ----------
try:
    bpy.ops.wm.stl_import(filepath=stl)
except AttributeError:
    bpy.ops.import_mesh.stl(filepath=stl)
obj = bpy.context.selected_objects[0]
bpy.context.view_layer.objects.active = obj
# 直接变换网格数据：mm -> 场景单位（×0.01），并把包围盒中心移到原点
obj.data.transform(Matrix.Scale(0.01, 4))
xs, ys, zs = zip(*(v.co for v in obj.data.vertices))
center = Vector(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2))
obj.data.transform(Matrix.Translation(-center))
dims = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
obj.location = (0, 0, dims[2] / 2)  # 底面贴地，绕自身中心旋转
bpy.ops.object.shade_smooth()
if hasattr(obj.data, "use_auto_smooth"):
    obj.data.use_auto_smooth = True
    obj.data.auto_smooth_angle = math.radians(30)

mat = bpy.data.materials.new("Al")
mat.use_nodes = True
b = mat.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.78, 0.80, 0.83, 1)
b.inputs["Metallic"].default_value = 0.85
b.inputs["Roughness"].default_value = 0.32
obj.data.materials.append(mat)

# ---------- 阴影接收地面（透明背景下只保留阴影） ----------
bpy.ops.mesh.primitive_plane_add(size=20)
ground = bpy.context.object
ground.is_shadow_catcher = True

# ---------- 灯光 / 环境 ----------
for loc, energy, size in [((2, -2, 3), 120, 2), ((-3, -1, 1.5), 40, 3), ((0.5, 3, 2), 60, 2)]:
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.data.energy, L.data.size = energy, size
    L.rotation_euler = (Vector((0, 0, 0.25)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
world = bpy.data.worlds.new("W")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.9, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.15

# ---------- 相机 ----------
diag = sum(d * d for d in dims) ** 0.5
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.lens = 50
scene.camera = cam


def aim(azim_deg, elev_deg, dist_factor=1.0):
    """azim: 绕 Z 的方位角（45 = 原来的前右方），elev: 仰角。"""
    d = 2.12 * diag * dist_factor  # 与 cad/l_bracket/render.py 的取景一致
    a, e = math.radians(azim_deg), math.radians(elev_deg)
    cam.location = (d * math.cos(e) * math.cos(a), d * math.cos(e) * math.sin(a), d * math.sin(e))
    target = Vector((0, 0, 0.45 * dims[2]))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()


# ---------- 渲染设置 ----------
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.use_denoising = False  # Ubuntu 的 Blender 没有编译 OpenImageDenoise
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.view_settings.view_transform = "Filmic"

if mode == "stills":
    scene.cycles.samples = int(os.environ.get("SAMPLES", 96))
    scene.render.resolution_x = scene.render.resolution_y = 1600
    scene.render.resolution_percentage = int(os.environ.get("RES_PCT", 100))
    shots = {"hero": (42, 28, 1.0), "front": (100, 20, 1.0), "top": (60, 55, 1.05)}
    for name, (az, el, f) in shots.items():
        aim(az, el, f)
        scene.render.filepath = os.path.join(outdir, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        print("rendered", name)
elif mode == "turntable":
    n = int(os.environ.get("FRAMES", 96))
    scene.cycles.samples = int(os.environ.get("SAMPLES", 24))
    scene.render.resolution_x, scene.render.resolution_y = 1280, 720
    scene.render.resolution_percentage = int(os.environ.get("RES_PCT", 100))
    aim(42, 22, 1.4)
    scene.frame_start, scene.frame_end = 1, n
    obj.rotation_euler = (0, 0, 0)
    obj.keyframe_insert("rotation_euler", index=2, frame=1)
    obj.rotation_euler = (0, 0, 2 * math.pi)  # 第 n+1 帧 = 360°（不渲染），保证循环无缝
    obj.keyframe_insert("rotation_euler", index=2, frame=n + 1)
    for fc in obj.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
    scene.render.filepath = os.path.join(outdir, "f_")
    scene.render.use_overwrite = False  # 已存在的帧跳过：中断后重跑只补缺的帧
    bpy.ops.render.render(animation=True)
    print("rendered turntable", n)
