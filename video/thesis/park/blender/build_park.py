"""阳明公园精细三维模型（Blender）。

在无界面的 Blender Python 模块（bpy 4.5）中建模，输出：
  yangming-park-detail.blend   Blender 工程（纹理已打包）
  yangming-park-detail.glb     网页查看器与交互式 PPT 使用
  preview-*.png                Cycles 预览渲染（加 --render）

用法（需要 Python 3.11 + `pip install bpy==4.5.* numpy pillow`）：
  python build_park.py [--render]

数据来源与依据（详见 README）：
  - 地形：Copernicus GLO-30 DEM（../park-data.js，30 m 插值并平滑）
  - 平面位置：Esri World Imagery 影像（textures/aerial.jpg，约 0.5 m）上量取，与 OSM 要素核对
  - 天梯：666 级，水平投影长 213 m，宽 12 m，级高 15 cm（百度百科“阳明公园”词条，经搜索摘要）；
    影像上量得中心线水平长约 214 m，可见 5 处平台，与削坡阶地（马道）位置一致
坐标：Blender 原点 = 王阳明雕像（本地坐标 725.5 E, 613.0 N），X 向东、Y 向北、Z 向上（米），
      Z = 0 对应海拔 252 m（EGM2008，广场平台高程，取自 DEM）。
"""
import json, math, os, random, sys
import numpy as np
import bpy, bmesh
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
PARK = os.path.dirname(HERE)
TEX = os.path.join(HERE, 'textures')
RENDER = '--render' in sys.argv
random.seed(7); rng = np.random.default_rng(7)

# ---------------------------------------------------------------- 参数
OX, OY, Z0 = 725.5, 613.0, 252.0          # 原点（本地米制坐标）与基准高程
T = 252.0                                  # 广场、观景长廊、天梯顶的高程
EXT = (250.0, 1000.0, 300.0, 900.0)        # 模型范围 x0 x1 y0 y1（本地坐标，与 aerial.jpg 一致）
GRID = 2.5                                 # 地形网格间距（m）
# 天梯（影像量取的中心线：顶端在广场西侧观景长廊南端，底端在县城一侧道路）
ST_TOP, ST_BOT = (594.5, 564.4), (392.2, 635.5)
N_STEPS, RISE, FLIGHTS, LANDING = 666, 0.15, 6, 3.0
ST_WIDTH, KERB = 12.0, 1.2                 # 总宽 12 m，两侧各 1.2 m 侧墙（假设），踏步净宽 9.6 m
# 假设值（资料与影像都无法确定）：
ASSUME = {
    '博物馆层数与高度': '主馆两层（重檐），南北配楼一层；檐口 6–11.5 m',
    '屋顶': '灰瓦庑殿顶（影像上为灰色四坡顶），起翘与屋脊造型为示意',
    '雕像': '站姿，青铜，像高约 5 m，面向西（天梯方向），造型为示意',
    '天梯侧墙': '两侧 1.2 m 宽、高出踏步 0.6 m 的花岗岩侧墙',
    '树木': '由影像中的树冠颜色自动布设，树种、树高为示意',
}

# ---------------------------------------------------------------- 数据
src = open(os.path.join(PARK, 'park-data.js'), encoding='utf-8').read()
D = json.loads(src[src.index('{'):src.rstrip().rstrip(';').rindex('}') + 1])
HG = np.array(D['heights'], float).reshape(D['rows'], D['cols'])[::-1]   # 行 0 = 南
MW, MH = D['size']
feat = lambda kind, name='': next(f for f in D['features'] if f['kind'] == kind and name in f['name'])
PARK_POLY = np.array(feat('park', '东山岭')['pts'])

def dem(x, y):
    c = np.clip(x / D['step'], 0, D['cols'] - 1.001); r = np.clip(y / D['step'], 0, D['rows'] - 1.001)
    i, j = r.astype(int), c.astype(int); fr, fc = r - i, c - j
    return (HG[i, j] * (1 - fc) * (1 - fr) + HG[i, j + 1] * fc * (1 - fr) +
            HG[i + 1, j] * (1 - fc) * fr + HG[i + 1, j + 1] * fc * fr)

# ---------------------------------------------------------------- 几何工具
def poly_inside(px, py, poly):
    inside = np.zeros(px.shape, bool); n = len(poly)
    for k in range(n):
        x1, y1 = poly[k]; x2, y2 = poly[(k + 1) % n]
        cond = ((y1 > py) != (y2 > py)) & (px < (x2 - x1) * (py - y1) / (y2 - y1 + 1e-12) + x1)
        inside ^= cond
    return inside

def poly_dist(px, py, poly):
    d = np.full(px.shape, np.inf); n = len(poly)
    for k in range(n):
        ax, ay = poly[k]; bx, by = poly[(k + 1) % n]
        vx, vy = bx - ax, by - ay
        t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy + 1e-12), 0, 1)
        d = np.minimum(d, np.hypot(px - ax - t * vx, py - ay - t * vy))
    return d

def feather(px, py, poly, width):
    """多边形内为 1，向外 width 米内平滑降到 0。"""
    inside = poly_inside(px, py, poly)
    k = np.clip(1 - poly_dist(px, py, poly) / width, 0, 1)
    return np.where(inside, 1.0, k * k * (3 - 2 * k))

# 天梯坐标系：s 沿天梯自顶向下（水平米），t 为横向偏移
U = np.array(ST_BOT) - np.array(ST_TOP); L_ST = float(np.hypot(*U)); U /= L_ST
V = np.array([-U[1], U[0]])
RUN = (L_ST - (FLIGHTS - 1) * LANDING) / N_STEPS
PER = N_STEPS // FLIGHTS; L_F = PER * RUN; H_F = PER * RISE; CYCLE = L_F + LANDING

