"""阳明公园三维模型的数据准备。

输入：Copernicus GLO-30 DEM（N24 E114 瓦片）、OSM 原始数据 osm-raw.xml
输出：
  park-data.js   5 m 网格高程（由 30 m DEM 双线性插值，不增加真实细节）+ OSM 要素（本地米制坐标）
  park-map.jpg   地图风格纹理：山体阴影 + OSM 用地、道路、建筑
  park-sat.jpg   Sentinel-2 cloudless 2023 影像纹理（EOX，CC BY-NC-SA 4.0）
坐标：x 向东、y 向北（米），原点为范围西南角；高程为 EGM2008 米。
用法：python prep_park.py <Copernicus_N24_E114.tif>
"""
import io, json, math, sys, urllib.request
import xml.etree.ElementTree as ET
import numpy as np, tifffile
from PIL import Image, ImageDraw

W, S, E, N = 114.9330, 24.4392, 114.9470, 24.4502
LAT0 = (S + N) / 2
MX = 111320 * math.cos(math.radians(LAT0)); MY = 110574
WIDTH, HEIGHT = (E - W) * MX, (N - S) * MY
STEP = 5.0
def xy(lon, lat): return ((lon - W) * MX, (lat - S) * MY)

# ---- 高程：双线性插值到 5 m 网格 ----
dem = tifffile.imread(sys.argv[1]); px = 1 / 3600
def h_at(lon, lat):
    x = (lon - 114) / px - .5; y = (25 - lat) / px - .5
    i, j = np.floor(y).astype(int), np.floor(x).astype(int); fy, fx = y - i, x - j
    return dem[i, j]*(1-fx)*(1-fy) + dem[i, j+1]*fx*(1-fy) + dem[i+1, j]*(1-fx)*fy + dem[i+1, j+1]*fx*fy
