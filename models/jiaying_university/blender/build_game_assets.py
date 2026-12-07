"""《嘉园飞驰》游戏资产：用 bpy 生成低模车辆与角色，导出 game/assets/game-assets.glb。

约定（Blender 坐标）：车头朝 +X，Z 向上，原点在地面中心；导出 glTF 后在 three 中车头仍朝 +X、Y 向上。
对象命名（游戏代码按名称查找）：
  veh_scooter / veh_car / veh_shuttle / veh_patrol   车辆根对象（空物体），子对象：
      <类型>_body ...、<类型>_wheel_fl/fr/rl/rr（绕自身 Y 轴转动）、patrol_light_red / patrol_light_blue
      car_paint 材质的颜色由游戏随机替换
  chr_student  角色根对象，子对象 chr_torso、chr_head、chr_arm_l/r（原点在肩）、chr_leg_l/r（原点在髋）
用法：/home/user/bpyenv/bin/python blender/build_game_assets.py [--render]
"""
import math, os, sys
import bpy, bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'game', 'assets')
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

MATS = {}
def mat(name, rgb, rough=0.6, metal=0.0, emit=None, alpha=1.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 3.0
    MATS[name] = m
    return m

def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

def obj_from_bm(name, bm, material, parent, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if smooth:
        for p in me.polygons: p.use_smooth = True
    me.materials.append(material)
    ob = bpy.data.objects.new(name, me); scene.collection.objects.link(ob)
    ob.location = loc; ob.parent = parent
    return ob

def box(name, size, center, material, parent, bevel=0.0, loc=(0, 0, 0)):
    """size = (sx, sy, sz)，center 为相对对象原点的盒子中心。"""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * size[0] + center[0]; v.co.y = v.co.y * size[1] + center[1]; v.co.z = v.co.z * size[2] + center[2]
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect='EDGES', profile=0.5)
    return obj_from_bm(name, bm, material, parent, loc)

def cyl(name, r, depth, material, parent, loc, axis='Y', seg=12):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    rot = {'Y': ('X', math.pi / 2), 'X': ('Y', math.pi / 2), 'Z': None}[axis]
    if rot:
        import mathutils
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=mathutils.Matrix.Rotation(rot[1], 3, rot[0]))
    return obj_from_bm(name, bm, material, parent, loc, smooth=True)

def sphere(name, r, material, parent, loc, scale=(1, 1, 1)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r)
    for v in bm.verts: v.co.x *= scale[0]; v.co.y *= scale[1]; v.co.z *= scale[2]
    return obj_from_bm(name, bm, material, parent, loc, smooth=True)

def root(name, x_offset):
    e = bpy.data.objects.new(name, None); scene.collection.objects.link(e)
    e.location = (0, x_offset, 0)        # 场景里横向排开，便于预览；导出后游戏按根对象克隆
    return e

TIRE = mat('tire', srgb('#1d1d1f'), 0.9)
RIM = mat('rim', srgb('#b8bcc2'), 0.35, 0.8)
GLASS = mat('glass', srgb('#2a3c4f'), 0.08, 0.2)
DARK = mat('trim_dark', srgb('#2b2d31'), 0.7)
HEAD = mat('headlight', srgb('#fff6d8'), 0.2, emit=srgb('#fff2c0'))
TAIL = mat('taillight', srgb('#c0262d'), 0.3, emit=srgb('#ff2020'))
SEAT = mat('seat', srgb('#3b3f46'), 0.8)

def wheels(prefix, parent, wb, track, r, w=0.22):
    for tag, x, y in (('fl', wb / 2, track / 2), ('fr', wb / 2, -track / 2), ('rl', -wb / 2, track / 2), ('rr', -wb / 2, -track / 2)):
        wh = cyl(f'{prefix}_wheel_{tag}', r, w, TIRE, parent, (x, y, r))
        cyl(f'{prefix}_rim_{tag}', r * 0.62, w + 0.02, RIM, wh, (0, 0, 0), seg=8)