def drop(s):
    """天梯（及其所在削坡）自顶端向下的高差：6 跑台阶，中间 5 个平台。"""
    s = np.clip(np.asarray(s, float), 0, L_ST)
    k = np.minimum(s // CYCLE, FLIGHTS - 1); u = s - k * CYCLE
    return k * H_F + np.minimum(u, L_F) / L_F * H_F

def st_xy(s, t):
    return ST_TOP[0] + U[0] * s + V[0] * t, ST_TOP[1] + U[1] * s + V[1] * t

# 削坡（天梯所在的阶地坡面）范围：影像上量取
SLOPE_POLY = np.array([(519, 816), (644, 710), (596, 556), (463, 508), (372, 375), (330, 401), (388, 636)], float)

def B(x, y, z):  # 本地坐标 → Blender 坐标
    return (x - OX, y - OY, z - Z0)

# ---------------------------------------------------------------- Blender 工具
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
COLL = {}
def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name); scene.collection.children.link(c); COLL[name] = c
    return COLL[name]

def mesh_obj(name, verts, faces, mat=None, uv=None, collection='公园', smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    if uv is not None:
        lay = me.uv_layers.new(name='UVMap')
        for loop in me.loops:
            lay.data[loop.index].uv = uv[loop.vertex_index]
    me.validate(); me.update()
    if smooth: me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    if mat: me.materials.append(mat)
    coll(collection).objects.link(ob)
    return ob

def material(name, color, rough=0.8, metal=0.0, image=None, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if image:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(image)
        m.node_tree.links.new(t.outputs['Color'], p.inputs['Base Color'])
    return m

def box(name, x0, x1, y0, y1, z0, z1, mat, collection='公园', fit=False):
    """长方体。每个面单独 UV：fit=True 时每面铺满一张纹理（格扇窗），否则按每 2 m 重复。"""
    c = [B(x0, y0, z0), B(x1, y0, z0), B(x1, y1, z0), B(x0, y1, z0),
         B(x0, y0, z1), B(x1, y0, z1), B(x1, y1, z1), B(x0, y1, z1)]
    quads = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    v, f, uv = [], [], []
    for q in quads:
        p = [np.array(c[k]) for k in q]
        e1, e2 = p[1] - p[0], p[3] - p[0]
        l1, l2 = np.linalg.norm(e1), np.linalg.norm(e2)
        for k, (a, b) in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            v.append(tuple(p[k])); uv.append((a, b) if fit else (a * l1 / 2, b * l2 / 2))
        f.append(tuple(range(len(v) - 4, len(v))))
    return mesh_obj(name, v, f, mat, uv, collection)

def join(objs, name):
    objs = [o for o in objs if o]
    with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs, selected_objects=objs):
        bpy.ops.object.join()
    objs[0].name = name; objs[0].data.name = name
    return objs[0]

def flat_poly(name, pts, z, mat, scale=3.0, collection='公园'):
    """平面多边形（凸或简单多边形），UV 为平面投影（每 scale 米重复一次）。"""
    v = [B(x, y, z) for x, y in pts]
    uv = [(x / scale, y / scale) for x, y in pts]
    return mesh_obj(name, v, [list(range(len(pts)))], mat, uv, collection)

def strip(name, line, width, z, mat, scale=3.0, collection='公园'):
    """沿折线的条带（园路）。"""
    line = np.array(line, float); L, R = [], []
    for i, p in enumerate(line):
        a = line[max(i - 1, 0)]; b = line[min(i + 1, len(line) - 1)]
        d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]]) * width / 2
        L.append(p + n); R.append(p - n)
    pts = L + R[::-1]; n = len(line)
    v = [B(x, y, z) for x, y in pts]; uv = [(x / scale, y / scale) for x, y in pts]
    faces = [(i, i + 1, 2 * n - 2 - i, 2 * n - 1 - i) for i in range(n - 1)]
    return mesh_obj(name, v, faces, mat, uv, collection)

def ellipse(cx, cy, a, b, n=128, a0=0, a1=2 * math.pi):
    return [(cx + a * math.cos(a0 + (a1 - a0) * k / n), cy + b * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + 1)]

# ---------------------------------------------------------------- 程序纹理（PIL 生成，便于导出 GLB）
os.makedirs(TEX, exist_ok=True)
def save_tex(img, name):
    p = os.path.join(TEX, name); img.save(p, quality=88); return p

def tex_slabs(name, base, var, joint, n=5, size=512, stagger=False):
    im = Image.new('RGB', (size, size), joint); d = ImageDraw.Draw(im); c = size / n
    for r in range(n):
        off = (c / 2 if stagger and r % 2 else 0)
        for k in range(-1, n + 1):
            g = base + rng.integers(-var, var + 1)
            x0 = k * c + off
            d.rectangle([x0 + 2, r * c + 2, x0 + c - 2, r * c + c - 2], fill=(g, g - 2, g - 6))
    noise = Image.effect_noise((size, size), 18).convert('RGB')
    return save_tex(Image.blend(im, noise, 0.08).filter(ImageFilter.GaussianBlur(0.6)), name)

def tex_plaza(name, size=2048, r_out=28.5, r_in=10.5):
    """中心圆形广场：同心圆铺装 + 8 条放射缝（影像上可见）。"""
    im = Image.new('RGB', (size, size), (196, 194, 188)); d = ImageDraw.Draw(im)
    s = size / (2 * r_out); c = size / 2
    for r in np.arange(r_in, r_out, 1.2):
        d.ellipse([c - r * s, c - r * s, c + r * s, c + r * s], outline=(150, 148, 142), width=3)
    for k in range(64):
        a = k * math.pi / 32; w = 7 if k % 8 == 0 else 2
        d.line([(c + r_in * s * math.cos(a), c + r_in * s * math.sin(a)),
                (c + r_out * s * math.cos(a), c + r_out * s * math.sin(a))], fill=(120, 118, 112) if k % 8 == 0 else (160, 158, 152), width=w)
    noise = Image.effect_noise((size, size), 22).convert('RGB')
    return save_tex(Image.blend(im, noise, 0.07), name)

def tex_noise(name, rgb, amp=20, size=512, blur=1.0):
    base = Image.new('RGB', (size, size), rgb)
    noise = Image.effect_noise((size, size), amp).convert('RGB').filter(ImageFilter.GaussianBlur(blur))
    return save_tex(Image.blend(base, noise, 0.12), name)

