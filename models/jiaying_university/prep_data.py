"""嘉应学院江北主校区：准备建模数据。

下载并整理三类数据，投影到本地米制坐标（X 东、Y 北，原点 = 校界质心）：
  1. OpenStreetMap 要素（API 0.6 /map 接口）→ data/osm-raw.xml
  2. Copernicus GLO-30 DEM（AWS 公开桶，30 m DSM）→ 估算地面高程 → data/terrain.npz
  3. Esri World Imagery 航拍瓦片（z18）→ 重采样到模型范围 → textures/aerial.jpg
输出：
  data/campus.json   校界、建筑、道路、运动场地、水体、绿地、树林；模型范围与地理参考
  data/terrain.npz   5 m 地面高程网格（米，EGM2008）
  heights.csv        建筑高度表（已有文件中“来源=手调”的行会保留）

用法（需要 numpy、scipy、shapely、tifffile、imagecodecs、pillow）：
  python prep_data.py            # 已下载的原始数据会复用（cache/ 与 data/osm-raw.xml）
  python prep_data.py --refresh  # 重新下载 OSM
"""
import csv, io, json, math, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
import numpy as np, tifffile
from PIL import Image
from scipy import ndimage
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
DATA, CACHE, TEX = (os.path.join(HERE, d) for d in ('data', 'cache', 'blender/textures'))
for d in (DATA, CACHE, TEX): os.makedirs(d, exist_ok=True)
UA = {'User-Agent': 'campus-model-prep/1.0'}
CAMPUS_WAY = '422958418'            # OSM：嘉应学院本部（alt_name 嘉应学院江北校区）
MARGIN = 150.0                      # 模型范围 = 校界外扩 150 m
GRID = 5.0                          # 地形网格（m）
AERIAL_RES = 0.6                    # 航拍纹理分辨率（m/像素）
FLOOR = 3.3                         # 层高（m）

def get(url, path, refresh=False):
    if os.path.exists(path) and not refresh: return path
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=180) as r:
                data = r.read()
            open(path, 'wb').write(data); return path
        except Exception as e:
            print('重试', url, e); time.sleep(3 * (k + 1))
    raise SystemExit('下载失败：' + url)

# ---------------------------------------------------------------- 1. OSM
OSM = get('https://api.openstreetmap.org/api/0.6/map?bbox=116.110,24.318,116.135,24.338',
          os.path.join(DATA, 'osm-raw.xml'), '--refresh' in sys.argv)
root = ET.parse(OSM).getroot()
NODES = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.iter('node')}
tags = lambda e: {t.get('k'): t.get('v') for t in e.findall('tag')}
WAYS = {w.get('id'): w for w in root.iter('way')}
way_ll = lambda w: [NODES[n.get('ref')] for n in w.findall('nd') if n.get('ref') in NODES]

campus_ll = way_ll(WAYS[CAMPUS_WAY])
LON0 = sum(p[0] for p in campus_ll[:-1]) / (len(campus_ll) - 1)
LAT0 = sum(p[1] for p in campus_ll[:-1]) / (len(campus_ll) - 1)
MX, MY = 111320 * math.cos(math.radians(LAT0)), 110574.0
def xy(p): return (round((p[0] - LON0) * MX, 2), round((p[1] - LAT0) * MY, 2))
def ll(x, y): return (LON0 + x / MX, LAT0 + y / MY)
campus = Polygon([xy(p) for p in campus_ll])
cx0, cy0, cx1, cy1 = campus.bounds
EXT = [math.floor((cx0 - MARGIN) / 10) * 10, math.ceil((cx1 + MARGIN) / 10) * 10,
       math.floor((cy0 - MARGIN) / 10) * 10, math.ceil((cy1 + MARGIN) / 10) * 10]   # x0 x1 y0 y1
x0, x1, y0, y1 = EXT
print('校界 %.1f ha；模型范围 %d × %d m' % (campus.area / 1e4, x1 - x0, y1 - y0))
inside_ext = lambda g: g.intersects(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))

def join_rings(ways):
    """把多段 way 首尾相接成闭合环（多边形关系的 outer / inner）。"""
    segs = [way_ll(w) for w in ways if w is not None]; rings = []
    while segs:
        ring = segs.pop(0)
        while ring[0] != ring[-1]:
            for i, s in enumerate(segs):
                if s[0] == ring[-1]: ring += s[1:]
                elif s[-1] == ring[-1]: ring += s[::-1][1:]
                elif s[-1] == ring[0]: ring = s + ring[1:]
                elif s[0] == ring[0]: ring = s[::-1] + ring[1:]
                else: continue
                segs.pop(i); break
            else: break
        if len(ring) >= 4 and ring[0] == ring[-1]: rings.append(ring)
    return rings