def car_like(prefix, parent, paint, L=4.4, W=1.78):
    r = 0.33
    box(f'{prefix}_body', (L, W, 0.62), (0, 0, 0.36 + 0.31), paint, parent, bevel=0.12)
    box(f'{prefix}_cabin', (L * 0.42, W * 0.84, 0.55), (-0.15, 0, 0.98 + 0.27), paint, parent, bevel=0.1)
    box(f'{prefix}_glass', (L * 0.5, W * 0.87, 0.4), (-0.15, 0, 1.0 + 0.25), GLASS, parent, bevel=0.06)
    box(f'{prefix}_bumper_f', (0.12, W * 0.96, 0.22), (L / 2, 0, 0.45), DARK, parent, bevel=0.04)
    box(f'{prefix}_bumper_r', (0.12, W * 0.96, 0.22), (-L / 2, 0, 0.45), DARK, parent, bevel=0.04)
    for s in (1, -1):
        box(f'{prefix}_head_{"l" if s > 0 else "r"}', (0.06, 0.34, 0.14), (L / 2 + 0.01, s * W * 0.32, 0.78), HEAD, parent)
        box(f'{prefix}_tail_{"l" if s > 0 else "r"}', (0.06, 0.3, 0.14), (-L / 2 - 0.01, s * W * 0.33, 0.8), TAIL, parent)
    wheels(prefix, parent, L * 0.62, W * 0.86, r)

# ---------------------------------------------------------------- 小轿车
car = root('veh_car', 0)
car_like('car', car, mat('car_paint', srgb('#d23c3c'), 0.35, 0.3))

# ---------------------------------------------------------------- 保安巡逻车（白车身 + 蓝色腰线 + 警灯）
pat = root('veh_patrol', 3.5)
car_like('patrol', pat, mat('patrol_paint', srgb('#f2f3f5'), 0.35, 0.2), L=4.5, W=1.8)
box('patrol_stripe', (4.52, 1.83, 0.16), (0, 0, 0.72), mat('patrol_blue', srgb('#1f4fa8'), 0.4), pat)
box('patrol_lightbar', (0.3, 1.1, 0.1), (-0.15, 0, 1.58), DARK, pat)
box('patrol_light_red', (0.28, 0.5, 0.14), (-0.15, 0.27, 1.69), mat('beacon_red', srgb('#e02424'), 0.3, emit=srgb('#ff1a1a')), pat)
box('patrol_light_blue', (0.28, 0.5, 0.14), (-0.15, -0.27, 1.69), mat('beacon_blue', srgb('#2457e0'), 0.3, emit=srgb('#1a4dff')), pat)

# ---------------------------------------------------------------- 校园观光车（三排座、顶棚）
sh = root('veh_shuttle', 7.5)
WHITE = mat('shuttle_white', srgb('#f4f4ef'), 0.45); GREEN = mat('shuttle_green', srgb('#2f8f5b'), 0.45)
box('shuttle_chassis', (4.7, 1.55, 0.32), (0, 0, 0.42), GREEN, sh, bevel=0.06)
box('shuttle_hood', (0.9, 1.5, 0.45), (1.95, 0, 0.8), WHITE, sh, bevel=0.1)
box('shuttle_windshield', (0.06, 1.4, 0.7), (1.45, 0, 1.4), GLASS, sh)
box('shuttle_roof', (4.6, 1.6, 0.08), (0, 0, 2.15), WHITE, sh, bevel=0.03)
for x in (1.45, -2.25):
    for s in (1, -1): box(f'shuttle_pole_{x}_{s}', (0.06, 0.06, 1.55), (x, s * 0.72, 1.35), DARK, sh)
for k, x in enumerate((0.75, -0.35, -1.45)):
    box(f'shuttle_seat_{k}', (0.55, 1.4, 0.18), (x, 0, 0.75), SEAT, sh)
    box(f'shuttle_back_{k}', (0.1, 1.4, 0.55), (x - 0.3, 0, 1.05), SEAT, sh)
box('shuttle_head', (0.05, 1.0, 0.12), (2.41, 0, 0.85), HEAD, sh)
box('shuttle_tail', (0.05, 1.2, 0.1), (-2.36, 0, 0.55), TAIL, sh)
wheels('shuttle', sh, 3.1, 1.36, 0.3, 0.2)