def tex_tiles(name, size=512):
    """灰瓦（筒瓦）纹理：竖向瓦垄。"""
    im = Image.new('RGB', (size, size), (70, 76, 82)); d = ImageDraw.Draw(im)
    for k in range(16):
        x = k * size / 16
        d.rectangle([x + 4, 0, x + size / 16 - 6, size], fill=(92, 98, 104))
        d.line([(x + size / 32, 0), (x + size / 32, size)], fill=(108, 114, 120), width=3)
    for r in range(0, size, 32): d.line([(0, r), (size, r)], fill=(62, 66, 72), width=2)
    return save_tex(im, name)

def tex_lattice(name, size=256):
    """木格扇窗/门：深红褐色框 + 方格棂。"""
    im = Image.new('RGB', (size, size), (58, 30, 24)); d = ImageDraw.Draw(im)
    d.rectangle([12, 12, size - 12, size - 12], fill=(32, 22, 20))
    for k in range(1, 8):
        p = 12 + k * (size - 24) / 8
        d.line([(p, 12), (p, size - 12)], fill=(120, 60, 40), width=5); d.line([(12, p), (size - 12, p)], fill=(120, 60, 40), width=5)
    return save_tex(im, name)

M = {
    'aerial':  material('航拍影像', (1, 1, 1), 0.95, image=os.path.join(TEX, 'aerial.jpg')),
    'skirt':   material('地形侧面', (0.36, 0.28, 0.2), 1.0),
    'granite': material('花岗岩', (1, 1, 1), 0.7, image=tex_slabs('granite.jpg', 182, 14, (120, 118, 112), 5, stagger=True)),
    'paving':  material('广场铺装', (1, 1, 1), 0.75, image=tex_slabs('paving.jpg', 200, 10, (150, 148, 142), 6)),
    'plaza':   material('中心广场', (1, 1, 1), 0.75, image=tex_plaza('plaza.jpg')),
    'road':    material('园路', (1, 1, 1), 0.85, image=tex_noise('concrete.jpg', (176, 174, 168))),
    'kerb':    material('侧墙', (1, 1, 1), 0.7, image=tex_slabs('kerb.jpg', 160, 12, (110, 108, 104), 3)),
    'soil':    material('花坛土', (0.24, 0.2, 0.15), 1.0),
    'shrub':   material('灌木', (0.13, 0.27, 0.1), 0.9),
    'wall':    material('白粉墙', (0.88, 0.86, 0.8), 0.9),
    'column':  material('朱漆柱', (0.45, 0.1, 0.07), 0.6),
    'window':  material('格扇', (1, 1, 1), 0.7, image=tex_lattice('lattice.jpg')),
    'roof':    material('灰瓦', (1, 1, 1), 0.65, image=tex_tiles('tiles.jpg')),
    'ridge':   material('屋脊', (0.2, 0.21, 0.22), 0.6),
    'base':    material('台基', (0.62, 0.6, 0.56), 0.8),
    'bronze':  material('青铜', (0.32, 0.22, 0.13), 0.45, 0.85),
    'plinth':  material('雕像基座', (0.5, 0.48, 0.45), 0.6),
    'plaque':  material('题字石', (0.12, 0.12, 0.12), 0.4),
    'trunk':   material('树干', (0.25, 0.18, 0.12), 1.0),
    'leaf1':   material('树冠深', (0.09, 0.2, 0.07), 0.9),
    'leaf2':   material('树冠浅', (0.17, 0.3, 0.1), 0.9),
    'pine':    material('松针', (0.07, 0.16, 0.08), 0.9),
}

# ---------------------------------------------------------------- 1. 地形
x0, x1, y0, y1 = EXT
xs = np.arange(x0, x1 + 1e-6, GRID); ys = np.arange(y0, y1 + 1e-6, GRID)
X, Y = np.meshgrid(xs, ys)
Hh = dem(X, Y)
# (a) 公园平台整平到 T（OSM 公园边界，外缘 15 m 过渡）
PLATFORM = [PARK_POLY, np.array([(785, 540), (836, 540), (836, 668), (785, 668)], float),
            np.array([(597.4, 554.6), (614.7, 554.6), (659.5, 703.5), (646.5, 704.9)], float)]
wp = np.max([feather(X, Y, p, 15) for p in PLATFORM], axis=0)
Hh = Hh * (1 - wp) + T * wp
# (b) 削坡：按天梯同一剖面（6 级坡面 + 5 级马道）降坡，外缘 20 m 过渡
S_ = (X - ST_TOP[0]) * U[0] + (Y - ST_TOP[1]) * U[1]
slope_h = T - drop(S_)
w = feather(X, Y, SLOPE_POLY, 20) * (S_ > -5)
Hh = Hh * (1 - w) + slope_h * w
# (c) 天梯槽：台阶下方地面略低于踏步
Tt = (X - ST_TOP[0]) * V[0] + (Y - ST_TOP[1]) * V[1]
under = (np.abs(Tt) < ST_WIDTH / 2 + 0.5) & (S_ > 0) & (S_ < L_ST)
Hh = np.where(under, T - drop(S_) - 0.4, Hh)

ny, nx = Hh.shape
verts = [B(X[j, i], Y[j, i], Hh[j, i]) for j in range(ny) for i in range(nx)]
uv = [((X[j, i] - x0) / (x1 - x0), (Y[j, i] - y0) / (y1 - y0)) for j in range(ny) for i in range(nx)]
faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
terrain = mesh_obj('地形_航拍', verts, faces, M['aerial'], uv, '地形', smooth=True)
# 侧面与底面
bot = 130.0
ring = [j * nx for j in range(ny)][::-1] + list(range(nx)) + [j * nx + nx - 1 for j in range(ny)] + [(ny - 1) * nx + i for i in range(nx)][::-1]
ring = [ring[k] for k in range(len(ring)) if k == 0 or ring[k] != ring[k - 1]]
sv, sf = [], []
for k in range(len(ring)):
    v = verts[ring[k]]; sv += [v, (v[0], v[1], bot - Z0)]
