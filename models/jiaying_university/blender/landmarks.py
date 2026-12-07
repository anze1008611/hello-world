"""嘉应学院标志性建筑与构筑物的参数化精细模型（由 build_campus.py 调用）。

每个地标都照着网上公开照片建模（照片清单、观察记录与尺寸推算见 ../reference/建筑外观依据.md），
位置与地面高程仍取自 OSM 轮廓与 DEM。照片只作参考，不打包进模型。
返回的碰撞圆（x, y, 半径）写入 data/landmarks.json，供游戏使用。
"""
import math
import numpy as np
from shapely.geometry import Polygon, Point, LineString

REPLACE = {'钟楼'}            # 这些楼不用通用挤出，整体在这里重建


class Geo:
    """简单网格累加器：盒子、棱柱、圆柱、四坡顶等；UV 按米平铺（4 m 一格），贴图材质也能用。"""
    def __init__(self):
        self.V, self.F, self.UV, self.MI, self.mats = [], [], [], [], []

    def m(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)

    def poly(self, pts, mat, uvs=None, s=4.0):
        k = len(self.V); self.V += [tuple(map(float, p)) for p in pts]
        if uvs is None:   # 按面内坐标平铺：取第一条边方向为 u
            p0 = np.array(pts[0], float); e = np.array(pts[1], float) - p0
            e /= np.linalg.norm(e) + 1e-9
            nrm = np.cross(e, np.array(pts[2], float) - p0); nrm /= np.linalg.norm(nrm) + 1e-9
            w = np.cross(nrm, e)
            uvs = [(float(np.dot(np.array(p) - p0, e)) / s, float(np.dot(np.array(p) - p0, w)) / s) for p in pts]
        self.UV += uvs; self.F.append(tuple(range(k, k + len(pts)))); self.MI.append(self.m(mat))

    def prism(self, ring, z0, z1, mat, top=True, bottom=False, top_mat=None, s=4.0):
        """ring 逆时针（从上往下看）。"""
        n = len(ring)
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            self.poly([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], mat, s=s)
        if top: self.poly([(p[0], p[1], z1) for p in ring], top_mat or mat, s=s)
        if bottom: self.poly([(p[0], p[1], z0) for p in ring[::-1]], top_mat or mat, s=s)

    def box(self, cx, cy, z0, sx, sy, h, ang, mat, **kw):
        self.prism(rect(cx, cy, sx, sy, ang), z0, z0 + h, mat, **kw)

    def cyl(self, cx, cy, z0, z1, r, mat, n=24, top=True, r1=None, top_mat=None):
        r1 = r if r1 is None else r1
        ring0 = [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
        ring1 = [(cx + r1 * math.cos(2 * math.pi * k / n), cy + r1 * math.sin(2 * math.pi * k / n)) for k in range(n)]
        circ = 2 * math.pi * max(r, r1)
        for i in range(n):
            j = (i + 1) % n
            u0, u1 = circ * i / n / 4, circ * (i + 1) / n / 4
            self.poly([(*ring0[i], z0), (*ring0[j], z0), (*ring1[j], z1), (*ring1[i], z1)], mat,
                      uvs=[(u0, z0 / 4), (u1, z0 / 4), (u1, z1 / 4), (u0, z1 / 4)])
        if top and r1 > 0: self.poly([(*p, z1) for p in ring1], top_mat or mat)

    def pyramid(self, cx, cy, z0, sx, sy, h, ang, mat, top=0.0):
        """四坡攒尖（top > 0 时顶部留一个小平台）。"""
        lo = rect(cx, cy, sx, sy, ang); hi = rect(cx, cy, top, top * sy / sx, ang) if top else [(cx, cy)] * 4
        for i in range(4):
            j = (i + 1) % 4
            pts = [(*lo[i], z0), (*lo[j], z0), (*hi[j], z0 + h)] + ([(*hi[i], z0 + h)] if top else [])
            self.poly(pts, mat, s=2.0)
        if top: self.poly([(*p, z0 + h) for p in hi], mat)

    def hip(self, cx, cy, z0, sx, sy, h, ang, mat):
        """矩形四坡顶，屋脊沿 sx 方向。"""
        ca, sa = math.cos(ang), math.sin(ang)
        P = lambda u, v, z: (cx + u * ca - v * sa, cy + u * sa + v * ca, z)
        hx, hy = sx / 2, sy / 2; rr = max(hx - hy, 0)
        A, B, C, D = P(-hx, -hy, z0), P(hx, -hy, z0), P(hx, hy, z0), P(-hx, hy, z0)
        R0, R1 = P(-rr, 0, z0 + h), P(rr, 0, z0 + h)
        self.poly([A, B, R1, R0], mat, s=2.0); self.poly([B, C, R1], mat, s=2.0)
        self.poly([C, D, R0, R1], mat, s=2.0); self.poly([D, A, R0], mat, s=2.0)
        self.poly([A, D, C, B], mat)                # 檐下

    def build(self, ctx, name, collection='地标'):
        if not self.V: return None
        return ctx.make_mesh(name, self.V, self.F, self.UV, self.mats, self.MI, collection=collection)


def rect(cx, cy, sx, sy, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + u * ca - v * sa, cy + u * sa + v * ca) for u, v in ((-sx / 2, -sy / 2), (sx / 2, -sy / 2), (sx / 2, sy / 2), (-sx / 2, sy / 2))]