# ---------------------------------------------------------------- 小电驴
sc = root('veh_scooter', 10.5)
SC = mat('scooter_paint', srgb('#7fd1c3'), 0.35, 0.1)
cyl('scooter_wheel_fl', 0.26, 0.09, TIRE, sc, (0.62, 0, 0.26))
cyl('scooter_wheel_rr', 0.26, 0.09, TIRE, sc, (-0.62, 0, 0.26))
box('scooter_deck', (0.9, 0.34, 0.12), (-0.05, 0, 0.36), SC, sc, bevel=0.04)
box('scooter_rear', (0.75, 0.38, 0.38), (-0.45, 0, 0.6), SC, sc, bevel=0.1)
box('scooter_seat', (0.6, 0.3, 0.1), (-0.4, 0, 0.84), SEAT, sc, bevel=0.04)
box('scooter_front', (0.18, 0.38, 0.75), (0.48, 0, 0.72), SC, sc, bevel=0.07)
box('scooter_bar', (0.06, 0.62, 0.05), (0.52, 0, 1.15), DARK, sc)
box('scooter_head', (0.05, 0.16, 0.1), (0.58, 0, 1.0), HEAD, sc)
box('scooter_box', (0.36, 0.36, 0.3), (-0.62, 0, 1.0), mat('delivery_box', srgb('#f2b21a'), 0.5), sc, bevel=0.03)

# ---------------------------------------------------------------- 学生（四肢原点在关节处，游戏里摆动）
st = root('chr_student', 13.5)
SKIN = mat('chr_skin', srgb('#e8c4a2'), 0.7); SHIRT = mat('chr_shirt', srgb('#3d7bd9'), 0.8)
PANTS = mat('chr_pants', srgb('#2d3444'), 0.8); HAIR = mat('chr_hair', srgb('#1c1a1a'), 0.8)
SHOE = mat('chr_shoe', srgb('#f0f0f0'), 0.6)
box('chr_torso', (0.24, 0.42, 0.56), (0, 0, 1.18), SHIRT, st, bevel=0.05)
head = sphere('chr_head', 0.13, SKIN, st, (0, 0, 1.6), (1, 1, 1.1))
sphere('chr_hair', 0.137, HAIR, head, (-0.015, 0, 0.04), (1, 1, 0.75))
box('chr_bag', (0.16, 0.32, 0.36), (-0.2, 0, 1.2), mat('chr_bag', srgb('#e2573b'), 0.7), st, bevel=0.04)
for s, tag in ((1, 'l'), (-1, 'r')):
    arm = box(f'chr_arm_{tag}', (0.1, 0.1, 0.56), (0, 0, -0.26), SHIRT, st, bevel=0.03, loc=(0, s * 0.27, 1.43))
    sphere(f'chr_hand_{tag}', 0.055, SKIN, arm, (0, 0, -0.56))
    leg = box(f'chr_leg_{tag}', (0.14, 0.15, 0.86), (0, 0, -0.43), PANTS, st, bevel=0.03, loc=(0, s * 0.1, 0.9))
    box(f'chr_shoe_{tag}', (0.24, 0.13, 0.08), (0.04, 0, -0.86), SHOE, leg)

# ---------------------------------------------------------------- 自检、导出、预览
tri = {}
for ob in scene.objects:
    if ob.type != 'MESH': continue
    r = ob
    while r.parent: r = r.parent
    tri[r.name] = tri.get(r.name, 0) + sum(len(p.vertices) - 2 for p in ob.data.polygons)
print('三角面：', tri)
assert all(n < 3000 for n in tri.values()), tri

glb = os.path.join(OUT, 'game-assets.glb')
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_apply=True, export_yup=True)
print('导出', glb, '%.0f KB' % (os.path.getsize(glb) / 1024))

if '--render' in sys.argv:
    world = bpy.data.worlds.new('w'); scene.world = world; world.use_nodes = True
    world.node_tree.nodes['Background'].inputs['Color'].default_value = (0.75, 0.82, 0.92, 1)
    world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.9
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=30)
    obj_from_bm('ground', bm, mat('ground', srgb('#9aa39a'), 0.9), None)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
    sun.data.energy = 4; sun.rotation_euler = (math.radians(50), 0, math.radians(30))
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam)
    cam.data.lens = 32
    cam.location = (11, -5.5, 5.5)
    import mathutils
    d = mathutils.Vector((0, 6.6, 0.6)) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 48; scene.cycles.device = 'CPU'
    scene.render.resolution_x, scene.render.resolution_y = 1400, 560
    scene.render.filepath = os.path.join(OUT, 'preview.png')
    bpy.ops.render.render(write_still=True)
    print('预览', scene.render.filepath)