for k in range(len(ring) - 1):
    a = 2 * k; sf.append((a, a + 2, a + 3, a + 1))
mesh_obj('地形_侧面', sv, sf, M['skirt'], collection='地形')
print('地形', nx, 'x', ny, '高程', round(float(Hh.min()), 1), round(float(Hh.max()), 1))

# ---------------------------------------------------------------- 2. 天梯
def stairs():
    zt = T
    prof = []                                     # (s, z) 踏步轮廓，自顶向下
    for f in range(FLIGHTS):
        s0 = f * CYCLE; zf = zt - f * H_F
        for i in range(PER):
            prof += [(s0 + i * RUN, zf - i * RISE), (s0 + i * RUN, zf - (i + 1) * RISE)]
        prof.append((s0 + L_F, zf - H_F))
        if f < FLIGHTS - 1: prof.append((s0 + CYCLE, zf - H_F))
    hw = ST_WIDTH / 2 - KERB
    v, fc, uvs = [], [], []
    for s, z in prof:
        for t in (-hw, hw):
            x, y = st_xy(s, t); v.append(B(x, y, z)); uvs.append((t / 2.4, (s + z) / 2.4))
    for k in range(len(prof) - 1):
        a = 2 * k; fc.append((a, a + 1, a + 3, a + 2))
    ob = mesh_obj('天梯_666级踏步', v, fc, M['granite'], uvs, '天梯')
    # 侧墙：顶面随台阶坡度，高出踏步前缘 0.6 m
    walls = []
    for side in (-1, 1):
        t0, t1 = side * hw, side * ST_WIDTH / 2
        keys = []
        for f in range(FLIGHTS):
            s0 = f * CYCLE; zf = zt - f * H_F
            keys += [(s0, zf), (s0 + L_F, zf - H_F)]
        keys.append((L_ST + 0.01, zt - FLIGHTS * H_F))
        wv, wf = [], []
        for s, z in keys:
            for t in (t0, t1):
                x, y = st_xy(s, t)
                wv += [B(x, y, z + 0.6), B(x, y, z - 3.0)]
        n = len(keys)
        for k in range(n - 1):
            a, b = 4 * k, 4 * (k + 1)
            wf += [(a, b, b + 2, a + 2), (a + 2, b + 2, b + 3, a + 3), (a + 1, a + 3, b + 3, b + 1), (a, a + 1, b + 1, b)]
        wf += [(0, 2, 3, 1), (4 * (n - 1), 4 * (n - 1) + 1, 4 * (n - 1) + 3, 4 * (n - 1) + 2)]
        walls.append(mesh_obj('天梯侧墙', wv, wf, M['kerb'], collection='天梯'))
    j = join(walls, '天梯_侧墙')
    for o in (ob, j):
        o['info'] = '天梯'
    # 平台处的地面铺装（与削坡马道相接）
    return ob
stairs()

# ---------------------------------------------------------------- 3. 广场与园路
CX, CY = 725.5, 613.0                         # 中心广场圆心（雕像）
RING = (723.5, 616.5, 67.0, 60.5)             # 环形园路（椭圆：中心 x y，半轴 a b）
def annulus(name, cx, cy, r0, r1, z, mat, n=128, uv_scale=None):
    v, f, uvs = [], [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        for r in (r0, r1):
            x, y = cx + r * math.cos(a), cy + r * math.sin(a); v.append(B(x, y, z))
            uvs.append(((x - cx) / (2 * r1) + 0.5, (y - cy) / (2 * r1) + 0.5) if uv_scale is None else (x / uv_scale, y / uv_scale))
    for k in range(n):
        a, b = 2 * k, 2 * ((k + 1) % n); f.append((a, b, b + 1, a + 1))
    return mesh_obj(name, v, f, mat, uvs)

paved = []                                    # 记录铺装范围，用于避开树木
annulus('中心广场', CX, CY, 10.5, 28.5, T + 0.06, M['plaza'])
paved.append(('circle', CX, CY, 29.0))
# 环形园路（3 m）
ring_line = ellipse(*RING, n=160)
strip('环形园路', ring_line, 3.0, T + 0.05, M['road'])
paved.append(('line', ring_line, 3.0))
# 四条主园路（8 m），北、南、西接环路，东接馆前道路
def path(name, a, b, w, z=T + 0.055, mat=None):
    strip(name, [a, b], w, z, mat or M['paving']); paved.append(('line', [a, b], w))
path('北园路', (CX, CY + 28), (CX, RING[1] + RING[3] - 0.5), 8)
path('南园路', (CX, CY - 28), (CX, RING[1] - RING[3] + 0.5), 8)
path('西园路', (CX - 28, CY), (RING[0] - RING[2] + 0.5, CY), 8)
path('东园路', (CX + 28, CY), (795, CY), 8)
# 馆前道路、停车场
flat_poly('馆前道路', [(789, 545), (800, 545), (800, 672), (789, 672)], T + 0.05, M['road']); paved.append(('rect', 789, 800, 545, 672))
flat_poly('馆前停车场', [(800, 548), (832, 548), (832, 575), (800, 575)], T + 0.05, M['road']); paved.append(('rect', 800, 832, 548, 575))
# 坡顶观景长廊（削坡顶部的花岗岩铺装带）
prom = [(597.4, 554.6), (614.7, 554.6), (659.5, 703.5), (646.5, 704.9)]
flat_poly('坡顶观景长廊', prom, T + 0.04, M['granite']); paved.append(('poly', prom))
strip('长廊连接路', [(630, 616), (657, 616)], 4, T + 0.045, M['paving']); paved.append(('line', [(630, 616), (657, 616)], 4))
south = [(606, 556), (650, 553), (690, 553), (723.5, 556.5)]
strip('南侧园路', south, 4, T + 0.045, M['road']); paved.append(('line', south, 4))

# 中心花坛：路缘石 + 灌木
annulus('花坛路缘', CX, CY, 10.1, 10.5, T + 0.35, M['granite'], 96, uv_scale=1.5)
annulus('花坛土面', CX, CY, 0.0, 10.1, T + 0.25, M['soil'], 96)
shrubs = []
for k in range(26):
    a = 2 * math.pi * k / 26; r = 8.2 + 0.8 * math.sin(k * 1.7)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=B(CX + r * math.cos(a), CY + r * math.sin(a), T + 0.7))
    o = bpy.context.active_object; o.scale = (1.3, 1.3, 0.7); shrubs.append(o)
