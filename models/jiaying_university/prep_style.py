"""生成 / 更新 building_style.csv：每栋楼的外观（立面型、墙色、饰色、玻璃色、底层色、檐口色、屋顶型、屋顶色）。

规则优先级：
  1. 表里 来源=手调 的行原样保留（实地核对后改这里）
  2. PHOTO：照着网上公开照片定的外观（照片清单与观察记录见 reference/建筑外观依据.md）
  3. GROUP：同一组楼（南区、中区宿舍等）按组内有照片的楼推广
  4. 按楼型推断；屋顶色一律附上航拍取样值，供检查
用法：/home/user/bpyenv/bin/python prep_style.py   （在 prep_data.py 之后、blender/build_campus.py 之前运行）
"""
import csv, json, os, re, zlib
import numpy as np
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
D = json.load(open(os.path.join(HERE, 'data', 'campus.json'), encoding='utf-8'))
OUT = os.path.join(HERE, 'building_style.csv')
COLS = ['osm_id', '名称', '校内', '立面', '墙色', '饰色', '玻璃色', '底层色', '檐口色', '屋顶', '屋顶色', '挑板', '航拍屋顶色', '来源', '依据']

# 立面型：ribbon 带形窗 | grid 点式窗 | balcony 宿舍阳台 | resid 住宅成对窗 | curtain 玻璃幕墙横带
#         hall 场馆 | canteen 食堂 | stone 方块饰面+蓝玻璃 | trad 传统楼阁 | small 附属
# 屋顶型：flat 平顶（屋面贴航拍）| eave 平顶+坡檐（岭南琉璃瓦檐口）| hip 四坡顶 | overhang 平顶+大挑檐
P = lambda **k: k
PHOTO = {   # 名称 → 外观；ref = reference/建筑外观依据.md 中的照片编号
    '田家炳图书馆':   P(立面='curtain', 墙色='#d8dcdd', 饰色='#eef0f0', 玻璃色='#3f9ea6', 挑板=1, ref='S01 S16 S17 W2：弧形立面，蓝绿色通长玻璃带 + 白色横向挑板'),
    '国际会议中心':   P(立面='grid', 墙色='#ebe7dd', 玻璃色='#4f8f98', ref='S17：钟楼后方的米白色低层建筑，局部绿玻璃'),
    '宪梓大楼':       P(立面='ribbon', 墙色='#e6e8e5', 玻璃色='#3e5d62', 底层色='#8c4b3b', ref='S12 W4：灰白色，深色带形窗，底层入口红褐色，中部高出两层'),
    '何侨生大楼':     P(立面='grid', 墙色='#efefeb', 玻璃色='#3f9a88', 檐口色='#e2e6e2', ref='W3 S09：正校门轴线尽端，中部绿玻璃塔 + 顶部圆盘，两翼白色'),
    '公颜实训大楼':   P(立面='ribbon', 墙色='#eeede8', 玻璃色='#3e8f7d', ref='W3 S09（校门左侧）S19：白色面砖 + 绿色玻璃带'),
    '吴炳连大楼':     P(立面='grid', 墙色='#f0efea', 玻璃色='#53707a', ref='W3（校门右侧）：白色面砖，规整点式窗，7 层'),
    '百年纪念大楼':   P(立面='grid', 墙色='#efe5cc', 玻璃色='#5a7883', 底层色='#ddd0b0', 屋顶='eave', 屋顶色='#5a6170', ref='S10 S02：米黄色对称大楼，中部塔楼，各段为深灰蓝坡檐 + 平顶，柱廊入口'),
    '田家炳师范学院': P(立面='grid', 墙色='#f2f2ee', 饰色='#d98c7c', 玻璃色='#4f7f86', 屋顶='eave', 屋顶色='#3f7c5b', ref='S13：白色面砖，粉红窗套，绿色琉璃瓦坡檐（岭南风格）'),
    '德龙会堂':       P(立面='hall', 墙色='#efefea', 檐口色='#d99a84', 底层色='#d8d6cf', ref='S14：白色面砖，顶部一圈粉橙色檐口，入口雨棚'),
    '宪梓艺术宫':     P(立面='stone', 墙色='#c3c5c2', 玻璃色='#2f60a8', 底层色='#a9aaa5', ref='S15：灰色方块饰面，蓝色玻璃窗，台阶基座'),
    '活活艺术教育中心': P(立面='grid', 墙色='#efc3ad', 饰色='#f4f2ee', 玻璃色='#5d7d86', 檐口色='#f4f2ee', ref='S20：粉橙色面砖 + 白色中段，7 层'),
    '锡昌科技大楼':   P(立面='ribbon', 墙色='#f1f1ee', 玻璃色='#55707a', 挑板=1, 屋顶='overhang', ref='S21：白色，每层厚重横向挑板，顶部大挑檐'),
    '飞马城学生活动中心': P(立面='grid', 墙色='#eeeeeb', 玻璃色='#55707a', ref='S25：白色面砖，红色竖排大字'),
    '文祠楼':         P(立面='trad', 墙色='#e7d39c', 饰色='#a8432f', 玻璃色='#5b4a3a', 屋顶='hip', 屋顶色='#6a6d6e', ref='S30 S31：周溪河畔米黄色传统楼阁，灰瓦四坡顶，石拱桥'),
    '钟楼':           P(立面='tower', 墙色='#cdb99a', 玻璃色='#3f9ea6', ref='S32 S41 S43 W2：米黄色花岗岩塔身，上部蓝绿玻璃，四面钟，灰蓝四坡尖顶（另建精细模型）'),
}
GROUP = [   # (名称正则, 外观, 依据)
    (r'[南]\d+', P(立面='balcony', 墙色='#efefeb', 饰色='#f6f6f3', 玻璃色='#5c7480'), 'S25 S26：南区宿舍白色板楼，满铺开敞阳台，屋顶太阳能板'),
    (r'中\d+[A-E]?', P(立面='balcony', 墙色='#eeece6', 饰色='#f4f3ef', 玻璃色='#5c7480'), '推断：同南区宿舍（S25 的白色阳台宿舍）'),
    (r'东(2[0-3])', P(立面='balcony', 墙色='#f0efec', 饰色='#dfe3e6', 玻璃色='#5c7480'), '推断：新建高层宿舍，按白色阳台宿舍处理'),
    (r'东\d+(教工)?', P(立面='resid', 墙色='#e9dfcf', 玻璃色='#5f7078'), '推断：教工住宅，米色面砖（无照片）'),
]