def areas():
    """所有面要素：(osm_id, tags, shapely Polygon)。"""
    for w in root.iter('way'):
        t = tags(w); p = way_ll(w)
        if len(p) >= 4 and p[0] == p[-1] and t and t.get('area') != 'no' and 'highway' not in t:
            yield 'w' + w.get('id'), t, Polygon([xy(q) for q in p])
    for r in root.iter('relation'):
        t = tags(r)
        if t.get('type') != 'multipolygon': continue
        outer = join_rings([WAYS.get(m.get('ref')) for m in r.findall('member') if m.get('type') == 'way' and m.get('role') == 'outer'])
        inner = join_rings([WAYS.get(m.get('ref')) for m in r.findall('member') if m.get('type') == 'way' and m.get('role') == 'inner'])
        for o in outer:
            po = Polygon([xy(q) for q in o])
            holes = [[xy(q) for q in i] for i in inner if po.contains(Polygon([xy(q) for q in i]))]
            yield 'r' + r.get('id'), t, Polygon(po.exterior.coords, holes)

def rings(poly):
    poly = poly.buffer(0) if not poly.is_valid else poly
    if poly.geom_type == 'MultiPolygon': poly = max(poly.geoms, key=lambda g: g.area)
    poly = poly.simplify(0.15)
    r = lambda c: [[round(a, 2), round(b, 2)] for a, b in list(c)[:-1]]
    return [r(poly.exterior.coords)] + [r(i.coords) for i in poly.interiors], poly

buildings, pitches, water, green, woods = [], [], [], [], []
for oid, t, poly in areas():
    if not poly.is_valid: poly = poly.buffer(0)
    if poly.is_empty or not inside_ext(poly): continue
    if 'building' in t and t['building'] != 'no':
        rr, poly = rings(poly)
        buildings.append({'id': oid, 'name': t.get('name', ''), 'type': t['building'], 'levels': t.get('building:levels', ''),
                          'height': t.get('height', ''), 'campus': campus.intersection(poly).area > 0.5 * poly.area,
                          'area': round(poly.area, 1), 'rings': rr})
    elif t.get('leisure') in ('pitch', 'track', 'swimming_pool') or t.get('leisure') == 'stadium' and 'building' not in t:
        rr, poly = rings(poly)
        pitches.append({'id': oid, 'kind': t['leisure'], 'sport': t.get('sport', ''), 'surface': t.get('surface', ''),
                        'name': t.get('name', ''), 'area': round(poly.area, 1), 'rings': rr})
    elif t.get('natural') == 'water' or t.get('leisure') == 'swimming_pool' or t.get('amenity') == 'fountain' and poly.area > 20:
        rr, poly = rings(poly); water.append({'id': oid, 'name': t.get('name', ''), 'rings': rr})
    elif t.get('landuse') in ('grass', 'flowerbed', 'meadow', 'forest') or t.get('leisure') in ('park', 'garden') or t.get('natural') in ('wood', 'scrub'):
        rr, poly = rings(poly)
        (woods if t.get('natural') == 'wood' or t.get('landuse') == 'forest' else green).append({'id': oid, 'rings': rr})

# OSM 中有重复绘制的建筑（轮廓几乎相同）：重叠超过 80% 的只保留一栋（优先有名称、有层数的）
buildings.sort(key=lambda b: (not b['name'], not b['levels'], -b['area']))
kept, polys = [], []
for b in buildings:
    p = Polygon(b['rings'][0], b['rings'][1:]).buffer(0)
    if any(p.intersection(q).area > 0.8 * min(p.area, q.area) for q in polys):
        print('  去重：', b['id'], b['name']); continue
    kept.append(b); polys.append(p)
buildings = kept

ROAD_W = {'trunk': 16, 'primary': 14, 'secondary': 12, 'tertiary': 10, 'tertiary_link': 8, 'unclassified': 7,
          'residential': 6, 'living_street': 5, 'service': 4.5, 'pedestrian': 5, 'footway': 2.5, 'path': 2,
          'steps': 3, 'cycleway': 2.5, 'track': 3}
roads = []
for w in root.iter('way'):
    t = tags(w); k = t.get('highway')
    if k not in ROAD_W or t.get('area') == 'yes' or t.get('tunnel') == 'yes': continue
    line = LineString([xy(p) for p in way_ll(w)])
    if line.length < 1 or not inside_ext(line): continue
    width = float(t['width']) if re.fullmatch(r'\d+(\.\d+)?', t.get('width', '')) else ROAD_W[k]
    roads.append({'id': 'w' + w.get('id'), 'kind': k, 'name': t.get('name', ''), 'width': width,
                  'bridge': t.get('bridge') == 'yes', 'pts': [[round(a, 2), round(b, 2)] for a, b in line.coords]})