for o in shrubs:
    for c in o.users_collection: c.objects.unlink(o)
    coll('公园').objects.link(o); o.data.materials.append(M['shrub'])
join(shrubs, '花坛灌木')

# ---------------------------------------------------------------- 4. 王阳明雕像（示意）
def statue():
    parts = []
    def add(op, mat, loc, scale=(1, 1, 1), rot=(0, 0, 0), **kw):
        op(location=loc, rotation=rot, **kw); o = bpy.context.active_object
        o.scale = scale; o.data.materials.append(mat); parts.append(o); return o
    z = T + 0.25
    ox, oy = B(CX, CY, 0)[:2]
    add(bpy.ops.mesh.primitive_cube_add, M['plinth'], (ox, oy, z - Z0 + 0.5), (4.4, 4.4, 1.0), size=1.0)
    add(bpy.ops.mesh.primitive_cube_add, M['plinth'], (ox, oy, z - Z0 + 1.0 + 0.9), (3.0, 3.0, 1.8), size=1.0)
    add(bpy.ops.mesh.primitive_cube_add, M['plinth'], (ox, oy, z - Z0 + 2.8 + 0.12), (3.3, 3.3, 0.24), size=1.0)
    add(bpy.ops.mesh.primitive_cube_add, M['plaque'], (ox - 1.53, oy, z - Z0 + 1.9), (0.06, 1.8, 0.9), size=1.0)
    zb = z - Z0 + 3.04                       # 像底
    # 长袍：下摆宽、腰收、肩部
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.95, radius2=0.5, depth=2.6, location=(ox, oy, zb + 1.3))
    o = bpy.context.active_object; o.data.materials.append(M['bronze']); parts.append(o)
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=0.5, radius2=0.62, depth=1.2, location=(ox, oy, zb + 3.2))
    o = bpy.context.active_object; o.scale = (0.85, 1.0, 1.0); o.data.materials.append(M['bronze']); parts.append(o)
    add(bpy.ops.mesh.primitive_uv_sphere_add, M['bronze'], (ox, oy, zb + 3.8), (0.58, 0.72, 0.28), segments=24, ring_count=12, radius=1.0)
    add(bpy.ops.mesh.primitive_cylinder_add, M['bronze'], (ox, oy, zb + 4.0), (0.16, 0.16, 0.12), vertices=16, radius=1.0, depth=1.0)
    add(bpy.ops.mesh.primitive_uv_sphere_add, M['bronze'], (ox, oy, zb + 4.35), (0.27, 0.25, 0.33), segments=24, ring_count=12, radius=1.0)
    # 儒巾（方巾）
    add(bpy.ops.mesh.primitive_cube_add, M['bronze'], (ox + 0.03, oy, zb + 4.72), (0.26, 0.26, 0.16), size=1.0)
    # 胡须
    add(bpy.ops.mesh.primitive_cone_add, M['bronze'], (ox - 0.22, oy, zb + 4.05), (1, 1, 1), (0, math.radians(-160), 0), vertices=12, radius1=0.1, radius2=0.02, depth=0.4)
    # 宽袖：两臂下垂，左手执书卷于胸前
    for side in (-1, 1):
        add(bpy.ops.mesh.primitive_cylinder_add, M['bronze'], (ox - 0.15, oy + side * 0.62, zb + 3.0), (0.26, 0.3, 0.8),
            (math.radians(side * 12), math.radians(-8), 0), vertices=16, radius=1.0, depth=1.0)
        add(bpy.ops.mesh.primitive_cone_add, M['bronze'], (ox - 0.2, oy + side * 0.66, zb + 2.25), (1, 1, 1),
            (0, math.radians(-6), 0), vertices=16, radius1=0.42, radius2=0.28, depth=0.75)
    add(bpy.ops.mesh.primitive_cylinder_add, M['bronze'], (ox - 0.6, oy + 0.2, zb + 2.9), (0.09, 0.09, 0.45),
        (math.radians(70), 0, 0), vertices=12, radius=1.0, depth=1.0)
    for o in parts:
        for c in o.users_collection: c.objects.unlink(o)
        coll('雕像').objects.link(o)
    ob = join(parts, '王阳明雕像')
    ob['info'] = '王阳明雕像'
    for p in ob.data.polygons: p.use_smooth = True
statue()