def mrr(poly):
    """最小外接矩形 → (中心 x, y, 长边, 短边, 长边方向角)。"""
    c = list(poly.minimum_rotated_rectangle.exterior.coords)
    e1, e2 = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    if e1 >= e2: ang = math.atan2(c[1][1] - c[0][1], c[1][0] - c[0][0]); L, W = e1, e2
    else: ang = math.atan2(c[2][1] - c[1][1], c[2][0] - c[1][0]); L, W = e2, e1
    cc = poly.minimum_rotated_rectangle.centroid
    return cc.x, cc.y, L, W, ang


def text(ctx, body, x, y, z, normal_ang, size, mat, depth=0.08, name='文字'):
    """立体中文字（文泉驿正黑），竖直放置，正面朝向 normal_ang（弧度，xy 平面）。"""
    bpy = ctx.bpy
    cu = bpy.data.curves.new(name, 'FONT'); cu.body = body; cu.font = ctx.font
    cu.size = size; cu.extrude = depth; cu.resolution_u = 2; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'
    tmp = bpy.data.objects.new(name + '_tmp', cu); ctx.scene.collection.objects.link(tmp)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp); bpy.data.curves.remove(cu)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); ctx.coll('地标').objects.link(ob)
    ob.rotation_euler = (math.pi / 2, 0, math.atan2(math.cos(normal_ang), -math.sin(normal_ang)))
    ob.location = (x, y, z)
    return ob


