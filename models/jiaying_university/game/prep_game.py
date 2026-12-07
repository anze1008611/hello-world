"""《嘉园飞驰》：从校园模型数据生成游戏世界数据 game/data/world.json。

输入（由 ../prep_data.py 生成）：data/campus.json、data/terrain.npz、heights.csv
输出：game/data/world.json，内容如下（坐标 X 东、Y 北、Z 上，单位米；Z 与 blender/jiaying-campus.glb 一致）
  hm        高程网格 {w, h, x0, y0, grid, z0, b64}，b64 为行主序 Int16（厘米），第 0 行对应 y0
  buildings 2D 轮廓 + 高度 + 底面高程（碰撞、相机遮挡、小地图）
  water / pitches  多边形（落水 / 场地内开车加星）
  roads     折线 + 宽度 + 是否车行（小地图）
  graph     路网图 {nodes:[[x,y]], edges:[[a,b,len,drive]]}（巡逻车与对手寻路）
  gates     校门：车行道与校界的交点（测速点、出生点）
  places    任务地点 {名称: {x, y, door:[x,y], heading}}，door 为离建筑最近的车行道上的点
  parking   停车点 [x, y, heading]
用法：/home/user/bpyenv/bin/python game/prep_game.py
"""
import base64, csv, json, math, os
import numpy as np
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import unary_union, nearest_points

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = json.load(open(os.path.join(ROOT, 'data', 'campus.json'), encoding='utf-8'))
T = np.load(os.path.join(ROOT, 'data', 'terrain.npz'))
H = T['H'].astype(float)
Z0 = math.floor(H.min()) - 2.0                     # 与 blender/build_campus.py 相同：场景 Z = 0 对应的海拔
GX0, GY0, GRID = float(T['x0']), float(T['y0']), float(T['grid'])
x0, x1, y0, y1 = D['extent']
DRIVE = {'trunk', 'primary', 'secondary', 'tertiary', 'tertiary_link', 'unclassified', 'residential',
         'service', 'living_street'}
r2 = lambda v: round(float(v), 2)

def ground(x, y):
    fx, fy = (x - GX0) / GRID, (y - GY0) / GRID
    i, j = min(max(int(fy), 0), H.shape[0] - 2), min(max(int(fx), 0), H.shape[1] - 2)
    tx, ty = min(max(fx - j, 0), 1), min(max(fy - i, 0), 1)
    return (H[i, j] * (1 - tx) * (1 - ty) + H[i, j + 1] * tx * (1 - ty)
            + H[i + 1, j] * (1 - tx) * ty + H[i + 1, j + 1] * tx * ty) - Z0

# ---------------------------------------------------------------- 高程
hm16 = np.round((H - Z0) * 100).astype('<i2')
hm = {'w': int(H.shape[1]), 'h': int(H.shape[0]), 'x0': GX0, 'y0': GY0, 'grid': GRID, 'z0': Z0,
      'b64': base64.b64encode(hm16.tobytes()).decode()}

# ---------------------------------------------------------------- 建筑
HT = {r['osm_id']: r for r in csv.DictReader(open(os.path.join(ROOT, 'heights.csv'), encoding='utf-8-sig'))}
buildings, bpolys = [], []
for b in D['buildings']:
    poly = Polygon(b['rings'][0], b['rings'][1:]).buffer(-0.05)
    if poly.is_empty: continue
    if isinstance(poly, MultiPolygon): poly = max(poly.geoms, key=lambda g: g.area)
    h = float(HT[b['id']]['高度m']) if b['id'] in HT else 10.0
    zb = min(ground(x, y) for x, y in poly.exterior.coords)
    buildings.append({'id': b['id'], 'name': b['name'].split(';')[0], 'h': round(h, 1), 'z': r2(zb),
                      'campus': b['campus'],
                      'rings': [[[r2(x), r2(y)] for x, y in poly.exterior.coords[:-1]]]
                               + [[[r2(x), r2(y)] for x, y in i.coords[:-1]] for i in poly.interiors]})
    bpolys.append(poly)
BLD = unary_union(bpolys)