# ---------------------------------------------------------------- 5. 阳明博物馆
def hip_roof(name, xa, xb, ya, yb, ze, rh, over=1.6, lift=0.7, along='y', thick=0.45):
    """庑殿顶：四坡，正脊沿长轴，檐角起翘。"""
    xa, xb, ya, yb = xa - over, xb + over, ya - over, yb + over
    cx, cy = (xa + xb) / 2, (ya + yb) / 2
    if along == 'y':
        half = max((yb - ya) - (xb - xa), 2.0) / 2
        r0, r1 = (cx, cy - half), (cx, cy + half)
    else:
        half = max((xb - xa) - (yb - ya), 2.0) / 2
        r0, r1 = (cx - half, cy), (cx + half, cy)
    corners = [(xa, ya), (xb, ya), (xb, yb), (xa, yb)]
    def eave(k, z):
        x, y = corners[k]; return B(x, y, z + lift)
    # 檐口中点略低（屋面曲线），四角起翘
    mids = [((xa + xb) / 2, ya), (xb, (ya + yb) / 2), ((xa + xb) / 2, yb), (xa, (ya + yb) / 2)]
    v = []
    for k in range(4):
        v.append(eave(k, ze)); v.append(B(*mids[k], ze))
    # 中间一圈（屋面下凹）
    inner = []
    for x, y in [corners[0], mids[0], corners[1], mids[1], corners[2], mids[2], corners[3], mids[3]]:
        rx, ry = (r0 if (y < cy if along == 'y' else x < cx) else r1)
        ix, iy = x + (rx - x) * 0.45, y + (ry - y) * 0.45
        inner.append(B(ix, iy, ze + rh * 0.36))
    v += inner
    v += [B(*r0, ze + rh), B(*r1, ze + rh)]
    R0, R1 = 16, 17
    f = []
    for k in range(8):
        a, b = k, (k + 1) % 8; f.append((a, b, 8 + b, 8 + a))
    # 上段连到正脊
    def ridge_of(idx):
        x, y = [corners[0], mids[0], corners[1], mids[1], corners[2], mids[2], corners[3], mids[3]][idx]
        return R0 if (y < cy if along == 'y' else x < cx) else R1
    for k in range(8):
        a, b = 8 + k, 8 + (k + 1) % 8
        ra, rb = ridge_of(k), ridge_of((k + 1) % 8)
        f.append((a, b, rb) if ra == rb else (a, b, rb, ra))
    # 檐口厚度（封檐板）
    n0 = len(v)
    for k in range(8):
        x, y, z = v[k]; v.append((x, y, z - thick))
    for k in range(8):
        a, b = k, (k + 1) % 8; f.append((n0 + a, n0 + b, b, a))
    f.append(tuple(n0 + k for k in range(8))[::-1])
    uv = [(p[0] / 4, (p[2] + p[1] * 0.3) / 4) for p in v]
    ob = mesh_obj(name, v, f, M['roof'], uv, '博物馆')
    # 正脊与鸱吻
    rx0, ry0 = r0; rx1, ry1 = r1
    if along == 'y':
        rb = box(name + '_正脊', rx0 - 0.35, rx0 + 0.35, ry0 - 0.3, ry1 + 0.3, ze + rh - 0.1, ze + rh + 0.7, M['ridge'], '博物馆')
        ends = [box(name + '_吻', rx0 - 0.3, rx0 + 0.3, yy - 0.4, yy + 0.4, ze + rh + 0.5, ze + rh + 1.5, M['ridge'], '博物馆') for yy in (ry0 - 0.3, ry1 + 0.3)]
    else:
        rb = box(name + '_正脊', rx0 - 0.3, rx1 + 0.3, ry0 - 0.35, ry0 + 0.35, ze + rh - 0.1, ze + rh + 0.7, M['ridge'], '博物馆')
        ends = [box(name + '_吻', xx - 0.4, xx + 0.4, ry0 - 0.3, ry0 + 0.3, ze + rh + 0.5, ze + rh + 1.5, M['ridge'], '博物馆') for xx in (rx0 - 0.3, rx1 + 0.3)]
    # 四条垂脊
    hips = []
    for k in range(4):
        cxk, cyk, czk = v[2 * k]; rr = v[R0] if ridge_of(2 * k) == R0 else v[R1]
        p0 = np.array([cxk, cyk, czk + 0.15]); p1 = np.array(rr) + np.array([0, 0, 0.15])
        d = p1 - p0; L = np.linalg.norm(d)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=tuple((p0 + p1) / 2))
        o = bpy.context.active_object; o.scale = (L, 0.35, 0.35)
        o.rotation_mode = 'QUATERNION'
        from mathutils import Vector
        o.rotation_quaternion = Vector((1, 0, 0)).rotation_difference(Vector(tuple(d / L)))
        o.data.materials.append(M['ridge']); hips.append(o)
        for c in o.users_collection: c.objects.unlink(o)
        coll('博物馆').objects.link(o)
    return join([ob, rb] + ends + hips, name)

def hall(name, xa, xb, ya, yb, zb, wall_h, bay=4.0, door_side='w'):
    """殿身：白墙 + 朱柱 + 格扇窗。"""
    parts = [box(name + '_墙', xa, xb, ya, yb, zb, zb + wall_h, M['wall'], '博物馆')]
    # 柱：沿外墙等距
    for (p0, p1) in [((xa, ya), (xb, ya)), ((xb, ya), (xb, yb)), ((xb, yb), (xa, yb)), ((xa, yb), (xa, ya))]:
        L = math.dist(p0, p1); n = max(2, round(L / bay))
        for k in range(n):
            t = k / n; x = p0[0] + (p1[0] - p0[0]) * t; y = p0[1] + (p1[1] - p0[1]) * t
            parts.append(box(name + '_柱', x - 0.25, x + 0.25, y - 0.25, y + 0.25, zb, zb + wall_h, M['column'], '博物馆'))
        # 格扇窗（每开间一樘，长边）
        for k in range(n):
            t = (k + 0.5) / n; x = p0[0] + (p1[0] - p0[0]) * t; y = p0[1] + (p1[1] - p0[1]) * t
            horiz = abs(p1[1] - p0[1]) < 1e-6
            wx = (L / n) * 0.32
            if horiz:
                parts.append(box(name + '_窗', x - wx, x + wx, y - 0.12, y + 0.12, zb + 1.0, zb + wall_h * 0.72, M['window'], '博物馆', fit=True))
            else:
                parts.append(box(name + '_窗', x - 0.12, x + 0.12, y - wx, y + wx, zb + 1.0, zb + wall_h * 0.72, M['window'], '博物馆', fit=True))
    # 额枋
    parts.append(box(name + '_额枋', xa - 0.3, xb + 0.3, ya - 0.3, yb + 0.3, zb + wall_h - 0.6, zb + wall_h, M['column'], '博物馆'))
    return parts

