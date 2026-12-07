"""裁剪东山岭 Copernicus 30 m DEM，并拼接 Sentinel-2 无云影像作为纹理。

输出（供 scenes/terrain.html、scenes/profile.html 使用）：
  assets/terrain.js    高程网格（米，EGM2008）、范围、山顶位置、剖面线
  assets/texture.jpg   与高程网格同范围的经纬度影像

用法：python prep_terrain.py <Copernicus_N24_E114.tif>
依赖：numpy、tifffile、imagecodecs、pillow
"""
import io, json, math, sys, urllib.request
import numpy as np, tifffile
from PIL import Image

DEM = sys.argv[1]
# 研究区范围：以东山岭山顶为中心约 4 km × 4 km
CX, CY = 114.9438, 24.4449
W, S, E, N = CX - 0.02, CY - 0.018, CX + 0.02, CY + 0.018
STATED = (114 + 56/60 + 18/3600, 24 + 26/60 + 41/3600)  # 开题报告中的坐标

a = tifffile.imread(DEM)
px = 1 / 3600
c0, c1 = round((W - 114) / px), round((E - 114) / px)
r0, r1 = round((25 - N) / px), round((25 - S) / px)
h = a[r0:r1 + 1, c0:c1 + 1].astype(float)
rows, cols = h.shape
lon = lambda c: 114 + (c0 + c + .5) * px
lat = lambda r: 25 - (r0 + r + .5) * px

# 山顶：报告坐标 600 m 范围内的最高像元
sr, sc = round((25 - STATED[1]) / px) - r0, round((STATED[0] - 114) / px) - c0
win = h[sr - 20:sr + 21, sc - 20:sc + 21]
i, j = np.unravel_index(win.argmax(), win.shape)
pr, pc = sr - 20 + i, sc - 20 + j

# 剖面：经过山顶的东西向线，长约 3 km
prof_cols = range(max(0, pc - 50), min(cols, pc + 51))
m_per_px = px * 111320 * math.cos(math.radians(CY))
profile = [[round((c - prof_cols.start) * m_per_px), round(float(h[pr, c]), 1)] for c in prof_cols]

out = {
    'bbox': [W, S, E, N], 'rows': rows, 'cols': cols,
    'cellMeters': [round(m_per_px, 2), round(px * 110574, 2)],
    'min': round(float(h.min()), 1), 'max': round(float(h.max()), 1),
    'heights': [round(float(v), 1) for v in h.ravel()],
    'summit': {'row': int(pr), 'col': int(pc), 'lon': round(lon(pc), 5), 'lat': round(lat(pr), 5),
               'h': round(float(h[pr, pc]), 1)},
    'stated': {'lon': round(STATED[0], 5), 'lat': round(STATED[1], 5)},
    'profile': {'lat': round(lat(pr), 5), 'lon0': round(lon(prof_cols.start), 5),
                'lon1': round(lon(prof_cols.stop - 1), 5), 'points': profile},
    'source': 'Copernicus GLO-30 DEM (DSM, EGM2008)',
}
open('assets/terrain.js', 'w').write('window.TERRAIN = ' + json.dumps(out) + ';\n')
print('grid', rows, 'x', cols, 'min/max', out['min'], out['max'], 'summit', out['summit'])

# ---- 影像：EOX Sentinel-2 cloudless 2023，Web 墨卡托 z16，重采样到经纬度网格 ----
Z = 16
def tile_xy(lo, la):
    n = 2 ** Z
    x = (lo + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(la))) / math.pi) / 2 * n
    return x, y
x0, y0 = tile_xy(W, N); x1, y1 = tile_xy(E, S)
tx0, ty0, tx1, ty1 = int(x0), int(y0), int(x1), int(y1)
mosaic = Image.new('RGB', ((tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256))
for tx in range(tx0, tx1 + 1):
    for ty in range(ty0, ty1 + 1):
        url = f'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-2023_3857/default/g/{Z}/{ty}/{tx}.jpg'
        req = urllib.request.Request(url, headers={'User-Agent': 'thesis-video-prep'})
        mosaic.paste(Image.open(io.BytesIO(urllib.request.urlopen(req, timeout=30).read())),
                     ((tx - tx0) * 256, (ty - ty0) * 256))
OW, OH = 1600, round(1600 * (N - S) / (E - W))
src = np.asarray(mosaic)
xs = np.array([(tile_xy(W + (E - W) * (i + .5) / OW, CY)[0] - tx0) * 256 for i in range(OW)])
ys = np.array([(tile_xy(CX, N - (N - S) * (j + .5) / OH)[1] - ty0) * 256 for j in range(OH)])
img = src[ys.astype(int)[:, None], xs.astype(int)[None, :]]
Image.fromarray(img).save('assets/texture.jpg', quality=90)
print('texture', OW, 'x', OH, 'from', (tx1 - tx0 + 1) * (ty1 - ty0 + 1), 'tiles')