polys = lambda items: [{'name': it.get('name', ''), 'rings': it['rings']} for it in items]
water = polys(D['water'])
WATER = unary_union([Polygon(w['rings'][0], w['rings'][1:]).buffer(0) for w in water])
pitches = [{'sport': p.get('sport', ''), 'kind': p['kind'], 'rings': p['rings']} for p in D['pitches']]

# ---------------------------------------------------------------- 道路与路网
EXT = Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]).buffer(-2)
roads, node_id, nodes, edges = [], {}, [], {}
def nid(p):
    k = (round(p[0], 1), round(p[1], 1))
    if k not in node_id: node_id[k] = len(nodes); nodes.append([r2(p[0]), r2(p[1])])
    return node_id[k]
for r in D['roads']:
    line = LineString(r['pts']).intersection(EXT)
    parts = [line] if line.geom_type == 'LineString' else list(getattr(line, 'geoms', []))
    drive = r['kind'] in DRIVE
    for part in parts:
        if part.is_empty or part.length < 1: continue
        pts = [[r2(x), r2(y)] for x, y in part.coords]
        roads.append({'kind': r['kind'], 'name': r.get('name', ''), 'width': r['width'], 'drive': drive, 'pts': pts})
        for a, b in zip(pts, pts[1:]):
            ia, ib = nid(a), nid(b)
            if ia == ib: continue
            key = (min(ia, ib), max(ia, ib))
            L = math.dist(a, b)
            # 长边按 15 m 细分，方便寻路时“就近上路”
            edges[key] = [ia, ib, round(L, 2), drive]