def museum():
    zb = T + 0.9                                     # 台基高 0.9 m
    parts = [box('博物馆_台基', 799.0, 829.0, 576.0, 661.0, T - 1.0, zb, M['base'], '博物馆')]
    # 台基前（西侧）三处踏步
    for yc in (586.0, 613.0, 646.0):
        for k in range(6):
            parts.append(box('博物馆_踏步', 796.0 + k * 0.5, 799.0, yc - 4, yc + 4, T - 1.0, T + 0.15 * (k + 1), M['base'], '博物馆'))
    # 主馆：两层重檐（下檐为腰檐）
    parts += hall('主馆一层', 804.0, 826.0, 593.0, 633.0, zb, 6.0)
    parts.append(hip_roof('主馆腰檐', 804.0, 826.0, 593.0, 633.0, zb + 6.2, 1.6, over=1.8, lift=0.4, thick=0.35))
    parts += hall('主馆二层', 806.0, 824.0, 596.0, 630.0, zb + 6.0, 5.2)
    parts.append(hip_roof('主馆屋顶', 806.0, 824.0, 596.0, 630.0, zb + 11.4, 6.2, over=1.9, lift=0.8))
    # 北楼、南楼（一层）
    parts += hall('北楼', 805.5, 824.5, 639.0, 655.0, zb, 6.5)
    parts.append(hip_roof('北楼屋顶', 805.5, 824.5, 639.0, 655.0, zb + 6.7, 4.6, over=1.5, along='x'))
    parts += hall('南楼', 805.5, 824.5, 578.5, 589.0, zb, 6.0)
    parts.append(hip_roof('南楼屋顶', 805.5, 824.5, 578.5, 589.0, zb + 6.2, 3.8, over=1.4, along='x'))
    # 连廊（影像上南北各有一段，两侧为小天井）
    for ya, yb in ((588.5, 594.0), (632.5, 639.5)):
        parts.append(box('连廊', 811.0, 819.0, ya, yb, zb, zb + 4.5, M['wall'], '博物馆'))
        parts.append(hip_roof('连廊屋顶', 811.0, 819.0, ya, yb, zb + 4.6, 1.8, over=0.8, lift=0.2, along='x', thick=0.3))
    # 正门抱厦（面向广场，示意）
    parts.append(box('正门抱厦_柱1', 801.0, 801.6, 607.0, 607.6, zb, zb + 5.0, M['column'], '博物馆'))
    parts.append(box('正门抱厦_柱2', 801.0, 801.6, 618.4, 619.0, zb, zb + 5.0, M['column'], '博物馆'))
    parts.append(hip_roof('正门抱厦屋顶', 801.0, 804.0, 607.0, 619.0, zb + 5.0, 2.0, over=1.0, lift=0.4, thick=0.3))
    parts.append(box('正门', 803.88, 804.1, 610.5, 615.5, zb, zb + 4.2, M['window'], '博物馆', fit=True))
    ob = join(parts, '阳明博物馆'); ob['info'] = '阳明博物馆'
museum()

# ---------------------------------------------------------------- 6. 树木（依据影像中的树冠位置自动布设）
def trees():
    img = np.asarray(Image.open(os.path.join(TEX, 'aerial.jpg')).convert('RGB')).astype(float)
    ih, iw = img.shape[:2]
    R_, G_, B_ = img[..., 0], img[..., 1], img[..., 2]
    lum = (R_ + G_ + B_) / 3
    canopy = (G_ > R_ * 1.04) & (G_ > B_ * 1.1) & (lum < 120)
    # 1 m 栅格上的树冠比例
    k = 3
    cm = canopy[:ih // k * k, :iw // k * k].reshape(ih // k, k, iw // k, k).mean((1, 3))
    mh, mw = cm.shape
    ex = Image.new('L', (mw, mh), 0); d = ImageDraw.Draw(ex)
    def P(x, y): return ((x - x0) / (x1 - x0) * mw, (y1 - y) / (y1 - y0) * mh)
    d.polygon([P(*p) for p in SLOPE_POLY], fill=255)                         # 削坡（保留“和平万岁”植物字）
    d.polygon([P(*st_xy(0, -8)), P(*st_xy(0, 8)), P(*st_xy(L_ST + 5, 8)), P(*st_xy(L_ST + 5, -8))], fill=255)
    d.rectangle([P(795, 665), P(835, 540)], fill=255)                          # 博物馆
    for p in paved:
        if p[0] == 'circle':
            a, b = P(p[1] - p[3], p[2] + p[3]), P(p[1] + p[3], p[2] - p[3]); d.ellipse([a, b], fill=255)
        elif p[0] == 'line':
            d.line([P(*q) for q in p[1]], fill=255, width=max(1, int(p[2] / ((x1 - x0) / mw) + 2)))
        elif p[0] == 'rect':
            d.rectangle([P(p[1], p[4]), P(p[2], p[3])], fill=255)
        else:
            d.polygon([P(*q) for q in p[1]], fill=255)
    excl = np.asarray(ex) > 0
    pts = []
    plaza_poly = PARK_POLY
    for cell, region in ((6.0, 'forest'), (4.0, 'plaza')):
        for gy in np.arange(y0 + cell / 2, y1, cell):
            for gx in np.arange(x0 + cell / 2, x1, cell):
                in_park = poly_inside(np.array([gx]), np.array([gy]), plaza_poly)[0]
                if (region == 'plaza') != in_park: continue
                jx, jy = gx + rng.uniform(-cell / 3, cell / 3), gy + rng.uniform(-cell / 3, cell / 3)
                c, r = P(jx, jy); c, r = int(c), int(r)
                if not (0 <= r < mh and 0 <= c < mw) or excl[r, c]: continue
                r0_, r1_, c0_, c1_ = max(r - 2, 0), r + 3, max(c - 2, 0), c + 3
                if cm[r0_:r1_, c0_:c1_].mean() > (0.45 if region == 'forest' else 0.35):
                    pts.append((jx, jy, region))
    # 三种树形，同一网格数据被多棵树共用（关联复制），导出 GLB 时用 GPU 实例化
    def tree_mesh(kind):
        objs = []
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.18, depth=2.4, location=(0, 0, 1.2))
        o = bpy.context.active_object; o.data.materials.append(M['trunk']); objs.append(o)
        if kind == 'pine':
            for h, r in ((3.2, 1.9), (4.6, 1.5), (5.8, 1.0)):
                bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=r, radius2=0.1, depth=2.2, location=(0, 0, h))
                o = bpy.context.active_object; o.data.materials.append(M['pine']); objs.append(o)
        else:
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=2.2, location=(0, 0, 3.8))
            o = bpy.context.active_object; o.scale = (1, 1, 0.85); o.data.materials.append(M['leaf1' if kind == 'broad1' else 'leaf2']); objs.append(o)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.5, location=(0.8, 0.4, 4.6))
            o = bpy.context.active_object; o.data.materials.append(M['leaf1' if kind == 'broad1' else 'leaf2']); objs.append(o)
        ob = join(objs, '树_' + kind)
        with bpy.context.temp_override(active_object=ob, selected_editable_objects=[ob], selected_objects=[ob]):
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        for c in ob.users_collection: c.objects.unlink(ob)
        for poly in ob.data.polygons:
            poly.use_smooth = ob.data.materials[poly.material_index].name != '树干'
        return ob.data
    meshes = {k: tree_mesh(k) for k in ('broad1', 'broad2', 'pine')}
    root = bpy.data.objects.new('树木', None); coll('树木').objects.link(root)
    for i, (x, y, region) in enumerate(pts):
        kind = rng.choice(['broad1', 'broad2', 'pine'], p=[0.45, 0.35, 0.2])
        o = bpy.data.objects.new(f'树{i}', meshes[kind]); coll('树木').objects.link(o)
        s = rng.uniform(0.75, 1.35) * (0.8 if region == 'plaza' else 1.0)
        z = float(dem_final(x, y))
        o.location = B(x, y, z - 0.2); o.scale = (s, s, s * rng.uniform(0.9, 1.2)); o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        o.parent = root
    print('树木', len(pts))