print('建筑 %d（校内 %d，有名称 %d）；道路 %d；场地 %d；水体 %d；绿地 %d；树林 %d' % (
    len(buildings), sum(b['campus'] for b in buildings), sum(bool(b['name']) for b in buildings),
    len(roads), len(pitches), len(water), len(green), len(woods)))

# ---------------------------------------------------------------- 2. DEM → 地面高程
TIF = get('https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N24_00_E116_00_DEM/'
          'Copernicus_DSM_COG_10_N24_00_E116_00_DEM.tif', os.path.join(CACHE, 'Copernicus_N24_E116.tif'))
with tifffile.TiffFile(TIF) as tf:
    page = tf.pages[0]; dem = page.asarray().astype(float)
    sx, sy = page.tags['ModelPixelScaleTag'].value[:2]
    tie = page.tags['ModelTiepointTag'].value               # (i, j, k, X, Y, Z)：像元 (0,0) 左上角对应的经纬度
    lon_ul, lat_ul = tie[3], tie[4]
# GLO-30 是 DSM（含建筑与树冠）：先用 90 m 灰度开运算削去建筑/树冠，再平滑，近似地面（DTM）
dtm = ndimage.gaussian_filter(ndimage.grey_opening(dem, size=(3, 3)), 1.0)
def ground(x, y):
    lon, lat = ll(x, y)
    c = (lon - lon_ul) / sx - 0.5; r = (lat_ul - lat) / sy - 0.5     # 像元中心坐标
    return ndimage.map_coordinates(dtm, [np.atleast_1d(r), np.atleast_1d(c)], order=3, mode='nearest')
xs = np.arange(x0, x1 + 1e-6, GRID); ys = np.arange(y0, y1 + 1e-6, GRID)
X, Y = np.meshgrid(xs, ys)
H = ground(X.ravel(), Y.ravel()).reshape(X.shape)
dsm = (lambda x, y: ndimage.map_coordinates(dem, [(lat_ul - LAT0 - y / MY) / sy - 0.5, (LON0 + x / MX - lon_ul) / sx - 0.5], order=1))
print('地面高程 %.1f – %.1f m（DSM 最高 %.1f m）' % (H.min(), H.max(), dsm(X.ravel(), Y.ravel()).max()))
np.savez_compressed(os.path.join(DATA, 'terrain.npz'), H=H.astype(np.float32), x0=x0, y0=y0, grid=GRID)

