# 嘉应学院江北主校区三维模型（Blender）

广东省梅州市梅江区嘉应学院江北校区（OSM“嘉应学院本部”，校界内约 64 公顷）的写实简模，由 Python 脚本在无界面 Blender 中从开放数据生成，可以改参数后重新生成。

| 文件 | 内容 |
|---|---|
| `jiaying-campus-3d.html` | **网页查看器**（单文件，双击打开）：旋转/缩放、预设视角、楼宇标签、点选查看楼宇属性、按名称查找楼宇、开关树木与周边建筑 |
| `blender/jiaying-campus.blend` | Blender 工程（Blender 4.5 可打开，纹理已打包；场景自定义属性记录地理参考、数据来源和假设） |
| `blender/jiaying-campus.glb` | 同一场景的 glTF（楼宇属性在 extras 中，树木用 `EXT_mesh_gpu_instancing` 实例化） |
| `blender/preview-*.png` | Cycles 渲染预览：全景、西北鸟瞰、田家炳图书馆、钟楼、宪梓体育馆、田径场，以及与照片对照的东校门、正校门、宪梓大楼与荷花池、钟楼与图书馆、世纪广场 |
| `jiaying-campus-game.html` | **校园游戏《嘉园飞驰》**（单文件，双击打开；说明见 [`game/README.md`](game/README.md)） |
| `heights.csv` | 建筑高度表：每栋楼的层数、高度、来源（osm / 估算 / 手调）和依据 |
| `building_style.csv` | 建筑外观表：每栋楼的立面型、墙色、饰色、玻璃色、底层色、檐口色、屋顶型与屋顶色、来源（照片 / 推断 / 手调）和依据 |
| `reference/建筑外观依据.md` | 照片参考清单（维基共享资源、搜狐文章）、各楼观察结论、推断假设和**未找到照片的楼** |

## 模型内容

| 图层 | 做法 |
|---|---|
| 地形 | Copernicus GLO-30 DEM，5 m 网格；GLO-30 是含建筑和树冠的 DSM，先用 90 m 灰度开运算去掉凸起，再高斯平滑，近似地面。运动场、水面所在处整平（外缘 12 m 过渡），水面下挖 1 m。表面贴 Esri World Imagery 航拍（z18 瓦片，重采样到 0.6 m/像素） |
| 建筑（169 栋，校内 103 栋，有名称 84 栋） | OSM 轮廓挤出；墙脚取轮廓所在处最低地面再埋入 0.8 m（坡地不悬空）；外观按 `building_style.csv` 参数化生成：立面贴图按立面型（带形窗、点式窗、宿舍阳台、住宅、玻璃幕墙横带、场馆、食堂、方块饰面、传统楼阁）和墙色、玻璃色、饰色绘制，按 3.6 m 开间 × 3.3 m 层高平铺，可加深色底层、彩色檐口带、每层横向挑板；屋顶有平顶 + 女儿墙（屋面贴航拍）、平顶 + 琉璃瓦坡檐、四坡顶、平顶 + 大挑檐四种 |
| 地标（`blender/landmarks.py`） | 照着照片精细建模：钟楼（红色基座、四角墩柱、开敞阳台、蓝绿玻璃、四面钟、尖顶）、世纪广场喷泉与旗杆、东校门牌坊（"嘉应学院"匾额）、正校门（粉色门柱、门卫室、校训石）、南校门、何侨生大楼圆盘、宪梓大楼顶部、百年纪念大楼塔楼与柱廊、荷花池石栏杆。题字用文泉驿正黑生成 |
| 道路（153 条） | OSM highway 中心线按等级给宽度（主干道 16 m … 校内道路 6 m、步道 2.5 m），沿地形起伏贴地 |
| 运动场（63 处）与水体（10 处） | OSM leisure=pitch/track/swimming_pool 与 natural=water，按类型着色 |
| 树木（约 6200 棵） | 在航拍影像上识别树冠颜色，按 10 m 网格自动布设，避开建筑、道路、场地和水面 |