def dem_final(x, y):
    """在最终地形网格上取高程（双线性）。"""
    c = np.clip((x - x0) / GRID, 0, nx - 1.001); r = np.clip((y - y0) / GRID, 0, ny - 1.001)
    i, j = int(r), int(c); fr, fc = r - i, c - j
    return Hh[i, j] * (1 - fc) * (1 - fr) + Hh[i, j + 1] * fc * (1 - fr) + Hh[i + 1, j] * (1 - fc) * fr + Hh[i + 1, j + 1] * fc * fr
trees()

# ---------------------------------------------------------------- 7. 灯光、相机、元数据
world = bpy.data.worlds.new('天空'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.72, 0.8, 0.9, 1); bg.inputs['Strength'].default_value = 0.9
sun = bpy.data.objects.new('太阳', bpy.data.lights.new('太阳', 'SUN')); scene.collection.objects.link(sun)
sun.data.energy = 3.5; sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(50), 0, math.radians(140))

def camera(name, loc, target, lens=35):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name)); coll('相机').objects.link(cam)
    cam.data.lens = lens; cam.data.clip_end = 5000
    cam.location = B(*loc)
    from mathutils import Vector
    d = Vector(B(*target)) - Vector(B(*loc)); cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return cam
cams = {
    'overview': camera('相机_全景', (380, 420, 430), (700, 620, 230), 32),
    'steps':    camera('相机_天梯', (430, 520, 215), (560, 600, 215), 30),
    'plaza':    camera('相机_广场', (660, 560, 285), (790, 625, 258), 30),
    'museum':   camera('相机_博物馆', (760, 600, 262), (815, 613, 262), 28),
}
scene.camera = cams['overview']

scene['georef'] = json.dumps({
    'origin_local_m': [OX, OY], 'origin_lonlat': [D['bbox'][0] + OX / (111320 * math.cos(math.radians((D['bbox'][1] + D['bbox'][3]) / 2))),
                                                    D['bbox'][1] + OY / 110574],
    'z0_m': Z0, 'vertical_datum': 'EGM2008', 'axes': 'X east, Y north, Z up (m)'}, ensure_ascii=False)
scene['assumptions'] = json.dumps(ASSUME, ensure_ascii=False)
scene['sources'] = json.dumps({
    'terrain': 'Copernicus GLO-30 DEM (30 m, DSM) + 按天梯剖面重塑的削坡与平台',
    'imagery': 'Esri World Imagery (Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community)',
    'vector': '© OpenStreetMap contributors (ODbL)',
    'steps': '666 级，水平投影 213 m，宽 12 m，级高 15 cm（百度百科“阳明公园”）'}, ensure_ascii=False)
print('天梯：水平长 %.1f m，踏步进深 %.3f m，6 跑 × %d 级，总高差 %.1f m' % (L_ST, RUN, PER, FLIGHTS * H_F))

# ---------------------------------------------------------------- 8. 法线整理（GLB 在网页中单面渲染时需要朝外的法线）
for ob in bpy.data.objects:
    if ob.type != 'MESH' or ob.name.startswith('地形_航拍'): continue
    bm = bmesh.new(); bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    area_nz = sum(f.calc_area() * f.normal.z for f in bm.faces); area_h = sum(f.calc_area() * abs(f.normal.z) for f in bm.faces)
    area = sum(f.calc_area() for f in bm.faces) or 1
    if area_h / area > 0.7 and area_nz < 0:          # 以水平面为主的开放网格（路面、踏步）应朝上
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(ob.data); bm.free()

# ---------------------------------------------------------------- 9. 保存、导出、渲染
blend = os.path.join(HERE, 'yangming-park-detail.blend')
glb = os.path.join(HERE, 'yangming-park-detail.glb')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_yup=True, export_apply=True,
                          export_gpu_instances=True, export_cameras=False, export_lights=False,
                          export_image_format='JPEG', export_jpeg_quality=85)
print('保存', blend, os.path.getsize(blend) // 1024, 'KB；GLB', os.path.getsize(glb) // 1024, 'KB')

if RENDER:
    r = scene.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1280, 720; r.resolution_percentage = 100
    scene.cycles.device = 'CPU'; scene.cycles.samples = 24; scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    for key, cam in cams.items():
        scene.camera = cam; r.filepath = os.path.join(HERE, f'preview-{key}.png')
        bpy.ops.render.render(write_still=True); print('渲染', r.filepath)
