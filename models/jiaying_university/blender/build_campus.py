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
    '屋顶': '统一为平屋顶 + 0.9 m 女儿墙，屋面贴航拍影像；钟楼加四坡尖顶（示意）',
    '立面': '程序生成的窗格贴图，只表现楼型类别，不是真实立面',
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

def facade(name, wall, style, accent=None, size=512):
    """立面贴图：横向 TEX_BAYS 个开间，纵向 TEX_FLOORS 层（图像底部 = 低层）。"""
    W, Hh = size, size
    im = Image.new('RGB', (W, Hh), wall); d = ImageDraw.Draw(im)
    bw, fh = W / TEX_BAYS, Hh / TEX_FLOORS
    glass, dark, frame = (70, 92, 110), (40, 48, 58), (200, 200, 196)
    for f in range(TEX_FLOORS):
        top = f * fh
        d.line([(0, top + fh - 2), (W, top + fh - 2)], fill=tuple(max(c - 30, 0) for c in wall), width=3)  # 楼层线
        for b in range(TEX_BAYS):
            x = b * bw
            if style == 'teach':        # 通长带形窗 + 竖向窗棂
                d.rectangle([x, top + fh * 0.28, x + bw, top + fh * 0.72], fill=glass)
                d.line([(x + bw / 2, top + fh * 0.28), (x + bw / 2, top + fh * 0.72)], fill=frame, width=4)
                d.line([(x, top + fh * 0.28), (x, top + fh * 0.72)], fill=wall, width=10)
            elif style == 'dorm':       # 阳台：栏板 + 后退的门窗
                d.rectangle([x + 6, top + fh * 0.12, x + bw - 6, top + fh * 0.78], fill=dark)
                d.rectangle([x + bw * 0.18, top + fh * 0.18, x + bw * 0.82, top + fh * 0.6], fill=glass)
                d.rectangle([x + 4, top + fh * 0.58, x + bw - 4, top + fh * 0.84], fill=accent or (236, 232, 222))
                d.line([(x + 4, top + fh * 0.58), (x + bw - 4, top + fh * 0.58)], fill=(150, 150, 150), width=3)
            elif style == 'resid':      # 普通住宅：成对窗
                for k in (0.12, 0.56):
                    d.rectangle([x + bw * k, top + fh * 0.25, x + bw * (k + 0.32), top + fh * 0.7], fill=glass)
                    d.rectangle([x + bw * k, top + fh * 0.25, x + bw * (k + 0.32), top + fh * 0.7], outline=frame, width=3)
            elif style == 'hall':       # 场馆：高侧窗 + 竖向板缝
                d.line([(x, 0), (x, Hh)], fill=tuple(max(c - 18, 0) for c in wall), width=3)
                if f == TEX_FLOORS - 1: d.rectangle([x + 8, top + fh * 0.15, x + bw - 8, top + fh * 0.55], fill=glass)
            elif style == 'canteen':    # 大玻璃窗
                d.rectangle([x + 8, top + fh * 0.18, x + bw - 8, top + fh * 0.8], fill=glass)
                d.line([(x + bw / 3, top + fh * 0.18), (x + bw / 3, top + fh * 0.8)], fill=frame, width=3)
                d.line([(x + 2 * bw / 3, top + fh * 0.18), (x + 2 * bw / 3, top + fh * 0.8)], fill=frame, width=3)
            elif style == 'tower':      # 竖向窄窗
                d.rectangle([x + bw * 0.4, top + fh * 0.2, x + bw * 0.6, top + fh * 0.75], fill=dark)
            elif style == 'small':
                if b % 2 == 0: d.rectangle([x + bw * 0.3, top + fh * 0.3, x + bw * 0.7, top + fh * 0.65], fill=glass)
    return save(noise_blend(im), name)

def tex_flat(name, rgb, amt=0.08, size=256, lines=None):
    im = Image.new('RGB', (size, size), rgb)
    if lines: ImageDraw.Draw(im).rectangle([0, 0, size - 1, size - 1], outline=lines, width=2)
    return save(noise_blend(im, amt, 1.0), name)