# 细分长边
final_edges = []
for ia, ib, L, drive in edges.values():
    n = max(1, int(L // 15))
    prev = ia
    for k in range(1, n + 1):
        if k == n: cur = ib
        else:
            t = k / n; a, b = nodes[ia], nodes[ib]
            cur = len(nodes); nodes.append([r2(a[0] + (b[0] - a[0]) * t), r2(a[1] + (b[1] - a[1]) * t)])
        final_edges.append([prev, cur, round(L / n, 2), drive])
        prev = cur

# OSM 里有的车行道穿过楼宇轮廓（骑楼、架空层或轮廓偏差）：车开不过去，这些边不参与车行寻路
BLD_IN = BLD.buffer(-0.8)
blocked = 0
for e in final_edges:
    if e[3] and LineString([nodes[e[0]], nodes[e[1]]]).intersection(BLD_IN).length > 0.5:
        e[3] = False; blocked += 1
print('穿过楼宇、不可通车的路段：%d 段' % blocked)

# 车行道连通分量
adj = {i: [] for i in range(len(nodes))}
for a, b, L, d in final_edges:
    if d: adj[a].append(b); adj[b].append(a)
comp, cid = {}, 0
for s in range(len(nodes)):
    if s in comp or not adj[s]: continue
    stack = [s]; comp[s] = cid
    while stack:
        u = stack.pop()
        for v in adj[u]:
            if v not in comp: comp[v] = cid; stack.append(v)
    cid += 1
sizes = {}
for c in comp.values(): sizes[c] = sizes.get(c, 0) + 1
MAIN = max(sizes, key=sizes.get)
main_lines = [LineString([nodes[a], nodes[b]]) for a, b, L, d in final_edges if d and comp.get(a) == MAIN]
MAINNET = unary_union(main_lines)

# ---------------------------------------------------------------- 校门（车行道与校界交点）
campus = Polygon(D['campus'][0]) if isinstance(D['campus'][0][0], list) else Polygon(D['campus'])
gates = []
for ln in main_lines:
    inter = ln.intersection(campus.exterior)
    for g in ([inter] if inter.geom_type == 'Point' else list(getattr(inter, 'geoms', []))):
        if g.geom_type != 'Point': continue
        if all(math.dist((g.x, g.y), q) > 40 for q in gates): gates.append((g.x, g.y))
gates.sort(key=lambda g: math.hypot(*g))      # 第 0 个 = 游戏里的“校门”：月梅路边离校园中心最近的门
gates = [[r2(x), r2(y)] for x, y in gates]

# ---------------------------------------------------------------- 任务地点
def place_for(geom, name):
    c = geom.representative_point()
    p_net, _ = nearest_points(MAINNET, geom)
    # 门口点：车行道上离建筑最近处
    door = (p_net.x, p_net.y)
    hd = math.atan2(c.y - door[1], c.x - door[0])
    return {'x': r2(c.x), 'y': r2(c.y), 'door': [r2(door[0]), r2(door[1])], 'heading': round(hd, 3),
            'dist': round(geom.distance(p_net), 1)}

places = {}
for b, poly in zip(buildings, bpolys):
    if b['name'] and b['campus'] and b['name'] not in places: places[b['name']] = place_for(poly, b['name'])
for w in water:
    if w['name']: places[w['name']] = place_for(Polygon(w['rings'][0]).buffer(0), w['name'])
for k, g in enumerate(gates):
    places['校门' if k == 0 else '侧门%d' % k] = {'x': g[0], 'y': g[1], 'door': g, 'heading': 0, 'dist': 0}

# ---------------------------------------------------------------- 停车点
OBST = unary_union([BLD.buffer(2.5), WATER.buffer(2)])
parking = []
INSIDE = campus.buffer(5)
cands = sorted((r for r in roads if r['drive'] and r['kind'] in ('service', 'residential', 'living_street', 'tertiary', 'unclassified')
                and INSIDE.intersects(LineString(r['pts']))), key=lambda r: -LineString(r['pts']).length)
for r in cands:
    ln = LineString(r['pts']); d = 20.0
    while d < ln.length - 5:
        p, q = ln.interpolate(d), ln.interpolate(min(d + 1, ln.length))
        hd = math.atan2(q.y - p.y, q.x - p.x)
        off = r['width'] / 2 + 1.4                    # 靠右停放
        sx, sy = p.x + math.sin(hd) * off, p.y - math.cos(hd) * off
        if (INSIDE.contains(Point(sx, sy)) and not OBST.contains(Point(sx, sy))
                and Point(sx, sy).distance(OBST) > 1.2 and EXT.buffer(-20).contains(Point(sx, sy))
                and all(math.dist((sx, sy), (q2[0], q2[1])) > 40 for q2 in parking)):
            parking.append([r2(sx), r2(sy), round(hd, 3)])
        d += 12
parking = parking[:45]

# ---------------------------------------------------------------- 地标构筑物碰撞圆（门柱、牌坊、喷泉等，由 blender/build_campus.py 写出）
LM = os.path.join(ROOT, 'data', 'landmarks.json')
props = [c[:3] for c in json.load(open(LM, encoding='utf-8'))['colliders']] if os.path.exists(LM) else []

world = {'name': '嘉园飞驰', 'props': props, 'georef': D['georef'], 'extent': D['extent'], 'campus': [[r2(x), r2(y)] for x, y in campus.exterior.coords[:-1]],
         'hm': hm, 'buildings': buildings, 'water': water, 'pitches': pitches, 'roads': roads,
         'graph': {'nodes': nodes, 'edges': final_edges, 'main': [i for i, c in comp.items() if c == MAIN]},
         'gates': gates, 'places': places, 'parking': parking,
         'sources': D['sources']}
os.makedirs(os.path.join(HERE, 'data'), exist_ok=True)
out = os.path.join(HERE, 'data', 'world.json')
json.dump(world, open(out, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

# ---------------------------------------------------------------- 自检
far = {k: v['dist'] for k, v in places.items() if v and v['dist'] > 60}
print('world.json %.2f MB：建筑 %d，道路 %d，路网节点 %d / 边 %d（主连通分量 %d 节点，共 %d 个分量）'
      % (os.path.getsize(out) / 1e6, len(buildings), len(roads), len(nodes), len(final_edges), sizes[MAIN], len(sizes)))
print('校门 %d 个：%s' % (len(gates), gates))
print('地点 %d 个；停车点 %d 个；离车行道超过 60 m 的地点：%s' % (len(places), len(parking), far or '无'))
NEED = ['东区食堂', '南1', '南5', '南8', '李小平教育大楼', '钟楼', '田家炳图书馆', '情人湖', '宪梓体育馆', '宪梓艺术宫',
        '中2', '南3', '校门']
missing = [n for n in NEED if not places.get(n)]
assert not missing, '缺少任务地点：%s' % missing
assert len(gates) >= 1 and len(parking) >= 15
