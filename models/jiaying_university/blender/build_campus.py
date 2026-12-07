"""嘉应学院江北主校区三维模型（Blender，脚本生成）。

在无界面的 Blender Python 模块（bpy 4.5）中从零建模，输出：
  jiaying-campus.blend   Blender 工程（纹理已打包；场景自定义属性记录地理参考、数据来源、假设）
  jiaying-campus.glb     网页查看器使用（树木用 EXT_mesh_gpu_instancing 实例化，楼宇属性在 extras 中）
  preview-*.png          Cycles 预览渲染（加 --render）

用法（需要 Python 3.11 + `pip install bpy==4.5.* numpy pillow shapely`）：
  先运行 ../prep_data.py，再运行  python build_campus.py [--render]

坐标：原点 = 校界质心（见 data/campus.json 的 georef），X 东、Y 北、Z 上（米）；Z = 0 对应海拔 Z0（EGM2008）。
"""
import json, math, os, sys
import numpy as np
import bpy, bmesh
from mathutils import Vector, geometry
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union
import shapely
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEX = os.path.join(HERE, 'textures')
RENDER = '--render' in sys.argv
rng = np.random.default_rng(11)

D = json.load(open(os.path.join(ROOT, 'data', 'campus.json'), encoding='utf-8'))
T = np.load(os.path.join(ROOT, 'data', 'terrain.npz'))
H = T['H'].astype(float); GX0, GY0, GRID = float(T['x0']), float(T['y0']), float(T['grid'])
x0, x1, y0, y1 = D['extent']
ny, nx = H.shape
X, Y = np.meshgrid(GX0 + np.arange(nx) * GRID, GY0 + np.arange(ny) * GRID)
Z0 = math.floor(H.min()) - 2.0                  # 场景 Z = 0 对应的海拔
FLOOR, BAY = 3.3, 3.6                           # 层高、开间（立面贴图一格）
TEX_BAYS, TEX_FLOORS = 4, 2                     # 一张立面贴图 = 4 开间 × 2 层
PARAPET = 0.9

ASSUME = {
    '建筑高度': '只有 7 栋在 OSM 中有层数；其余按名称与类型估算（宿舍 6 层、教工住宅 7 层、教学楼 5 层、图书馆 6 层、场馆 16 m、钟楼 30 m 等），见 heights.csv',
    '屋顶': '多数为平屋顶 + 女儿墙（屋面贴航拍）；照片可见坡檐、四坡顶、大挑檐的楼按照片做，见 building_style.csv',
    '立面': '按 building_style.csv 参数化生成：照片可见的 23 栋按照片定立面型和颜色，其余按楼型推断；不是逐窗还原',
    '地标': '钟楼、东校门牌坊、正校门、南校门（位置推测）、世纪广场喷泉、何侨生大楼圆盘、宪梓大楼顶部、百年纪念大楼塔楼、荷花池栏杆按照片参数化建模，见 reference/建筑外观依据.md',
    '地面': 'Copernicus GLO-30 是含建筑和树冠的 DSM，已用 90 m 开运算 + 平滑近似地面；运动场与水面所在处整平',
    '缺漏': 'OSM 中没有的建筑（包括校园周边大部分村居）只在航拍底图上可见',
    '树木': '由航拍影像中的树冠颜色自动布设，树种、树高为示意',
}

def ground(x, y, A=None):
    A = H if A is None else A
    c = np.clip((np.asarray(x, float) - GX0) / GRID, 0, nx - 1.001); r = np.clip((np.asarray(y, float) - GY0) / GRID, 0, ny - 1.001)
    i, j = r.astype(int), c.astype(int); fr, fc = r - i, c - j
    return A[i, j] * (1 - fc) * (1 - fr) + A[i, j + 1] * fc * (1 - fr) + A[i + 1, j] * (1 - fc) * fr + A[i + 1, j + 1] * fc * fr

def poly_of(rings):
    p = Polygon(rings[0], rings[1:])
    return p if p.is_valid else p.buffer(0)

# ---------------------------------------------------------------- Blender 工具
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
COLL = {}
def coll(name):
    if name not in COLL:
        c = bpy.data.collections.new(name); scene.collection.children.link(c); COLL[name] = c
    return COLL[name]