# ---------------------------------------------------------------- 3. 航拍影像
Z = 18
def gpx(lon, lat):                       # Web 墨卡托全球像素坐标（z18）
    n = 256 * 2 ** Z
    return (lon + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
(wl, sl), (el, nl) = ll(x0, y0), ll(x1, y1)
px0, py0 = gpx(wl, nl); px1, py1 = gpx(el, sl)
tx0, ty0, tx1, ty1 = int(px0 // 256), int(py0 // 256), int(px1 // 256), int(py1 // 256)
mosaic = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
tdir = os.path.join(CACHE, 'esri18'); os.makedirs(tdir, exist_ok=True)
for tx in range(tx0, tx1 + 1):
    for ty in range(ty0, ty1 + 1):
        f = get(f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{Z}/{ty}/{tx}',
                os.path.join(tdir, f'{ty}_{tx}.jpg'))
        mosaic.paste(Image.open(f).convert('RGB'), ((tx - tx0) * 256, (ty - ty0) * 256))
OW, OH = round((x1 - x0) / AERIAL_RES), round((y1 - y0) / AERIAL_RES)
gx = np.linspace(x0, x1, OW, endpoint=False) + AERIAL_RES / 2
gy = np.linspace(y1, y0, OH, endpoint=False) - AERIAL_RES / 2       # 第一行 = 北
GX, GY = np.meshgrid(gx, gy)
lon, lat = ll(GX, GY); u, v = gpx(lon, lat)
u -= tx0 * 256 + 0.5; v -= ty0 * 256 + 0.5
src = np.asarray(mosaic).astype(np.float32)
i0, j0 = np.floor(v).astype(int), np.floor(u).astype(int); fv, fu = (v - i0)[..., None], (u - j0)[..., None]
i0 = np.clip(i0, 0, src.shape[0] - 2); j0 = np.clip(j0, 0, src.shape[1] - 2)
img = (src[i0, j0] * (1 - fu) * (1 - fv) + src[i0, j0 + 1] * fu * (1 - fv) +
       src[i0 + 1, j0] * (1 - fu) * fv + src[i0 + 1, j0 + 1] * fu * fv)
Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(os.path.join(TEX, 'aerial.jpg'), quality=88)
print('航拍纹理 %d × %d（%d 张 z%d 瓦片）' % (OW, OH, (tx1 - tx0 + 1) * (ty1 - ty0 + 1), Z))

# ---------------------------------------------------------------- 4. 建筑高度表
def estimate(b):
    """返回 (层数, 高度 m, 类别, 依据)。类别决定立面贴图。"""
    n, t, a = b['name'], b['type'], b['area']
    if re.fullmatch(r'\d+(\.\d+)?', b['height'] or ''):
        h = float(b['height']); return round(h / FLOOR), h, 'teach', 'OSM height'
    lv = int(float(b['levels'])) if re.fullmatch(r'\d+(\.\d+)?', b['levels'] or '') else None
    if '钟楼' in n:                                   return '', 30.0, 'tower', '估算：钟楼塔身约 30 m'
    if re.search(r'体育馆|游泳馆|训练馆|会堂|艺术宫', n) or t == 'stadium':
        return '', 16.0, 'hall', '估算：大空间场馆约 16 m'
    if lv: cls = 'dorm' if t == 'dormitory' else 'resid' if t in ('apartments', 'residential') else 'teach'
    if lv: return lv, lv * FLOOR, cls, 'OSM building:levels'
    if '图书馆' in n:                                 return 6, 6 * FLOOR, 'teach', '估算：图书馆 6 层'
    if re.search(r'食堂|餐厅|酒楼', n):               return 3, 3 * FLOOR, 'canteen', '估算：食堂/餐厅 3 层'
    if re.fullmatch(r'东\d+(教工)?', n) or t in ('apartments', 'residential'):
        return 7, 7 * FLOOR, 'resid', '估算：教工住宅/公寓 7 层'
    if re.fullmatch(r'[南中]\d+[A-E]?', n) or t == 'dormitory':
        return 6, 6 * FLOOR, 'dorm', '估算：学生宿舍 6 层'
    if t in ('university', 'college', 'school') or re.search(r'楼|大楼|大厦|中心|学院', n):
        return 5, 5 * FLOOR, 'teach', '估算：教学/科研/办公楼 5 层'
    if t == 'hospital':                               return 8, 8 * FLOOR, 'teach', '估算：医院 8 层'
    if t == 'hotel' or '酒店' in n:                   return 8, 8 * FLOOR, 'resid', '估算：酒店 8 层'
    if a < 80:                                        return 1, 3.5, 'small', '估算：小于 80 m² 的附属建筑 1 层'
    if a < 300:                                       return 3, 3 * FLOOR, 'resid', '估算：未命名小型建筑 3 层'
    return 6, 6 * FLOOR, 'resid', '估算：未命名建筑 6 层'

HCSV = os.path.join(HERE, 'heights.csv')
manual = {}
if os.path.exists(HCSV):
    for r in csv.DictReader(open(HCSV, encoding='utf-8-sig')):
        if r['来源'] == '手调': manual[r['osm_id']] = r
rows = []
for b in sorted(buildings, key=lambda b: (not b['campus'], b['name'] == '', b['name'], b['id'])):
    lv, h, cls, why = estimate(b)
    if b['id'] in manual:
        m = manual[b['id']]; lv, h, cls, why = m['层数'], float(m['高度m']), m['类别'], m['依据']
    src = '手调' if b['id'] in manual else ('osm' if why.startswith('OSM') else '估算')
    b.update(h=round(h, 1), levels=lv, cls=cls, src=src, why=why)
    rows.append({'osm_id': b['id'], '名称': b['name'], '校内': '是' if b['campus'] else '否', 'OSM类型': b['type'],
                 '面积m2': b['area'], '层数': lv, '高度m': round(h, 1), '类别': cls, '来源': src, '依据': why})
with open(HCSV, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print('高度表', HCSV, '：osm %d，估算 %d，手调 %d' % tuple(sum(r['来源'] == s for r in rows) for s in ('osm', '估算', '手调')))

json.dump({
    'georef': {'origin_lonlat': [round(LON0, 7), round(LAT0, 7)], 'm_per_deg': [round(MX, 2), MY],
               'projection': '以原点为中心的等距圆柱投影（局部米制，范围约 1.5 km，误差 < 0.1 m）',
               'axes': 'X 东、Y 北（m）', 'vertical': 'Copernicus GLO-30，EGM2008 高程'},
    'extent': EXT, 'campus': rings(campus)[0], 'campus_area_ha': round(campus.area / 1e4, 1),
    'buildings': buildings, 'roads': roads, 'pitches': pitches, 'water': water, 'green': green, 'woods': woods,
    'sources': {'vector': '© OpenStreetMap contributors (ODbL)，下载于 ' + time.strftime('%Y-%m-%d'),
                'terrain': 'Copernicus GLO-30 DEM（DSM，经 90 m 开运算 + 高斯平滑近似地面）',
                'imagery': 'Esri World Imagery（Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community）'},
}, open(os.path.join(DATA, 'campus.json'), 'w', encoding='utf-8'), ensure_ascii=False)
print('写出 data/campus.json')