cols, rows = int(WIDTH // STEP) + 1, int(HEIGHT // STEP) + 1
gx = np.arange(cols) * STEP; gy = np.arange(rows) * STEP           # gy 从南向北
LON = W + gx[None, :] / MX; LAT = S + gy[:, None] / MY
H = h_at(np.broadcast_to(LON, (rows, cols)), np.broadcast_to(LAT, (rows, cols))).astype(float)
# 轻度平滑（3 次 25 m 方框滤波），消除 30 m 像元双线性插值留下的网格状起伏；不增加真实细节
def box(a, r=2):
    p = np.pad(a, r, mode='edge'); c = p.cumsum(0).cumsum(1); c = np.pad(c, ((1, 0), (1, 0)))
    k = 2 * r + 1
    return (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / k / k
for _ in range(3): H = box(H)
Hn = H[::-1]                                                          # 行 0 为北，便于与纹理对应

# ---- OSM 要素 ----
root = ET.parse('osm-raw.xml').getroot()
nodes = {n.get('id'): (float(n.get('lon')), float(n.get('lat'))) for n in root.findall('node')}
def inb(p, pad=0.0005): return W - pad < p[0] < E + pad and S - pad < p[1] < N + pad
feats = []
for w in root.findall('way'):
    t = {x.get('k'): x.get('v') for x in w.findall('tag')}
    pts = [nodes[nd.get('ref')] for nd in w.findall('nd') if nd.get('ref') in nodes]
    if len(pts) < 2 or not any(inb(p) for p in pts): continue
    kind = None
    hw = t.get('highway')
    if hw == 'steps': kind = 'steps'
    elif hw in ('footway', 'pedestrian', 'path', 'track'): kind = 'footway'
    elif hw in ('service', 'residential', 'unclassified', 'living_street', 'tertiary'): kind = 'road'
    elif hw in ('secondary', 'primary', 'trunk', 'secondary_link', 'primary_link', 'trunk_link', 'construction'): kind = 'major'
    elif 'building' in t: kind = 'building'
    elif t.get('leisure') == 'park': kind = 'park'
    elif t.get('landuse') in ('grass',) or t.get('leisure') == 'pitch': kind = 'green'
    elif t.get('tourism') == 'artwork': kind = 'artwork'
    elif t.get('landuse') in ('residential', 'commercial', 'retail', 'industrial', 'construction') or t.get('amenity') in ('school', 'hospital'): kind = 'urban'
    elif t.get('natural') == 'wood': kind = 'wood'
    elif 'waterway' in t or t.get('natural') == 'water': kind = 'water'
    if not kind: continue
    f = {'id': int(w.get('id')), 'kind': kind, 'name': t.get('name', ''),
         'pts': [[round(v, 1) for v in xy(*p)] for p in pts]}
    if t.get('step_count'): f['step_count'] = int(t['step_count'])
    if t.get('building:levels'): f['levels'] = float(t['building:levels'])
    if t.get('height'): f['height'] = float(t['height'].split()[0])
    if hw: f['highway'] = hw
    feats.append(f)

def hz(p):  # 本地坐标处的高程（取平滑后网格，与模型地表一致）
    c = min(max(p[0] / STEP, 0), cols - 1.001); r = min(max(p[1] / STEP, 0), rows - 1.001)
    i, j = int(r), int(c); fr, fc = r - i, c - j
    return float(H[i, j]*(1-fc)*(1-fr) + H[i, j+1]*fc*(1-fr) + H[i+1, j]*(1-fc)*fr + H[i+1, j+1]*fc*fr)
for f in feats:
    f['z'] = [round(hz(p), 1) for p in f['pts']]

data = {'bbox': [W, S, E, N], 'size': [round(WIDTH, 1), round(HEIGHT, 1)], 'step': STEP,
        'cols': cols, 'rows': rows, 'min': round(float(H.min()), 1), 'max': round(float(H.max()), 1),
        'heights': [round(float(v), 1) for v in Hn.ravel()], 'features': feats,
        'sources': {'dem': 'Copernicus GLO-30 DEM (DSM, EGM2008), 30 m，双线性插值至 5 m 并轻度平滑',
                    'osm': '© OpenStreetMap contributors (ODbL)',
                    'imagery': 'Sentinel-2 cloudless 2023 by EOX (CC BY-NC-SA 4.0)'}}
open('park-data.js', 'w').write('window.PARK = ' + json.dumps(data, ensure_ascii=False) + ';\n')
from collections import Counter
print('grid', rows, 'x', cols, 'h', data['min'], data['max'], Counter(f['kind'] for f in feats))

# ---- 地图纹理：山体阴影 + 分层设色 + OSM ----
TW = 2048; TH = round(TW * HEIGHT / WIDTH)
gy2, gx2 = np.gradient(Hn, STEP)
az, alt = math.radians(315), math.radians(45)
slope = np.arctan(np.hypot(gx2, gy2)); aspect = np.arctan2(-gx2, gy2)
shade = np.clip(np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect), 0, 1)
t = (Hn - Hn.min()) / (Hn.max() - Hn.min())
lo, hi = np.array([176, 200, 150]), np.array([110, 150, 95])
rgb = (lo[None, None] * (1 - t[..., None]) + hi[None, None] * t[..., None]) * (0.55 + 0.6 * shade[..., None])
img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((TW, TH), Image.BICUBIC)
d = ImageDraw.Draw(img, 'RGBA')
sx, sy = TW / WIDTH, TH / HEIGHT
def P(pts): return [(x * sx, TH - y * sy) for x, y in pts]
order = ['urban', 'wood', 'green', 'park', 'water', 'major', 'road', 'footway', 'steps', 'building', 'artwork']
style = {'urban': ((214, 206, 196, 170), None), 'wood': ((90, 140, 80, 90), None), 'green': ((150, 205, 120, 200), None),
         'park': ((120, 190, 110, 90), (214, 170, 40, 255)), 'artwork': ((200, 60, 50, 255), None),
         'building': ((120, 110, 105, 255), (60, 55, 50, 255))}
lw = {'major': 9, 'road': 6, 'footway': 3, 'steps': 5, 'water': 4}
lc = {'major': (255, 250, 235, 255), 'road': (255, 255, 255, 255), 'footway': (250, 236, 200, 255),
      'steps': (210, 60, 50, 255), 'water': (90, 150, 220, 255)}
for k in order:
    for f in (f for f in feats if f['kind'] == k):
        pts = P(f['pts'])
        if k in lw:
            d.line(pts, fill=lc[k], width=lw[k], joint='curve')
        else:
            fill, out = style[k]
            d.polygon(pts, fill=fill, outline=out)
            if out and k == 'park': d.line(pts + [pts[0]], fill=out, width=4)
img.save('park-map.jpg', quality=92)

# ---- 卫星纹理（EOX Sentinel-2 cloudless 2023，z16） ----
Z = 16
def txy(lo, la):
    n = 2 ** Z
    return (lo + 180) / 360 * n, (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n
x0, y0 = txy(W, N); x1, y1 = txy(E, S)
tx0, ty0, tx1, ty1 = int(x0), int(y0), int(x1), int(y1)
mos = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
for tx in range(tx0, tx1 + 1):
    for ty in range(ty0, ty1 + 1):
        u = f'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2023_3857/default/g/{Z}/{ty}/{tx}.jpg'
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'thesis-video-prep'}), timeout=30)
        mos.paste(Image.open(io.BytesIO(r.read())), ((tx - tx0) * 256, (ty - ty0) * 256))
src = np.asarray(mos); OW, OH = 1024, round(1024 * HEIGHT / WIDTH)
xs = np.array([(txy(W + (E - W) * (i + .5) / OW, LAT0)[0] - tx0) * 256 for i in range(OW)]).astype(int)
ys = np.array([(txy(W, N - (N - S) * (j + .5) / OH)[1] - ty0) * 256 for j in range(OH)]).astype(int)
Image.fromarray(src[ys[:, None], xs[None, :]]).save('park-sat.jpg', quality=90)
print('textures', (TW, TH), (OW, OH))