def make_mesh(name, verts, faces, uvs=None, mats=(), mat_idx=None, collection='场景', smooth=False):
    """uvs：与 verts 一一对应（每个顶点一个 UV）；mat_idx：每个面的材质序号。"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces])
    if uvs is not None:
        lay = me.uv_layers.new(name='UVMap')
        uv = np.asarray(uvs, float)[[l.vertex_index for l in me.loops]]
        lay.data.foreach_set('uv', uv.ravel())
    for m in mats: me.materials.append(m)
    if mat_idx is not None: me.polygons.foreach_set('material_index', list(mat_idx))
    me.validate(); me.update()
    if smooth: me.shade_smooth()
    ob = bpy.data.objects.new(name, me); coll(collection).objects.link(ob)
    return ob

def material(name, color=(1, 1, 1), rough=0.8, metal=0.0, image=None, interp='Linear'):
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*color, 1)
    p.inputs['Roughness'].default_value = rough; p.inputs['Metallic'].default_value = metal
    if image:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(image); t.interpolation = interp
        m.node_tree.links.new(t.outputs['Color'], p.inputs['Base Color'])
    return m

def tess(loops):
    """平面多边形（可带洞）三角化；loops 为 [(x, y), ...] 的列表，返回 (点, 三角形)。"""
    pts = [p for l in loops for p in l]
    tris = geometry.tessellate_polygon([[Vector((x, y, 0)) for x, y in l] for l in loops])
    out = []
    for t in tris:
        a, b, c = (np.array(pts[k]) for k in t)
        out.append(t if np.cross(b - a, c - a) > 0 else (t[0], t[2], t[1]))   # 法线朝上
    return pts, out

# ---------------------------------------------------------------- 程序纹理（PIL，便于导出 GLB）
os.makedirs(TEX, exist_ok=True)
def save(img, name):
    p = os.path.join(TEX, name); img.save(p, quality=90); return p

def noise_blend(im, amt=0.06, blur=0.6):
    n = Image.effect_noise(im.size, 30).convert('RGB').filter(ImageFilter.GaussianBlur(blur))
    return Image.blend(im, n, amt)

def hexrgb(h): h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
def shade(c, k): return tuple(int(max(0, min(255, v * k))) for v in c)

def window(d, box, glass, frame=None, fw=3):
    """带竖向渐变的玻璃（上亮下暗，模拟天空反射）；frame 给出时描框。"""
    x0_, y0_, x1_, y1_ = (int(round(v)) for v in box)
    for yy in range(y0_, y1_ + 1):
        t = (yy - y0_) / max(1, y1_ - y0_)
        d.line([(x0_, yy), (x1_, yy)], fill=shade(glass, 1.28 - 0.42 * t))
    if frame: d.rectangle([x0_, y0_, x1_, y1_], outline=frame, width=fw)

def facade(name, kind, wall, glass, accent=None, base=False, size=512):
    """参数化立面贴图：横向 TEX_BAYS 个开间，纵向 TEX_FLOORS 层（图像底部 = 低层）。
    kind 见 prep_style.py；base=True 生成底层（门厅、店面）版本。"""
    W = Hh = size
    im = Image.new('RGB', (W, Hh), wall); d = ImageDraw.Draw(im)
    bw, fh = W / TEX_BAYS, Hh / TEX_FLOORS
    acc = accent or shade(wall, 1.04)
    joint = shade(wall, 0.93)
    if kind not in ('curtain', 'trad'):          # 面砖分格线
        step = 64 if kind == 'stone' else 16
        for k in range(0, W, step): d.line([(k, 0), (k, Hh)], fill=joint if kind == 'stone' else shade(wall, 0.975), width=2 if kind == 'stone' else 1)
        for k in range(0, Hh, step // 2 if kind != 'stone' else step): d.line([(0, k), (W, k)], fill=joint if kind == 'stone' else shade(wall, 0.975), width=2 if kind == 'stone' else 1)
    for f in range(TEX_FLOORS):
        top = f * fh
        if base:                                   # 底层：大玻璃门窗 + 雨棚阴影
            for b in range(TEX_BAYS):
                x = b * bw
                window(d, (x + bw * 0.08, top + fh * 0.22, x + bw * 0.92, top + fh * 0.98), shade(glass, 0.8), shade(wall, 0.7), 4)
                d.line([(x + bw / 2, top + fh * 0.22), (x + bw / 2, top + fh * 0.98)], fill=shade(wall, 0.7), width=3)
            d.rectangle([0, top + fh * 0.12, W, top + fh * 0.2], fill=shade(wall, 0.55))
            continue
        d.line([(0, top + fh - 3), (W, top + fh - 3)], fill=shade(wall, 0.85), width=4)      # 楼层线
        for b in range(TEX_BAYS):
            x = b * bw
            if kind == 'ribbon':          # 通长带形窗 + 窗棂
                window(d, (x, top + fh * 0.3, x + bw, top + fh * 0.72), glass)
                for k in (0, 0.5): d.line([(x + bw * k, top + fh * 0.3), (x + bw * k, top + fh * 0.72)], fill=shade(acc, 0.95), width=5 if k == 0 else 3)
                d.line([(x, top + fh * 0.74), (x + bw, top + fh * 0.74)], fill=shade(wall, 0.8), width=3)
            elif kind == 'grid':          # 点式窗 + 窗套
                window(d, (x + bw * 0.22, top + fh * 0.26, x + bw * 0.78, top + fh * 0.72), glass, acc if accent else shade(wall, 0.82), 6 if accent else 3)
                d.line([(x + bw * 0.5, top + fh * 0.26), (x + bw * 0.5, top + fh * 0.72)], fill=shade(wall, 0.85), width=3)
                d.line([(x + bw * 0.18, top + fh * 0.75), (x + bw * 0.82, top + fh * 0.75)], fill=shade(wall, 0.78), width=4)
            elif kind == 'balcony':       # 开敞阳台：凹进的暗部 + 推拉门 + 栏板 + 空调外机
                d.rectangle([x + bw * 0.05, top + fh * 0.06, x + bw * 0.95, top + fh * 0.82], fill=shade(wall, 0.5))
                window(d, (x + bw * 0.2, top + fh * 0.14, x + bw * 0.8, top + fh * 0.8), glass, shade(wall, 0.85), 3)
                d.rectangle([x + bw * 0.02, top + fh * 0.56, x + bw * 0.98, top + fh * 0.84], fill=acc)
                d.line([(x + bw * 0.02, top + fh * 0.56), (x + bw * 0.98, top + fh * 0.56)], fill=shade(wall, 0.7), width=3)
                d.rectangle([x + bw * 0.74, top + fh * 0.62, x + bw * 0.93, top + fh * 0.78], fill=(196, 198, 196), outline=(150, 152, 150))
            elif kind == 'resid':         # 住宅：成对窗 + 空调机位
                for k in (0.1, 0.56):
                    window(d, (x + bw * k, top + fh * 0.26, x + bw * (k + 0.32), top + fh * 0.68), glass, (225, 225, 222), 3)
                d.rectangle([x + bw * 0.12, top + fh * 0.72, x + bw * 0.38, top + fh * 0.84], fill=shade(wall, 0.85))
            elif kind == 'curtain':       # 玻璃幕墙：通高玻璃 + 细竖梃 + 楼板处白色横带
                window(d, (x, top, x + bw, top + fh * 0.8), glass)
                for k in (0.25, 0.5, 0.75, 1.0): d.line([(x + bw * k, top), (x + bw * k, top + fh * 0.8)], fill=shade(glass, 1.35), width=2)
                d.rectangle([x, top + fh * 0.8, x + bw, top + fh], fill=acc)
            elif kind == 'hall':          # 场馆：竖向板缝 + 高侧窗
                d.line([(x, 0), (x, Hh)], fill=shade(wall, 0.86), width=3)
                if f == 0: window(d, (x + 10, top + fh * 0.2, x + bw - 10, top + fh * 0.56), glass)
            elif kind == 'canteen':       # 食堂：大窗
                window(d, (x + 8, top + fh * 0.18, x + bw - 8, top + fh * 0.8), glass, (226, 226, 222), 3)
                for k in (1 / 3, 2 / 3): d.line([(x + bw * k, top + fh * 0.18), (x + bw * k, top + fh * 0.8)], fill=(226, 226, 222), width=3)
            elif kind == 'stone':         # 方块石材饰面 + 蓝色大窗
                window(d, (x + bw * 0.12, top + fh * 0.2, x + bw * 0.88, top + fh * 0.74), glass, shade(wall, 0.7), 5)
                for k in (1 / 3, 2 / 3): d.line([(x + bw * k, top + fh * 0.2), (x + bw * k, top + fh * 0.74)], fill=shade(wall, 0.85), width=3)
            elif kind == 'trad':          # 传统楼阁：木窗 + 红色窗框 + 檐下横带
                window(d, (x + bw * 0.28, top + fh * 0.28, x + bw * 0.72, top + fh * 0.76), glass, acc, 6)
                d.rectangle([x, top + fh * 0.86, x + bw, top + fh * 0.97], fill=shade(acc, 0.9))
            elif kind == 'tower':         # 竖向窄窗
                window(d, (x + bw * 0.4, top + fh * 0.2, x + bw * 0.6, top + fh * 0.75), glass)
            else:                         # small
                if b % 2 == 0: window(d, (x + bw * 0.3, top + fh * 0.3, x + bw * 0.7, top + fh * 0.65), glass)
    return save(noise_blend(im, 0.035, 1.4), name)

def tex_flat(name, rgb, amt=0.08, size=256, lines=None):
    im = Image.new('RGB', (size, size), rgb)
    if lines: ImageDraw.Draw(im).rectangle([0, 0, size - 1, size - 1], outline=lines, width=2)
    return save(noise_blend(im, amt, 1.0), name)

def tex_tiles(name, rgb, size=256):
    """屋面瓦：横向瓦垄 + 竖向瓦缝（UV：u 沿屋檐、v 沿坡向，一格 = 2 m × 2 m）。"""
    im = Image.new('RGB', (size, size), rgb); d = ImageDraw.Draw(im)
    for k in range(0, size, 16): d.line([(k, 0), (k, size)], fill=shade(rgb, 0.8), width=3)
    for k in range(0, size, 32): d.line([(0, k), (size, k)], fill=shade(rgb, 0.7), width=2)
    return save(noise_blend(im, 0.05, 0.8), name)

# 外观表与高度表（见 ../prep_style.py、../heights.csv）
import csv
STYLE = {r['osm_id']: r for r in csv.DictReader(open(os.path.join(ROOT, 'building_style.csv'), encoding='utf-8-sig'))}
HTAB = {r['osm_id']: r for r in csv.DictReader(open(os.path.join(ROOT, 'heights.csv'), encoding='utf-8-sig'))}
_mcache = {}
def cached(key, make):
    if key not in _mcache: _mcache[key] = make()
    return _mcache[key]
def fac_mat(st, base=False):
    wall, glass = hexrgb(st['墙色']), hexrgb(st['玻璃色'] or '#55707a')
    acc = hexrgb(st['饰色']) if st['饰色'] else None
    if base: wall = hexrgb(st['底层色'])
    key = ('fac', st['立面'], wall, glass, acc, base)
    tag = '%s_%02x%02x%02x%s' % (st['立面'], *wall, '_底层' if base else '')
    return cached(key, lambda: material('立面_' + tag, rough=0.6, image=facade('facade_%s.jpg' % tag, st['立面'], wall, glass, acc, base)))
def solid_mat(label, hexc, rough=0.7):
    c = hexrgb(hexc)
    return cached(('solid', label, c), lambda: material('%s_%02x%02x%02x' % (label, *c), tuple((v / 255) ** 2.2 for v in c), rough))
def roof_mat(hexc):
    c = hexrgb(hexc)
    return cached(('roof', c), lambda: material('屋顶瓦_%02x%02x%02x' % c, rough=0.75, image=tex_tiles('roof_%02x%02x%02x.jpg' % c, c)))

M = {}
M.update({
    'aerial':   material('航拍影像', rough=0.95, image=os.path.join(TEX, 'aerial.jpg')),
    'parapet':  material('女儿墙内侧', (0.62, 0.61, 0.58), 0.9),
    'skirt':    material('地形侧面', (0.42, 0.33, 0.24), 1.0),
    'asphalt':  material('沥青路面', rough=0.9, image=tex_flat('asphalt.jpg', (78, 80, 84), 0.1)),
    'paving':   material('人行铺装', rough=0.85, image=tex_flat('paving.jpg', (178, 172, 160), 0.1, lines=(140, 134, 124))),
    'track':    material('塑胶跑道', (0.62, 0.22, 0.16), 0.85),
    'turf':     material('人工草坪', (0.18, 0.42, 0.16), 0.9),
    'court':    material('球场面层', (0.22, 0.38, 0.52), 0.8),
    'court2':   material('网球/羽毛球场', (0.2, 0.46, 0.36), 0.8),
    'pool':     material('泳池', (0.25, 0.62, 0.78), 0.1),
    'water':    material('水面', (0.1, 0.22, 0.24), 0.08),
    'roofcap':  material('尖顶', (0.45, 0.18, 0.12), 0.6),
    'trunk':    material('树干', (0.25, 0.18, 0.12), 1.0),
    'leaf1':    material('树冠深', (0.08, 0.2, 0.07), 0.9),
    'leaf2':    material('树冠浅', (0.16, 0.3, 0.1), 0.9),
    'leaf3':    material('树冠黄绿', (0.22, 0.32, 0.1), 0.9),
})

# ---------------------------------------------------------------- 1. 地形（运动场、水面所在处整平）
gx, gy = X.ravel(), Y.ravel()
def feather_weight(poly, width):
    d = shapely.distance(poly, shapely.points(gx, gy)).reshape(X.shape)
    return np.clip(1 - d / width, 0, 1)

flat_polys = [poly_of(p['rings']) for p in D['pitches']] + [poly_of(w['rings']) for w in D['water']]
clusters = unary_union([p.buffer(3) for p in flat_polys])
clusters = list(clusters.geoms) if clusters.geom_type == 'MultiPolygon' else [clusters]
LEVEL = []                                   # (簇多边形, 整平高程)
for c in clusters:
    inside = shapely.contains_xy(c, gx, gy)
    lev = float(np.median(H.ravel()[inside])) if inside.sum() >= 3 else float(ground(c.centroid.x, c.centroid.y))
    LEVEL.append((c, lev))
    w = feather_weight(c, 12.0)
    H = H * (1 - w) + lev * w
water_polys = [poly_of(w['rings']) for w in D['water']]
for wp in water_polys:                      # 水面下挖 1 m
    H = np.where(shapely.contains_xy(wp.buffer(-1), gx, gy).reshape(X.shape), H - 1.0, H)
def level_at(poly):
    for c, lev in LEVEL:
        if c.intersects(poly): return lev
    return float(ground(poly.centroid.x, poly.centroid.y))

verts = np.column_stack([gx, gy, H.ravel() - Z0])
uv = np.column_stack([(gx - x0) / (x1 - x0), (gy - y0) / (y1 - y0)])
faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
terrain = make_mesh('地形_航拍', verts, faces, uv, [M['aerial']], collection='地形', smooth=True)
ring = [j * nx for j in range(ny)][::-1] + list(range(nx)) + [j * nx + nx - 1 for j in range(ny)] + [(ny - 1) * nx + i for i in range(nx)][::-1]
ring = [ring[k] for k in range(len(ring)) if k == 0 or ring[k] != ring[k - 1]]
bot = -8.0
sv = [v for k in ring for v in (verts[k], (verts[k][0], verts[k][1], bot))]
sf = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(len(ring) - 1)]
make_mesh('地形_侧面', sv, sf, None, [M['skirt']], collection='地形')
print('地形 %d × %d，海拔 %.1f – %.1f m，Z0 = %.0f m' % (nx, ny, H.min(), H.max(), Z0))

# ---------------------------------------------------------------- 2. 建筑
def sample_ring_ground(poly):
    pts = []
    for r in [poly.exterior] + list(poly.interiors):
        n = max(int(r.length / 3), 4)
        pts += [r.interpolate(k / n, normalized=True).coords[0] for k in range(n)]
    pts += [poly.representative_point().coords[0]]
    a = np.array(pts); return ground(a[:, 0], a[:, 1])

def wall_quads(ring, zb, zt, zg, mi, V, F, UV, MI, inward=False):
    pts = list(ring) + [ring[0]]
    if inward: pts = pts[::-1]
    s = 0.0
    for p, q in zip(pts[:-1], pts[1:]):
        L = math.dist(p, q)
        if L < 0.05: continue
        k = len(V)
        V += [(p[0], p[1], zb), (q[0], q[1], zb), (q[0], q[1], zt), (p[0], p[1], zt)]
        u0, u1 = s / (TEX_BAYS * BAY), (s + L) / (TEX_BAYS * BAY)
        vb, vt = (zb - zg) / (TEX_FLOORS * FLOOR), (zt - zg) / (TEX_FLOORS * FLOOR)
        UV += [(u0, vb), (u1, vb), (u1, vt), (u0, vt)]
        F.append((k, k + 1, k + 2, k + 3)); MI.append(mi); s += L

def flat_face(loops, z, mi, V, F, UV, MI):
    pts, tris = tess(loops)
    k = len(V)
    V += [(x, y, z) for x, y in pts]
    UV += [((x - x0) / (x1 - x0), (y - y0) / (y1 - y0)) for x, y in pts]   # 屋面贴航拍
    F += [(k + a, k + b, k + c) for a, b, c in tris]; MI += [mi] * len(tris)

def ring_ccw(coords, ccw=True):
    r = list(coords)[:-1] if list(coords)[0] == list(coords)[-1] else list(coords)
    area = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
    return r if (area > 0) == ccw else r[::-1]

def offset_ring(ring, dist):
    """逐点按角平分线偏移（保持点数一一对应，便于在内外两圈之间连坡面）；ring 为逆时针，dist > 0 向外。"""
    n = len(ring); out = []
    for i in range(n):
        p0, p1, p2 = np.array(ring[i - 1]), np.array(ring[i]), np.array(ring[(i + 1) % n])
        e1, e2 = p1 - p0, p2 - p1
        n1 = np.array([e1[1], -e1[0]]) / (np.linalg.norm(e1) + 1e-9); n2 = np.array([e2[1], -e2[0]]) / (np.linalg.norm(e2) + 1e-9)
        m = n1 + n2; L = np.linalg.norm(m)
        m = n1 if L < 1e-6 else m / L
        k = dist / max(0.35, float(np.dot(m, n1)))
        out.append(tuple(p1 + m * k))
    return out

def clean_ring(poly, tol=0.3):
    q = poly.simplify(tol, preserve_topology=True)
    if q.geom_type != 'Polygon' or q.is_empty: q = poly
    return ring_ccw(shapely.geometry.polygon.orient(q, 1.0).exterior.coords)

def skirt(outer, inner, zo, zi, mi, V, F, UV, MI):
    """外圈（zo）到内圈（zi）之间的坡面；UV：u 沿屋檐、v 沿坡向（米 / 2）。"""
    s = 0.0
    for i in range(len(outer)):
        j = (i + 1) % len(outer)
        a, b_, c, d = outer[i], outer[j], inner[j], inner[i]
        k = len(V); L = math.dist(a, b_); sl = math.hypot(math.dist(a, d), zi - zo)
        V += [(a[0], a[1], zo), (b_[0], b_[1], zo), (c[0], c[1], zi), (d[0], d[1], zi)]
        UV += [(s / 2, 0), ((s + L) / 2, 0), ((s + L) / 2, sl / 2), (s / 2, sl / 2)]
        F.append((k, k + 1, k + 2, k + 3)); MI.append(mi); s += L

def band(ring, z0, z1, mi, V, F, UV, MI):
    wall_quads(ring, z0, z1, z0, mi, V, F, UV, MI)

def under(outer_in, outer_out, z, mi, V, F, UV, MI):
    """挑出部分的底面（法线向下）。"""
    for i in range(len(outer_in)):
        j = (i + 1) % len(outer_in)
        k = len(V); a, b_, c, d = outer_in[i], outer_in[j], outer_out[j], outer_out[i]
        V += [(a[0], a[1], z), (d[0], d[1], z), (c[0], c[1], z), (b_[0], b_[1], z)]
        UV += [(0, 0)] * 4; F.append((k, k + 1, k + 2, k + 3)); MI.append(mi)

def slab_ring(poly, z, thick, out, mi, V, F, UV, MI):
    """沿楼体外轮廓挑出 out 米、厚 thick 米的水平挑板（楼层挑板、挑檐）。"""
    ring = poly.buffer(out, join_style=2).difference(poly.buffer(-0.02, join_style=2))
    for g in (ring.geoms if ring.geom_type == 'MultiPolygon' else [ring]):
        if g.geom_type != 'Polygon' or g.area < 0.5: continue
        loops = [ring_ccw(g.exterior.coords)] + [ring_ccw(i.coords, False) for i in g.interiors]
        flat_face(loops, z + thick, mi, V, F, UV, MI)
        band(ring_ccw(g.exterior.coords), z, z + thick, mi, V, F, UV, MI)
        k0 = len(V); flat_face(loops, z, mi, V, F, UV, MI)
        for t in range(len(F) - 1, -1, -1):          # 底面翻转法线
            if min(F[t]) < k0: break
            F[t] = F[t][::-1]

def hip_rect(poly, z, over, pitch, mi, V, F, UV, MI):
    """矩形四坡顶：最小外接矩形 + 出檐 over，坡度 pitch（高 / 半跨）。"""
    r = poly.minimum_rotated_rectangle.buffer(over, join_style=2)
    c = list(r.exterior.coords)[:4]
    e = [np.array(c[(i + 1) % 4]) - np.array(c[i]) for i in range(4)]
    long_i = 0 if np.linalg.norm(e[0]) >= np.linalg.norm(e[1]) else 1
    A_, B_, C_, D_ = [np.array(c[(long_i + k) % 4]) for k in range(4)]   # A→B 为长边
    half = np.linalg.norm(B_ - C_) / 2; h = half * pitch
    u = (B_ - A_) / np.linalg.norm(B_ - A_)
    mid0, mid1 = (A_ + D_) / 2 + u * half, (B_ + C_) / 2 - u * half
    if np.dot(mid1 - mid0, u) < 0: mid0 = mid1 = ((A_ + B_ + C_ + D_) / 4)
    R0, R1 = (*mid0, z + h), (*mid1, z + h)
    P_ = lambda q: (q[0], q[1], z)
    for tri in ((A_, B_, R1, R0), (B_, C_, R1), (C_, D_, R0, R1), (D_, A_, R0)):
        pts = [P_(q) if len(q) == 2 else q for q in tri]
        k = len(V); V += pts
        UV += [(pp[0] / 2 + pp[1] / 2, pp[2] / 2) for pp in pts]
        F.append(tuple(range(k, k + len(pts)))); MI.append(mi)
    ring = [tuple(q) for q in (A_, B_, C_, D_)]
    return ring, z + h

BLD = []                                    # 供查看器使用的楼宇信息
BINFO = {}                                  # 名称 → 楼体信息（地标模块用）
import landmarks
for b in D['buildings']:
    name = b['name'].split(';')[0]
    if b['campus'] and name in landmarks.REPLACE: continue        # 由地标模块整体重建
    # 相邻建筑共用墙面时两面重合会渲染成黑色/闪烁：轮廓各内缩 5 cm
    poly = poly_of(b['rings']).buffer(-0.05, join_style=2)
    if poly.geom_type == 'MultiPolygon': poly = max(poly.geoms, key=lambda g: g.area)
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    if poly.is_empty or poly.geom_type != 'Polygon' or poly.area < 4: continue
    st = STYLE[b['id']]
    hrow = HTAB.get(b['id'], {})
    h = float(hrow.get('高度m') or b['h']); levels = hrow.get('层数', b['levels']) or ''
    g = sample_ring_ground(poly)
    zg = float(g.min()) - Z0                # 最低室外地坪
    zt = zg + h
    zb = zg - 0.8                           # 墙脚埋入地面，避免坡地悬空
    roof = st['屋顶']
    V, F, UV, MI = [], [], [], []
    mats = [fac_mat(st), M['aerial'], M['parapet']]
    def mid(m):
        if m not in mats: mats.append(m)
        return mats.index(m)
    outer = ring_ccw(poly.exterior.coords); holes = [ring_ccw(i.coords, False) for i in poly.interiors]
    inner = poly.buffer(-0.35, join_style=2)
    has_par = roof in ('flat', 'overhang') and st['立面'] not in ('tower', 'small') and inner.geom_type == 'Polygon' and not inner.is_empty and inner.area > 0.3 * poly.area
    ztop = zt + (PARAPET if has_par else 0)
    # 墙身：底层（底层色）/ 标准层 / 檐口色带
    z_base = zg + FLOOR if st['底层色'] and h > 2.5 * FLOOR else None
    z_corn = ztop - 1.2 if st['檐口色'] and h > 6 else None
    for r in [outer] + holes:
        lo = zb
        if z_base: wall_quads(r, zb, z_base, zg, mid(fac_mat(st, base=True)), V, F, UV, MI); lo = z_base
        wall_quads(r, lo, z_corn or ztop, zg, 0, V, F, UV, MI)
        if z_corn: wall_quads(r, z_corn, ztop, zg, mid(solid_mat('立面_檐口', st['檐口色'])), V, F, UV, MI)
    roof_col = st['屋顶色'] or st['航拍屋顶色'] or '#8a8a88'
    if has_par:
        inner = shapely.geometry.polygon.orient(inner, 1.0)
        in_out = ring_ccw(inner.exterior.coords); in_holes = [ring_ccw(i.coords, False) for i in inner.interiors]
        flat_face([outer, in_out[::-1]] + holes, ztop, 1, V, F, UV, MI)           # 女儿墙顶
        for r in [in_out] + in_holes: wall_quads(r, zt, ztop, zg, 2, V, F, UV, MI, inward=True)
        flat_face([in_out] + in_holes, zt, 1, V, F, UV, MI)                       # 屋面
        if roof == 'overhang':                                                   # 大挑檐
            slab_ring(poly, ztop - 0.1, 0.55, 1.8, mid(solid_mat('挑板', st['饰色'] or '#f2f2ef')), V, F, UV, MI)
    elif roof in ('eave', 'hip'):
        R = clean_ring(poly)
        rect_like = poly.area / poly.minimum_rotated_rectangle.area > 0.9 and not holes
        rm = mid(roof_mat(roof_col))
        if roof == 'hip' and rect_like:
            ring_o, _ = hip_rect(poly, zt, 0.9, 0.55, rm, V, F, UV, MI)
            under(ring_ccw([tuple(q) for q in poly.minimum_rotated_rectangle.exterior.coords]), ring_ccw(ring_o), zt, 2, V, F, UV, MI)
        else:
            # 坡檐 / 近似四坡：外圈出檐，向内收到 inset 后接平屋面（复杂轮廓用这种做法，避免直骨架算法）
            mrr = list(poly.minimum_rotated_rectangle.exterior.coords)
            minw = min(math.dist(mrr[0], mrr[1]), math.dist(mrr[1], mrr[2]))
            want = min(minw * 0.3, 7.0) if roof == 'hip' else 1.8
            ok = None
            for inset in (want, want * 0.7, want * 0.5, 1.2):
                I = offset_ring(R, -inset)
                Ip = Polygon(I)
                if Ip.is_valid and Ip.area > 0.15 * poly.area and Polygon(R).contains(Ip): ok = (inset, I); break
            if ok:
                inset, I = ok
                O = offset_ring(R, 0.9)
                rise = inset * (0.55 if roof == 'hip' else 0.75)
                skirt(O, I, zt - 0.2, zt + rise, rm, V, F, UV, MI)
                under(R, O, zt - 0.2, 2, V, F, UV, MI)
                band(O, zt - 0.45, zt - 0.2, rm, V, F, UV, MI)
                if roof == 'hip':
                    flat_face([I], zt + rise, rm, V, F, UV, MI)
                else:                                                           # 坡檐内侧是平屋面（下沉 0.9 m）
                    wall_quads(I, zt + rise - 1.0, zt + rise, zg, 2, V, F, UV, MI, inward=True)
                    flat_face([I], zt + rise - 1.0, 1, V, F, UV, MI)
                ztop = zt + rise
            else:
                flat_face([outer] + holes, zt, 1, V, F, UV, MI)
    else:
        flat_face([outer] + holes, ztop, 1, V, F, UV, MI)
    if str(st['挑板']) == '1':              # 每层横向挑板
        lm = mid(solid_mat('挑板', st['饰色'] or '#f2f2ef'))
        for k in range(1, int(h / FLOOR)):
            slab_ring(poly, zg + k * FLOOR - 0.2, 0.22, 0.65, lm, V, F, UV, MI)
    label = b['name'] or ('建筑 ' + b['id'])
    ob = make_mesh(('建筑_' + label)[:60], [(v[0], v[1], v[2]) for v in V], F, UV, mats, MI,
                   collection='建筑_校内' if b['campus'] else '建筑_周边')
    props = {'名称': b['name'], 'OSM': b['id'], 'OSM类型': b['type'], '层数': str(levels), '高度': round(h, 1),
             '高度来源': hrow.get('来源', b['src']), '依据': hrow.get('依据', b['why']), '校内': bool(b['campus']), '占地': b['area'],
             '外观来源': st['来源'], '外观依据': st['依据']}
    for k, v in props.items(): ob[k] = v
    c = poly.centroid
    BINFO.setdefault(name, {'poly': poly, 'zg': zg, 'zt': zt, 'ztop': ztop, 'st': st, 'ob': ob})
    BLD.append({'name': b['name'], 'x': round(c.x, 1), 'y': round(c.y, 1), 'top': round(ztop, 1), 'campus': b['campus'], 'area': b['area']})

# ---------------------------------------------------------------- 2b. 标志性建筑（参数化精细模型，见 landmarks.py）
from types import SimpleNamespace
def glass_tex(hexc):
    c = hexrgb(hexc); im = Image.new('RGB', (256, 256), c); d = ImageDraw.Draw(im)
    window(d, (0, 0, 255, 255), c)
    for k in range(0, 256, 64): d.line([(k, 0), (k, 256)], fill=(210, 214, 214), width=4); d.line([(0, k), (256, k)], fill=(210, 214, 214), width=4)
    return save(im, 'glass_%02x%02x%02x.jpg' % c)
def clock_tex():
    S_ = 256; im = Image.new('RGB', (S_, S_), (205, 190, 160)); d = ImageDraw.Draw(im)
    d.ellipse([8, 8, S_ - 8, S_ - 8], fill=(40, 70, 110)); d.ellipse([22, 22, S_ - 22, S_ - 22], fill=(246, 246, 242))
    for k in range(12):
        a = math.radians(k * 30); r0, r1 = 92, 108 if k % 3 else 100
        d.line([(128 + r0 * math.sin(a), 128 - r0 * math.cos(a)), (128 + 108 * math.sin(a), 128 - 108 * math.cos(a))], fill=(30, 40, 60), width=6 if k % 3 == 0 else 3)
    d.line([(128, 128), (128 + 55 * math.sin(math.radians(300)), 128 - 55 * math.cos(math.radians(300)))], fill=(20, 24, 30), width=8)
    d.line([(128, 128), (128 + 80 * math.sin(math.radians(60)), 128 - 80 * math.cos(math.radians(60)))], fill=(20, 24, 30), width=5)
    return save(im, 'clock_face.jpg')
WORLD = json.load(open(os.path.join(ROOT, 'game', 'data', 'world.json'), encoding='utf-8')) if os.path.exists(os.path.join(ROOT, 'game', 'data', 'world.json')) else {'gates': []}
DRIVE = {'trunk', 'primary', 'secondary', 'tertiary', 'tertiary_link', 'unclassified', 'residential', 'service', 'living_street'}
def nearest_road(pt):
    P_ = Point(*pt)
    return min((r for r in D['roads'] if r['kind'] in DRIVE), key=lambda r: LineString(r['pts']).distance(P_))
def road_dir_at(pt):
    r = nearest_road(pt); L = LineString(r['pts']); s = L.project(Point(*pt))
    a, b_ = np.array(L.interpolate(max(0, s - 3)).coords[0]), np.array(L.interpolate(min(L.length, s + 3)).coords[0])
    d = b_ - a; d /= np.linalg.norm(d) + 1e-9
    cc = Polygon(D['campus'][0]).centroid
    return d if np.dot(np.array([cc.x, cc.y]) - np.array(pt), d) > 0 else -d
def parallel_lane(pt, within):
    # 离 pt 最近的车道之外、within 米内的另一条车道上的最近点（校门的双车道）
    P_ = Point(*pt); r0 = nearest_road(pt)
    cand = [r for r in D['roads'] if r['kind'] in DRIVE and r is not r0 and LineString(r['pts']).distance(P_) < within]
    if not cand: return None
    r = min(cand, key=lambda r: LineString(r['pts']).distance(P_)); L = LineString(r['pts'])
    return np.array(L.interpolate(L.project(P_)).coords[0])
LM_LABELS = []
FONT = bpy.data.fonts.load('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc')
ctx = SimpleNamespace(make_mesh=make_mesh, material=material, solid_mat=solid_mat, roof_mat=roof_mat, fac_mat=fac_mat,
                      gz=lambda x, y: float(ground(x, y)) - Z0, BINFO=BINFO, D=D, M=M, bpy=bpy, scene=scene, coll=coll, font=FONT,
                      glass_tex=glass_tex, clock_tex=clock_tex, gates=WORLD['gates'], road_dir_at=road_dir_at,
                      road_width_at=lambda pt: float(nearest_road(pt)['width']), parallel_lane=parallel_lane, extra_labels=LM_LABELS)
COLLIDERS = landmarks.build(ctx)
for n_, x_, y_, top_, area_ in LM_LABELS:
    BLD.append({'name': n_, 'x': round(x_, 1), 'y': round(y_, 1), 'top': round(top_, 1), 'campus': True, 'area': area_})
json.dump({'colliders': [[round(x_, 2), round(y_, 2), round(r_, 2), n_] for x_, y_, r_, n_ in COLLIDERS]},
          open(os.path.join(ROOT, 'data', 'landmarks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
print('地标碰撞圆', len(COLLIDERS))
print('建筑', len(BLD))

# ---------------------------------------------------------------- 3. 道路（按地形起伏贴地）
ROAD_Z = {'footway': 0.22, 'path': 0.22, 'steps': 0.22, 'cycleway': 0.22, 'pedestrian': 0.24, 'track': 0.24,
          'service': 0.26, 'living_street': 0.27, 'residential': 0.28, 'unclassified': 0.29}
FOOT = ('footway', 'path', 'steps', 'cycleway', 'pedestrian', 'track')
groups = {'asphalt': ([], [], []), 'paving': ([], [], [])}
EXT_BOX = shapely.box(x0 + 1, y0 + 1, x1 - 1, y1 - 1)
for r in D['roads']:
    line = LineString(r['pts']).intersection(EXT_BOX)
    if line.is_empty: continue
    if line.geom_type != 'LineString': line = max(line.geoms, key=lambda g: g.length)
    n = max(int(line.length / 4), 1)
    P = np.array([line.interpolate(k / n, normalized=True).coords[0] for k in range(n + 1)])
    keep = np.r_[True, np.hypot(*np.diff(P, axis=0).T) > 0.3]; P = P[keep]
    if len(P) < 2: continue
    d = np.gradient(P, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
    nrm = np.column_stack([-d[:, 1], d[:, 0]]) * r['width'] / 2
    Lp, Rp = P + nrm, P - nrm
    dz = ROAD_Z.get(r['kind'], 0.3)
    zL, zR = ground(Lp[:, 0], Lp[:, 1]) - Z0 + dz, ground(Rp[:, 0], Rp[:, 1]) - Z0 + dz
    V, F, UVs = groups['paving' if r['kind'] in FOOT else 'asphalt']
    k = len(V); m = len(P)
    V += [(Lp[i, 0], Lp[i, 1], zL[i]) for i in range(m)] + [(Rp[i, 0], Rp[i, 1], zR[i]) for i in range(m)]
    UVs += [(p[0] / 4, p[1] / 4) for p in Lp] + [(p[0] / 4, p[1] / 4) for p in Rp]
    F += [(k + i + m, k + i + 1 + m, k + i + 1, k + i) for i in range(m - 1)]
for key, (V, F, UVs) in groups.items():
    make_mesh('道路_' + ('车行道' if key == 'asphalt' else '人行道'), V, F, UVs, [M[key]], collection='道路')
print('道路', len(D['roads']))

# ---------------------------------------------------------------- 4. 运动场与水面
def pitch_mat(p):
    if p['kind'] == 'track': return 'track'
    if p['kind'] == 'swimming_pool': return 'pool'
    s = p['sport']
    if s in ('soccer', 'american_football', 'multi') or p['surface'] in ('grass', 'artificial_turf'): return 'turf'
    if s in ('tennis', 'badminton', 'volleyball'): return 'court2'
    return 'court'
order = {'track': 0.10, 'turf': 0.14, 'court': 0.12, 'court2': 0.12, 'pool': 0.12}
groups = {}
for p in sorted(D['pitches'], key=lambda p: -p['area']):
    poly = poly_of(p['rings']); key = pitch_mat(p)
    if poly.geom_type != 'Polygon': continue
    z = level_at(poly) - Z0 + order[key]
    loops = [ring_ccw(poly.exterior.coords)] + [ring_ccw(i.coords, False) for i in poly.interiors]
    V, F, UV, MI = groups.setdefault(key, ([], [], [], []))
    flat_face(loops, z, 0, V, F, UV, MI)
for key, (V, F, UV, MI) in groups.items():
    make_mesh('运动场_' + M[key].name, V, F, UV, [M[key]], collection='运动场')
V, F, UV, MI = [], [], [], []
def lotus_tex():
    # 荷花池（S12）：水面上大片荷叶
    S_ = 512; im = Image.new('RGB', (S_, S_), (34, 58, 52)); d = ImageDraw.Draw(im); rr = np.random.default_rng(5)
    for _ in range(420):
        x_, y_, r_ = rr.uniform(0, S_), rr.uniform(0, S_), rr.uniform(9, 22)
        c = tuple(int(v) for v in rr.uniform([60, 120, 50], [95, 165, 80]))
        for ox in (-S_, 0, S_):
            for oy in (-S_, 0, S_): d.ellipse([x_ + ox - r_, y_ + oy - r_, x_ + ox + r_, y_ + oy + r_], fill=c, outline=tuple(v - 25 for v in c))
    for _ in range(30):
        x_, y_ = rr.uniform(0, S_), rr.uniform(0, S_); d.ellipse([x_ - 4, y_ - 4, x_ + 4, y_ + 4], fill=(236, 150, 170))
    return save(im, 'lotus.jpg')
M['lotus'] = material('荷花池', rough=0.6, image=lotus_tex())
LOTUS = [poly_of(w['rings']) for w in D['water'] if w.get('name') == '荷花池']
LV = ([], [], [], [])
for wp in water_polys:
    if wp.geom_type != 'Polygon': continue
    lotus = any(wp.equals(q) for q in LOTUS)
    tgt = LV if lotus else (V, F, UV, MI)
    k0 = len(tgt[0])
    flat_face([ring_ccw(wp.exterior.coords)] + [ring_ccw(i.coords, False) for i in wp.interiors], level_at(wp) - Z0 - 0.35, 0, *tgt)
    if lotus: tgt[2][k0:] = [(x_ / 12, y_ / 12) for x_, y_, _ in tgt[0][k0:]]     # 荷叶按 12 m 平铺
if V: make_mesh('水面', V, F, UV, [M['water']], collection='水体')
if LV[0]: make_mesh('水面_荷花池', *LV[:3], [M['lotus']], LV[3], collection='水体')
print('运动场', len(D['pitches']), '水体', len(water_polys))

# ---------------------------------------------------------------- 5. 树木（依据航拍树冠布设，避开建筑、道路、场地、水面）
def trees():
    img = np.asarray(Image.open(os.path.join(TEX, 'aerial.jpg')).convert('RGB')).astype(float)
    ih, iw = img.shape[:2]
    R_, G_, B_ = img[..., 0], img[..., 1], img[..., 2]
    canopy = (G_ > R_ * 1.03) & (G_ > B_ * 1.08) & ((R_ + G_ + B_) / 3 < 125)
    ex = Image.new('L', (iw, ih), 0); d = ImageDraw.Draw(ex)
    Pp = lambda x, y: ((x - x0) / (x1 - x0) * iw, (y1 - y) / (y1 - y0) * ih)
    px_m = iw / (x1 - x0)
    for b in D['buildings']: d.polygon([Pp(*q) for q in poly_of(b['rings']).buffer(2).exterior.coords], fill=255)
    for p in D['pitches'] + D['water']: d.polygon([Pp(*q) for q in poly_of(p['rings']).buffer(1).exterior.coords], fill=255)
    for r in D['roads']: d.line([Pp(*q) for q in r['pts']], fill=255, width=max(1, int((r['width'] + 1) * px_m)))
    excl = np.asarray(ex) > 0
    pts = []; cell = 10.0
    for yy in np.arange(y0 + cell / 2, y1, cell):
        for xx in np.arange(x0 + cell / 2, x1, cell):
            jx, jy = xx + rng.uniform(-cell / 3, cell / 3), yy + rng.uniform(-cell / 3, cell / 3)
            c, r = (int(v) for v in Pp(jx, jy))
            if not (3 <= r < ih - 3 and 3 <= c < iw - 3) or excl[r, c]: continue
            if canopy[r - 3:r + 4, c - 3:c + 4].mean() > 0.55: pts.append((jx, jy))
    def tree_mesh(kind):
        me = bmesh.new()
        bmesh.ops.create_cone(me, cap_ends=True, segments=6, radius1=0.22, radius2=0.16, depth=3.0,
                              matrix=__import__('mathutils').Matrix.Translation((0, 0, 1.5)))
        for f in me.faces: f.material_index = 0
        blobs = [((0, 0, 4.6), 2.6, (1, 1, 0.8)), ((1.1, 0.5, 5.6), 1.8, (1, 1, 0.85)), ((-0.9, -0.6, 5.3), 1.7, (1, 1, 0.85))]
        if kind == 'tall': blobs = [((0, 0, 5.5), 2.0, (1, 1, 1.4)), ((0.3, 0.2, 7.6), 1.4, (1, 1, 1.2))]
        for loc, rad, sc in blobs:
            mat = __import__('mathutils').Matrix.Translation(loc) @ __import__('mathutils').Matrix.Diagonal((*sc, 1))
            res = bmesh.ops.create_icosphere(me, subdivisions=1, radius=rad, matrix=mat)
            for v in res['verts']:
                for f in v.link_faces: f.material_index = 1
        m = bpy.data.meshes.new('树_' + kind); me.to_mesh(m); me.free()
        m.materials.append(M['trunk']); m.materials.append(M[{'broad': 'leaf1', 'round': 'leaf2', 'tall': 'leaf3'}[kind]])
        for p in m.polygons: p.use_smooth = p.material_index == 1
        return m
    meshes = {k: tree_mesh(k) for k in ('broad', 'round', 'tall')}
    root = bpy.data.objects.new('树木', None); coll('树木').objects.link(root)
    for i, (x, y) in enumerate(pts):
        kind = rng.choice(['broad', 'round', 'tall'], p=[0.5, 0.35, 0.15])
        o = bpy.data.objects.new(f'树{i}', meshes[kind]); coll('树木').objects.link(o)
        s = rng.uniform(0.8, 1.4)
        o.location = (x, y, float(ground(x, y)) - Z0 - 0.3)
        o.scale = (s, s, s * rng.uniform(0.9, 1.25)); o.rotation_euler = (0, 0, rng.uniform(0, 6.28))
        o.parent = root
    print('树木', len(pts))
trees()

# ---------------------------------------------------------------- 6. 灯光、相机、元数据
world = bpy.data.worlds.new('天空'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes['Background']
bg.inputs['Color'].default_value = (0.42, 0.62, 0.95, 1); bg.inputs['Strength'].default_value = 1.0
sun = bpy.data.objects.new('太阳', bpy.data.lights.new('太阳', 'SUN')); scene.collection.objects.link(sun)
sun.data.energy = 3.8; sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(45), 0, math.radians(150))

def find(name):
    return next((b for b in BLD if b['name'] == name), None)
def gz(x, y): return float(ground(x, y)) - Z0
track = max((p for p in D['pitches'] if p['kind'] == 'track'), key=lambda p: p['area'], default=None)
tc = poly_of(track['rings']).centroid if track else Point(0, 0)
VIEWS = {}   # 名称 → (相机位置, 目标点)，Blender 坐标（Z 上）
def view(key, label, target, off, lens=35):
    tx, ty, tz = target
    VIEWS[key] = {'label': label, 'pos': [round(tx + off[0], 1), round(ty + off[1], 1), round(tz + off[2], 1)],
                  'target': [round(tx, 1), round(ty, 1), round(tz, 1)], 'lens': lens}
view('overview', '全景', (0, 0, gz(0, 0)), (650, -900, 620), 30)
view('northwest', '西北鸟瞰', (0, 50, gz(0, 50)), (-700, 650, 520), 30)
for key, label, name, off in (('library', '田家炳图书馆', '田家炳图书馆', (-110, -140, 70)),
                              ('clock', '钟楼', '钟楼', (90, -120, 45)),
                              ('xianzi', '宪梓体育馆', '宪梓体育馆', (120, -130, 70))):
    b = find(name)
    if b: view(key, label, (b['x'], b['y'], b['top'] * 0.6), off, 30)
view('stadium', '田径场', (tc.x, tc.y, gz(tc.x, tc.y)), (160, -200, 110), 30)
# 与参考照片机位相近的视角（照片编号见 reference/建筑外观依据.md）
eg = find('东校门')
if eg: view('eastgate', '东校门（对照 S10）', (eg['x'] - 60, eg['y'], gz(eg['x'], eg['y']) + 8), (150, 0, 32), 35)
if WORLD['gates']:
    g0 = np.array(WORLD['gates'][0]); d0 = road_dir_at(tuple(g0))
    t0 = g0 + d0 * 100
    view('westgate', '正校门（对照 W3）', (t0[0], t0[1], gz(*t0) + 14), tuple(-d0 * 175) + (0,), 34)
xz = find('宪梓大楼')
if xz: view('lotus', '宪梓大楼与荷花池（对照 S12）', (xz['x'], xz['y'], gz(xz['x'], xz['y']) + 16), (5, -165, -4), 38)
cl = find('钟楼')
if cl: view('clocklow', '钟楼与图书馆（对照 S17）', (cl['x'] - 8, cl['y'] + 28, gz(cl['x'], cl['y']) + 25), (38, -53, -23), 18)
fp = (41.6, 117.5)
view('plaza', '世纪广场（对照 S01）', (fp[0] - 40, fp[1], gz(*fp) + 10), (300, 0, 95), 32)

cams = {}
for key, v in VIEWS.items():
    cam = bpy.data.objects.new('相机_' + v['label'], bpy.data.cameras.new('相机_' + v['label'])); coll('相机').objects.link(cam)
    cam.data.lens = v['lens']; cam.data.clip_end = 8000
    cam.location = v['pos']
    cam.rotation_euler = (Vector(v['target']) - Vector(v['pos'])).to_track_quat('-Z', 'Y').to_euler()
    cams[key] = cam
scene.camera = cams['overview']

LABELS = [b for b in BLD if b['campus'] and b['name'] and not b['name'].startswith(('东', '南', '中'))]
scene['georef'] = json.dumps({**D['georef'], 'z0_m': Z0, 'blender_axes': 'X 东、Y 北、Z 上（m）'}, ensure_ascii=False)
scene['sources'] = json.dumps(D['sources'], ensure_ascii=False)
scene['assumptions'] = json.dumps(ASSUME, ensure_ascii=False)
scene['views'] = json.dumps(VIEWS, ensure_ascii=False)
scene['labels'] = json.dumps([[b['name'], b['x'], b['y'], b['top'], b['area']] for b in sorted(LABELS, key=lambda b: -b['area'])], ensure_ascii=False)
scene['campus_outline'] = json.dumps(D['campus'][0])

# ---------------------------------------------------------------- 7. 自检
bad = [o.name for o in COLL['建筑_校内'].objects if o.type == 'MESH' and '_尖顶' not in o.name and
       min(v.co.z for v in o.data.vertices) > gz(*o.data.vertices[0].co.xy) + 0.01]
print('自检：底部高于地面的建筑', len(bad), bad[:5])
assert not bad

# ---------------------------------------------------------------- 8. 保存、导出、渲染
blend = os.path.join(HERE, 'jiaying-campus.blend')
glb = os.path.join(HERE, 'jiaying-campus.glb')
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=blend, compress=True)
bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB', export_yup=True, export_apply=True, export_extras=True,
                          export_gpu_instances=True, export_cameras=False, export_lights=False,
                          export_image_format='JPEG', export_jpeg_quality=85)
print('保存', blend, os.path.getsize(blend) // 1024, 'KB；GLB', os.path.getsize(glb) // 1024, 'KB')

if RENDER:
    r = scene.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = 1600, 900; r.resolution_percentage = 100
    scene.cycles.device = 'CPU'; scene.cycles.samples = 32; scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'
    only = [a.split('=')[1] for a in sys.argv if a.startswith('--views=')]
    for key, cam in cams.items():
        if only and key not in only[0].split(','): continue
        scene.camera = cam; r.filepath = os.path.join(HERE, f'preview-{key}.png')
        bpy.ops.render.render(write_still=True); print('渲染', r.filepath)