def build(ctx):
    """ctx：make_mesh, material, solid_mat, roof_mat, fac_mat, gz(x, y), BINFO, D, M, bpy, scene, coll, font, tex(name, img)"""
    col = []            # 碰撞圆 (x, y, r, 说明)
    S = ctx.solid_mat
    stone = S('地标_米黄石材', '#cdb99a', 0.6)
    white = S('地标_白色石材', '#efeee8', 0.55)
    granite = S('地标_红色花岗岩', '#7e3a30', 0.5)
    slate = S('地标_灰蓝屋面', '#55657a', 0.5)
    dark = S('地标_暗部', '#5d6466', 0.9)
    teal = ctx.material('地标_钟楼玻璃', rough=0.25, image=ctx.glass_tex('#3f9ea6'))
    gold = S('地标_金色字', '#d8b24a', 0.35)
    red_plaque = S('地标_匾额底', '#7a1f1a', 0.5)

    def bld(name, key):
        for n, b in ctx.BINFO.items():
            if n == name: return b
        return None

    # ------------------------------------------------------------ 1. 钟楼（S32 S41 S43 W2 S17）
    b = next((b for b in ctx.D['buildings'] if b['name'] == '钟楼' and b['campus']), None)
    if b:
        g = Geo(); p = Polygon(b['rings'][0]); cx, cy, L, W, ang = mrr(p)
        z = min(ctx.gz(*q) for q in p.exterior.coords) - 0.6
        w = max(W, 7.0)
        g.box(cx, cy, z, w + 6, w + 6, 1.8, ang, granite)                  # 红色花岗岩基座
        z0 = z + 1.8; H1, H2 = 14.0, 25.5                                   # 下部开敞阳台段 / 上部玻璃段
        pier = 1.5
        for sx in (-1, 1):                                                  # 四角石材墩柱
            for sy in (-1, 1):
                ux, uy = sx * (w / 2 - pier / 2), sy * (w / 2 - pier / 2)
                g.box(cx + ux * math.cos(ang) - uy * math.sin(ang), cy + ux * math.sin(ang) + uy * math.cos(ang), z0, pier, pier, H2, ang, stone)
        g.box(cx, cy, z0, w - 0.9, w - 0.9, H1, ang, dark, top=False)       # 下段凹进的暗部
        for k in range(1, int(H1 / 2.8) + 1):                               # 阳台楼板
            g.box(cx, cy, z0 + k * 2.8 - 0.35, w - 0.2, w - 0.2, 0.35, ang, stone)
        g.box(cx, cy, z0 + H1, w - 0.7, w - 0.7, H2 - H1, ang, teal)        # 上段蓝绿玻璃
        for k in (0.25, 0.5, 0.75):                                         # 玻璃段石材横梁
            g.box(cx, cy, z0 + H1 + (H2 - H1) * k, w - 0.5, w - 0.5, 0.3, ang, stone)
        zc = z0 + H2
        g.box(cx, cy, zc, w + 0.6, w + 0.6, 0.5, ang, stone)                # 挑台
        for k in range(4):                                                  # 栏杆
            a = ang + k * math.pi / 2; ox, oy = math.cos(a) * (w / 2 + 0.25), math.sin(a) * (w / 2 + 0.25)
            g.box(cx + ox, cy + oy, zc + 0.5, 0.08 if k % 2 == 0 else w + 0.6, w + 0.6 if k % 2 == 0 else 0.08, 1.0, ang, dark)
        g.box(cx, cy, zc + 0.5, w - 0.4, w - 0.4, 5.2, ang, stone)          # 钟台
        g.box(cx, cy, zc + 5.7, w + 0.4, w + 0.4, 0.45, ang, white)         # 檐口
        g.pyramid(cx, cy, zc + 6.15, w + 0.9, w + 0.9, 6.0, ang, slate, top=0.6)
        g.cyl(cx, cy, zc + 12.1, zc + 15.5, 0.12, white, n=6, r1=0.03)     # 尖顶
        clock = ctx.material('地标_钟面', rough=0.4, image=ctx.clock_tex())
        for k in range(4):                                                  # 四面钟
            a = ang + k * math.pi / 2; n_ = np.array([math.cos(a), math.sin(a)]); t_ = np.array([-n_[1], n_[0]])
            c = np.array([cx, cy]) + n_ * ((w - 0.4) / 2 + 0.03); r = 1.75; zm = zc + 3.1
            pts = [(*(c - t_ * r), zm - r), (*(c + t_ * r), zm - r), (*(c + t_ * r), zm + r), (*(c - t_ * r), zm + r)]
            g.poly(pts, clock, uvs=[(0, 0), (1, 0), (1, 1), (0, 1)])
        ob = g.build(ctx, '地标_钟楼')
        ob['名称'] = '钟楼'; ob['OSM'] = b['id']; ob['OSM类型'] = b['type']; ob['层数'] = ''; ob['高度'] = round(zc + 15.5 - z, 1)
        ob['高度来源'] = '照片推算'; ob['依据'] = '以 6 层图书馆为尺：塔身约 27 m，钟台 + 尖顶约 14 m'; ob['校内'] = True; ob['占地'] = b['area']
        ob['外观来源'] = '照片'; ob['外观依据'] = 'S32 S41 S43 W2：米黄花岗岩塔身、四角墩柱、下段开敞阳台、上段蓝绿玻璃、四面钟、灰蓝四坡尖顶、红色基座'
        ctx.extra_labels.append(('钟楼', cx, cy, zc + 15.5, b['area']))
        col.append((cx, cy, (w + 6) / 2 * 1.2, '钟楼基座'))

    # ------------------------------------------------------------ 2. 世纪广场：圆形喷泉 + 旗杆（S01 S16 W1 W2）
    fw = min((w for w in ctx.D['water'] if not w.get('name')), key=lambda w: Point(41.6, 117.5).distance(Polygon(w['rings'][0])))
    fp = Polygon(fw['rings'][0])
    if fp.area < 600 and fp.distance(Point(41.6, 117.5)) < 5:
        g = Geo(); c = fp.centroid; r = math.sqrt(fp.area / math.pi); z = ctx.gz(c.x, c.y)
        pool = S('地标_池壁深色石材', '#3d4450', 0.4)
        g.cyl(c.x, c.y, z - 0.6, z + 0.45, r + 0.6, white, n=48, top=False)            # 池沿
        g.cyl(c.x, c.y, z + 0.45, z + 0.45, r + 0.6, white, n=48, r1=r, top=False)
        g.cyl(c.x, c.y, z - 0.3, z + 0.1, r * 0.62, pool, n=40)                       # 同心圆台
        g.cyl(c.x, c.y, z + 0.1, z + 0.5, r * 0.35, white, n=32)
        g.cyl(c.x, c.y, z + 0.5, z + 1.1, 1.0, white, n=16)
        spray = ctx.material('地标_喷泉水柱', (0.85, 0.92, 0.96), 0.1)
        g.cyl(c.x, c.y, z + 1.1, z + 5.5, 0.55, spray, n=12, r1=0.05, top=False)       # 中心水柱
        for k in range(12):                                                         # 环形水柱
            a = 2 * math.pi * k / 12; px, py = c.x + math.cos(a) * r * 0.5, c.y + math.sin(a) * r * 0.5
            g.cyl(px, py, z + 0.1, z + 2.4, 0.18, spray, n=6, r1=0.03, top=False)
        g.build(ctx, '地标_世纪广场喷泉')
        col.append((c.x, c.y, r + 0.6, '世纪广场喷泉'))
        lib = bld('田家炳图书馆', None)
        if lib:                                     # 旗杆：喷泉与图书馆之间的轴线上（S01 W2）
            lc = lib['poly'].centroid; d = np.array([lc.x - c.x, lc.y - c.y]); d /= np.linalg.norm(d)
            fx, fy = c.x + d[0] * (r + 9), c.y + d[1] * (r + 9)
            g = Geo(); zf = ctx.gz(fx, fy)
            g.box(fx, fy, zf - 0.3, 3.2, 3.2, 0.9, 0, white)
            g.cyl(fx, fy, zf + 0.6, zf + 18, 0.12, S('地标_不锈钢', '#c9ccd0', 0.25), n=8, r1=0.07)
            flag = S('地标_国旗红', '#d0231c', 0.8)
            g.poly([(fx, fy, zf + 17.8), (fx + 2.7 * d[1], fy - 2.7 * d[0], zf + 17.6), (fx + 2.7 * d[1], fy - 2.7 * d[0], zf + 15.9), (fx, fy, zf + 16.0)], flag)
            g.poly([(fx, fy, zf + 16.0), (fx + 2.7 * d[1], fy - 2.7 * d[0], zf + 15.9), (fx + 2.7 * d[1], fy - 2.7 * d[0], zf + 17.6), (fx, fy, zf + 17.8)], flag)
            g.build(ctx, '地标_世纪广场旗杆')
            col.append((fx, fy, 1.8, '旗杆基座'))

    # ------------------------------------------------------------ 3. 东校门牌坊（S02 S10）
    bn = bld('百年纪念大楼', None)
    road = None
    for r_ in ctx.D['roads']:
        if r_.get('name') == '学院路' and LineString(r_['pts']).distance(Point(470, -86)) < 30: road = LineString(r_['pts']); break
    if bn and road:
        yc = bn['poly'].centroid.y
        hit = road.intersection(LineString([(bn['poly'].centroid.x, yc), (bn['poly'].centroid.x + 400, yc)]))
        rx = hit.x if hit.geom_type == 'Point' else min(q.x for q in hit.geoms)
        gx = rx - 27.0                              # 牌坊在半圆广场西侧，广场半径约 25 m（航拍）
        z = ctx.gz(gx, yc)
        g = Geo()
        plaza = S('地标_广场铺装', '#d9d6cf', 0.8)
        arc = [(gx, yc - 25)] + [(gx + 25 * math.sin(t), yc - 25 * math.cos(t)) for t in np.linspace(0, math.pi, 33)][1:-1] + [(gx, yc + 25)]
        g.prism([(gx - 2, yc + 25), (gx - 2, yc - 25)] + arc, z - 0.4, z + 0.12, plaza, top=True)
        tile = ctx.roof_mat('#e6e3da')
        # 三门四柱（按照片比例，整体放大到中门宽 10.5 m、顶高约 18 m；侧门宽 6.5 m）
        CW, SW, PW = 10.5, 6.5, 2.1
        ys = [-(CW / 2 + PW + SW + PW / 2), -(CW / 2 + PW / 2), CW / 2 + PW / 2, CW / 2 + PW + SW + PW / 2]
        for y_ in ys:
            g.box(gx, yc + y_, z, 2.3, PW, 10.5 if abs(y_) > CW else 12.6, 0, white)
            g.box(gx, yc + y_, z, 2.9, PW + 0.6, 0.9, 0, white)                    # 柱础
            col.append((gx, yc + y_, 1.5, '东校门牌坊柱'))
        for side in (-1, 1):                                                     # 侧门额枋 + 屋顶
            yy = side * (CW / 2 + PW + SW / 2)
            g.box(gx, yc + yy, z + 8.4, 2.0, SW + 2 * PW, 2.1, 0, white)
            g.box(gx, yc + yy, z + 10.5, 1.8, SW + 1.2, 0.5, 0, white)
            g.hip(gx, yc + yy, z + 11.0, SW + 2 * PW + 3.2, 4.4, 1.7, math.pi / 2, tile)
        g.box(gx, yc, z + 9.9, 2.2, CW + 2 * PW + 0.4, 2.7, 0, white)              # 中门额枋
        g.box(gx, yc, z + 12.6, 1.9, CW + 0.6, 2.2, 0, white)                      # 中门上层
        g.hip(gx, yc, z + 14.8, CW + 2 * PW + 4.4, 5.0, 1.5, math.pi / 2, tile)    # 中门下檐
        g.box(gx, yc, z + 16.3, 1.7, 7.0, 1.5, 0, white)
        g.hip(gx, yc, z + 17.8, 10.0, 4.2, 1.8, math.pi / 2, tile)                 # 中门上檐
        g.box(gx + 1.15, yc, z + 12.8, 0.12, 6.4, 1.7, 0, red_plaque)             # 匾额（朝东）
        for side in (-1, 1):                                                     # 两侧门卫室 + 围墙
            yy = side * 22.5
            g.box(gx - 1, yc + yy, z, 7.0, 6.0, 4.0, 0, white)
            g.hip(gx - 1, yc + yy, z + 4.0, 7.2, 8.4, 1.5, math.pi / 2, tile)
            col.append((gx - 1, yc + yy, 4.2, '东校门门卫室'))
            g.box(gx - 1, yc + side * 28.5, z, 0.6, 5.0, 1.4, 0, white)
        g.build(ctx, '地标_东校门牌坊')
        text(ctx, '嘉应学院', gx + 1.25, yc, z + 13.65, 0.0, 1.2, gold, name='地标_东校门题字')
        ctx.extra_labels.append(('东校门', gx, yc, z + 19.6, 3000))

    # ------------------------------------------------------------ 4. 正校门（西校门，W3 S09）
    gate = ctx.gates[0]
    dirv = ctx.road_dir_at(gate)                 # 进校方向（单位向量，指向校内）
    if dirv is not None:
        gxy = np.array(gate); nrm = np.array([-dirv[1], dirv[0]])
        # 正校门是进出两条车道、中间隔一条绿化带（W3）：找与校门车道平行的另一条车道，门柱立在两条车道外侧
        lane2 = ctx.parallel_lane(gate, 20.0)
        wd = ctx.road_width_at(gate)
        if lane2 is not None:
            sep = float(np.dot(lane2 - gxy, nrm)); gxy = gxy + nrm * sep / 2; half = abs(sep) / 2 + wd / 2 + 3.0; med = abs(sep) - wd
        else:
            half = wd / 2 + 3.0; med = 0
        z = ctx.gz(*gxy)
        pink = S('地标_正校门粉色石材', '#e2a896', 0.6)
        g = Geo(); ang = math.atan2(dirv[1], dirv[0])
        for side in (-1, 1):
            q = gxy + nrm * side * half
            g.box(q[0], q[1], z - 0.3, 2.4, 2.4, 7.6, ang, pink)                   # 方形门柱
            g.box(q[0], q[1], z + 7.3, 3.0, 3.0, 0.7, ang, white)                 # 柱帽
            g.box(q[0], q[1], z + 8.0, 2.2, 2.2, 0.5, ang, white)
            g.box(q[0], q[1], z - 0.3, 3.0, 3.0, 1.0, ang, white)                 # 柱础
            col.append((q[0], q[1], 1.6, '正校门门柱'))
            q2 = gxy + nrm * side * (half + 7.0) - dirv * 1.0                     # 门卫室
            g.box(q2[0], q2[1], z - 0.3, 6.0, 9.0, 3.6, ang, pink)
            g.box(q2[0], q2[1], z + 3.3, 7.0, 10.0, 0.5, ang, white)
            col.append((q2[0], q2[1], 4.5, '正校门门卫室'))
            q4 = gxy + nrm * side * (half + 13) - dirv * 1.0                      # 石狮（示意）
            g.box(q4[0], q4[1], z - 0.3, 1.6, 1.0, 1.4, ang, S('地标_石狮', '#b9b3a6', 0.7))
        # 校训石（W3：门内中轴、两条车道之间的绿化带上）
        L_ = max(3.0, min(9.0, med - 1.6)); q = gxy + dirv * 14
        g.box(q[0], q[1], z - 0.3, 1.2, L_, 1.6, ang, S('地标_校训石', '#e8e4da', 0.6))
        for k in (-1, 0, 1): col.append((*(q + nrm * k * (L_ / 2 - 0.7)), 0.8, '校训石'))
        g.build(ctx, '地标_正校门')
        text(ctx, '勤俭诚信 立己树人', *(q - dirv * 0.62), z + 0.75, math.atan2(-dirv[1], -dirv[0]), min(0.85, L_ / 8.5),
             S('地标_红字', '#a1241c', 0.5), name='地标_校训石题字')
        text(ctx, '嘉应学院', *(gxy + nrm * (half + 7.0) - dirv * 5.6), z + 2.2, math.atan2(-dirv[1], -dirv[0]), 1.1, gold, name='地标_正校门门卫室题字')

    # ------------------------------------------------------------ 5. 何侨生大楼：中部绿玻璃塔 + 圆盘（W3 S09，航拍见圆形屋顶）
    hq = bld('何侨生大楼', None)
    if hq:
        g = Geo(); cx, cy = -67.0, 237.0; zt = hq['zt']
        greenglass = ctx.material('地标_绿色玻璃', rough=0.25, image=ctx.glass_tex('#3f9a88'))
        g.cyl(cx, cy, zt - 0.5, zt + 5.0, 8.6, greenglass, n=40, top=False)
        g.cyl(cx, cy, zt + 5.0, zt + 5.8, 10.2, white, n=40)
        g.cyl(cx, cy, zt + 5.0, zt + 5.0, 10.2, white, n=40, r1=8.6, top=False)
        g.cyl(cx, cy, zt + 5.8, zt + 7.6, 4.0, white, n=24)
        g.build(ctx, '地标_何侨生大楼圆盘')

    # ------------------------------------------------------------ 6. 宪梓大楼：中部加高两层 + 顶部机房（S12 W4）
    xz = bld('宪梓大楼', None)
    if xz:
        g = Geo(); cx, cy, L, W, ang = mrr(xz['poly']); zt = xz['zt']
        wallm = ctx.fac_mat(xz['st'])
        g.box(cx, cy, zt, L * 0.34, W * 0.9, 6.6, ang, wallm, top_mat=S('地标_屋面灰', '#9a9b97', 0.9))
        g.box(cx, cy, zt + 6.6, L * 0.34 + 0.6, W * 0.9 + 0.6, 0.6, ang, white)
        g.box(cx, cy, zt + 7.2, L * 0.16, W * 0.45, 3.0, ang, white)
        g.build(ctx, '地标_宪梓大楼顶部')

    # ------------------------------------------------------------ 7. 百年纪念大楼：中部塔楼 + 东侧柱廊（S10 S02）
    bn = bld('百年纪念大楼', None)
    if bn:
        g = Geo(); p = bn['poly']; c = p.centroid; zt = bn['zt']; ztop = bn['ztop']
        wallm = ctx.fac_mat(bn['st']); tile = ctx.roof_mat(bn['st']['屋顶色'] or '#5a6170')
        g.box(c.x, c.y, zt - 1, 22, 30, 8.0, 0, wallm, top=False)
        g.box(c.x, c.y, zt + 7, 23.5, 31.5, 0.5, 0, white)
        g.hip(c.x, c.y, zt + 7.5, 32.5, 24.5, 4.2, math.pi / 2, tile)
        ex = p.bounds[2]                                                    # 东立面柱廊
        zc = ctx.gz(ex, c.y)
        for k in range(-3, 4):
            g.cyl(ex + 4.5, c.y + k * 3.2, zc - 0.3, zc + 9.5, 0.55, white, n=12)
        g.box(ex + 2.6, c.y, zc + 9.5, 5.6, 22.8, 1.2, 0, white)
        g.box(ex + 3.0, c.y, zc - 0.8, 9.0, 26, 0.9, 0, white)
        g.build(ctx, '地标_百年纪念大楼塔楼')
        for k in range(-3, 4): col.append((ex + 4.5, c.y + k * 3.2, 0.7, '百年纪念大楼柱廊'))

    # ------------------------------------------------------------ 8. 南校门（老校门，S08：方柱 + 横梁“嘉應大學”；位置为推测）
    if len(ctx.gates) > 2:
        gate = ctx.gates[2]; dirv = ctx.road_dir_at(gate)
        if dirv is not None:
            gxy = np.array(gate); nrm = np.array([-dirv[1], dirv[0]]); z = ctx.gz(*gxy); ang = math.atan2(dirv[1], dirv[0])
            half = ctx.road_width_at(gate) / 2 + 1.4
            con = S('地标_水刷石', '#a8a69c', 0.85)
            g = Geo()
            for side in (-1, 1):
                q = gxy + nrm * side * half
                g.box(q[0], q[1], z - 0.3, 1.5, 1.5, 7.8, ang, con)
                col.append((q[0], q[1], 1.1, '南校门门柱'))
            g.box(gxy[0], gxy[1], z + 6.2, 1.2, 2 * half + 1.5, 1.6, ang, con)
            g.build(ctx, '地标_南校门')
            for sgn in (1, -1):
                text(ctx, '嘉應大學', *(gxy + dirv * 0.62 * sgn), z + 7.0, math.atan2(dirv[1] * sgn, dirv[0] * sgn), 1.0,
                     S('地标_红字', '#a1241c', 0.5), name='地标_南校门题字')

    # ------------------------------------------------------------ 9. 荷花池石栏杆（S12 W4）
    lp = next((w for w in ctx.D['water'] if w.get('name') == '荷花池'), None)
    if lp:
        g = Geo(); ring = Polygon(lp['rings'][0]).buffer(0.4).exterior
        n = max(int(ring.length / 3.0), 8)
        pts = [ring.interpolate(k / n, normalized=True).coords[0] for k in range(n)]
        rail = S('地标_石栏杆', '#d8d5cc', 0.7)
        for i, q in enumerate(pts):
            zq = ctx.gz(*q)
            g.box(q[0], q[1], zq - 0.2, 0.25, 0.25, 1.15, 0, rail)
            q2 = pts[(i + 1) % n]; zq2 = ctx.gz(*q2)
            d = np.array(q2) - np.array(q); L = np.linalg.norm(d); a = math.atan2(d[1], d[0])
            m = (np.array(q) + np.array(q2)) / 2
            g.box(m[0], m[1], min(zq, zq2) + 0.75, L, 0.16, 0.18, a, rail)
        g.build(ctx, '地标_荷花池栏杆')
    return col