坐标：原点 = 校界质心（116.1233°E，24.3301°N，精确值见 `data/campus.json` 的 `georef`），X 东、Y 北、Z 上（米），Z = 0 对应海拔 78 m（EGM2008）。

## 建筑高度（重要假设）

OSM 中只有 7 栋楼有层数（宪梓大楼 8 层，田家炳师范学院、百年纪念大楼、黄桂清学生活动中心 6 层，荣发阁/优妹阁 4 层，庭芳园 2 层），其余按名称和类型估算，层高 3.3 m：

| 规则 | 层数 / 高度 |
|---|---|
| 学生宿舍（南x、中x 或 building=dormitory） | 6 层 |
| 教工住宅（东x、东x教工）、公寓 | 7 层 |
| 教学、科研、办公楼（…楼、…大楼、…中心、…学院） | 5 层 |
| 图书馆（田家炳图书馆、丽群图书馆） | 6 层 |
| 体育馆、游泳馆、训练馆、会堂、艺术宫 | 16 m |
| 钟楼 | 30 m（已按照片手调为塔身 27 m，另建精细模型，总高约 41 m） |
| 食堂、餐厅 | 3 层 |
| 未命名建筑 | 按占地：< 80 m² 1 层，< 300 m² 3 层，其余 6 层 |

实地核对后，在 `heights.csv` 中改 `层数`、`高度m`，并把 `来源` 改成 `手调`，重新运行两个脚本即可；手调的行在重新下载数据后也会保留。

照片里数得出层数的楼（何侨生、公颜、吴炳连、活活、锡昌、飞马城、东 20–23 等）已在 `heights.csv` 中手调，依据列注明照片编号。

## 建筑外观（照片参考）

外观参照网上公开照片（维基共享资源"嘉应学院"配图、搜狐《这里是嘉应学院！》），照片清单和每栋楼的观察结论见 [`reference/建筑外观依据.md`](reference/建筑外观依据.md)。**照片只作建模参考，没有打包进模型或仓库**；模型由脚本参数化生成。

`building_style.csv` 由 `prep_style.py` 生成，优先级是：手调行原样保留 → 照片（`PHOTO` 表）→ 同组推广（南区宿舍等）→ 按楼型推断。屋顶色列附航拍取样值。要改某栋楼的外观，直接在表中改颜色、立面型或屋顶型，把 `来源` 改成 `手调`，再运行 `blender/build_campus.py`。

其他已知局限：OSM 没有画的建筑（包括校园周边大部分村居）只在航拍底图上可见；立面是参数化贴图，表现墙色和窗型，不是逐窗还原；坡屋顶只做在接近矩形的轮廓上；未找到照片的楼（宪梓体育馆、丽群图书馆、中区宿舍等，清单见参考文档）外观为推断；南校门造型有照片，位置是推断的；10 处 OSM 重复绘制的建筑已去重。

## 重新生成

```bash
python3.11 -m venv bpyenv && bpyenv/bin/pip install "bpy==4.5.*" numpy scipy shapely pillow tifffile imagecodecs
cd models/jiaying_university
../../bpyenv/bin/python prep_data.py                 # 下载 OSM、DEM、航拍 → data/、blender/textures/aerial.jpg、heights.csv
../../bpyenv/bin/python prep_style.py                # → building_style.csv（外观表，手调行保留）
../../bpyenv/bin/python blender/build_campus.py      # → .blend、.glb、data/landmarks.json；加 --render 渲染预览（CPU 约 10 分钟；--views=a,b 只渲染指定视角）
(cd ../../video && npm ci) && node viewer/build_viewer.mjs   # → jiaying-campus-3d.html
```

`cache/`（DEM 图幅、航拍瓦片）不入库，`prep_data.py` 会自动下载。

## 数据与许可

- 建筑、道路、场地、水体、校界：© OpenStreetMap 贡献者，ODbL 许可（`data/osm-raw.xml` 及由它导出的数据、模型同样适用 ODbL）
- 地形：Copernicus GLO-30 DEM（© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018，由欧盟 Copernicus 计划提供）
- 航拍底图与屋面纹理：Esri World Imagery — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community（按 Esri 使用条款，仅限非商业学术用途，须保留署名）