FAC = {   # 类别：(墙色, 样式, 名称)
    'teach':   ((232, 230, 222), 'teach',   '立面_教学楼'),
    'dorm':    ((226, 214, 196), 'dorm',    '立面_宿舍'),
    'resid':   ((222, 210, 200), 'resid',   '立面_住宅'),
    'canteen': ((236, 234, 228), 'canteen', '立面_食堂'),
    'hall':    ((210, 214, 218), 'hall',    '立面_场馆'),
    'tower':   ((214, 196, 170), 'tower',   '立面_钟楼'),
    'small':   ((200, 196, 188), 'small',   '立面_附属'),
    'context': ((196, 190, 180), 'resid',   '立面_周边'),
}
M = {k: material(n, rough=0.75, image=facade(f'facade_{k}.jpg', c, s)) for k, (c, s, n) in FAC.items()}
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

BLD = []                                    # 供查看器使用的楼宇信息
for b in D['buildings']:
    # 相邻建筑共用墙面时两面重合会渲染成黑色/闪烁：轮廓各内缩 5 cm
    poly = poly_of(b['rings']).buffer(-0.05, join_style=2)
    if poly.geom_type == 'MultiPolygon': poly = max(poly.geoms, key=lambda g: g.area)
    poly = shapely.geometry.polygon.orient(poly, 1.0)
    if poly.is_empty or poly.geom_type != 'Polygon' or poly.area < 4: continue
    g = sample_ring_ground(poly)
    zg = float(g.min()) - Z0                # 最低室外地坪
    zt = zg + float(b['h'])
    zb = zg - 0.8                           # 墙脚埋入地面，避免坡地悬空
    cls = b['cls'] if b['campus'] else ('small' if b['cls'] == 'small' else 'context')
    V, F, UV, MI = [], [], [], []
    outer = ring_ccw(poly.exterior.coords); holes = [ring_ccw(i.coords, False) for i in poly.interiors]
    inner = poly.buffer(-0.35, join_style=2)
    has_par = cls not in ('tower', 'small') and inner.geom_type == 'Polygon' and not inner.is_empty and inner.area > 0.3 * poly.area
    ztop = zt + (PARAPET if has_par else 0)
    for r in [outer] + holes: wall_quads(r, zb, ztop, zg, 0, V, F, UV, MI)
    if has_par:
        inner = shapely.geometry.polygon.orient(inner, 1.0)
        in_out = ring_ccw(inner.exterior.coords); in_holes = [ring_ccw(i.coords, False) for i in inner.interiors]
        flat_face([outer, in_out[::-1]] + holes, ztop, 1, V, F, UV, MI)           # 女儿墙顶
        for r in [in_out] + in_holes: wall_quads(r, zt, ztop, zg, 2, V, F, UV, MI, inward=True)
        flat_face([in_out] + in_holes, zt, 1, V, F, UV, MI)                       # 屋面
    else:
        flat_face([outer] + holes, ztop, 1, V, F, UV, MI)
    label = b['name'] or ('建筑 ' + b['id'])
    ob = make_mesh(('建筑_' + label)[:60], [(v[0], v[1], v[2]) for v in V], F, UV,
                   [M[cls], M['aerial'], M['parapet']], MI, collection='建筑_校内' if b['campus'] else '建筑_周边')
    if cls == 'tower':                      # 钟楼尖顶（示意）
        c = poly.centroid; r = math.sqrt(poly.area) * 0.62
        cap = make_mesh(label + '_尖顶', [(c.x + r * math.cos(a), c.y + r * math.sin(a), ztop) for a in np.radians([45, 135, 225, 315])] + [(c.x, c.y, ztop + 6)],
                        [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], None, [M['roofcap']], collection='建筑_校内')
        cap.parent = ob
    props = {'名称': b['name'], 'OSM': b['id'], 'OSM类型': b['type'], '层数': str(b['levels']), '高度': round(float(b['h']), 1),
             '高度来源': b['src'], '依据': b['why'], '校内': bool(b['campus']), '占地': b['area']}
    for k, v in props.items(): ob[k] = v
    c = poly.centroid
    BLD.append({'name': b['name'], 'x': round(c.x, 1), 'y': round(c.y, 1), 'top': round(ztop, 1), 'campus': b['campus'], 'area': b['area']})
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
for wp in water_polys:
    if wp.geom_type != 'Polygon': continue
    flat_face([ring_ccw(wp.exterior.coords)] + [ring_ccw(i.coords, False) for i in wp.interiors], level_at(wp) - Z0 - 0.35, 0, V, F, UV, MI)
if V: make_mesh('水面', V, F, UV, [M['water']], collection='水体')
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
bg.inputs['Color'].default_value = (0.7, 0.8, 0.92, 1); bg.inputs['Strength'].default_value = 0.9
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