def guess(b):
    n, t = b['name'], b['type']
    if not b['campus']:   # 周边村居：梅州常见的白、米、粉三类外墙
        k = zlib.crc32(b['id'].encode()) % 3
        return P(立面='resid' if b['cls'] != 'small' else 'small', 墙色=['#e8e4dc', '#ddcfb8', '#e7c7b9'][k], 玻璃色='#5f6b70'), '推断：周边民居，常见外墙色随机'
    if b['cls'] == 'small': return P(立面='small', 墙色='#dedbd3'), '推断：附属小建筑'
    if b['cls'] == 'hall':  return P(立面='hall', 墙色='#ecebe6'), '推断：场馆，白色面砖（无照片）'
    if b['cls'] == 'canteen': return P(立面='canteen', 墙色='#efede7', 玻璃色='#55707a'), '推断：食堂，白色面砖 + 大窗（无照片）'
    if b['cls'] == 'dorm':  return P(立面='balcony', 墙色='#eeece6', 饰色='#f4f3ef', 玻璃色='#5c7480'), '推断：学生宿舍，同南区'
    if b['cls'] == 'resid': return P(立面='resid', 墙色='#e9dfcf', 玻璃色='#5f7078'), '推断：住宅'
    return P(立面='ribbon' if b['area'] > 1500 else 'grid', 墙色='#efeee9', 玻璃色='#4f7f86'), '推断：校内教学楼以白色面砖为主（S09 S13 S21 W3）'

# ---------------------------------------------------------------- 航拍取屋顶色
img = Image.open(os.path.join(HERE, 'blender', 'textures', 'aerial.jpg')).convert('RGB')
A = np.asarray(img); ih, iw = A.shape[:2]
x0, x1, y0, y1 = D['extent']
px = lambda x, y: ((x - x0) / (x1 - x0) * iw, (y1 - y) / (y1 - y0) * ih)
def roof_color(rings):
    p = Polygon(rings[0]).buffer(-1.5)
    if p.is_empty or p.geom_type != 'Polygon': p = Polygon(rings[0])
    m = Image.new('L', (iw, ih)); ImageDraw.Draw(m).polygon([px(*q) for q in p.exterior.coords], fill=1)
    sel = A[np.asarray(m) > 0]
    if len(sel) < 4: return ''
    return '#%02x%02x%02x' % tuple(int(v) for v in np.median(sel, axis=0))

manual = {}
if os.path.exists(OUT):
    for r in csv.DictReader(open(OUT, encoding='utf-8-sig')):
        if r['来源'] == '手调': manual[r['osm_id']] = r
rows = []
for b in sorted(D['buildings'], key=lambda b: (not b['campus'], b['name'] == '', b['name'], b['id'])):
    name = b['name'].split(';')[0]
    if b['id'] in manual: rows.append(manual[b['id']]); continue
    if name in PHOTO and b['campus']:
        s = dict(PHOTO[name]); why = '照片 ' + s.pop('ref'); src = '照片'
    else:
        g = next(((s, why) for rx, s, why in GROUP if b['campus'] and re.fullmatch(rx, name)), None)
        if g: s, why = dict(g[0]), g[1]; src = '照片' if why.startswith('S') else '推断'
        else: (s, why), src = guess(b), '推断'
    rc = roof_color(b['rings'])
    rows.append({'osm_id': b['id'], '名称': b['name'], '校内': '是' if b['campus'] else '否', '立面': s['立面'],
                 '墙色': s['墙色'], '饰色': s.get('饰色', ''), '玻璃色': s.get('玻璃色', '#55707a'), '底层色': s.get('底层色', ''),
                 '檐口色': s.get('檐口色', ''), '屋顶': s.get('屋顶', 'flat'), '屋顶色': s.get('屋顶色', ''), '挑板': s.get('挑板', 0),
                 '航拍屋顶色': rc, '来源': src, '依据': why})
with open(OUT, 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.DictWriter(f, fieldnames=COLS); w.writeheader(); w.writerows(rows)
cnt = {s: sum(r['来源'] == s for r in rows) for s in ('照片', '推断', '手调')}
print('外观表', OUT, cnt)
missing = [n for n in PHOTO if not any(r['名称'].split(';')[0] == n for r in rows)]
assert not missing, missing
