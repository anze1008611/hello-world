# 嘉应学院江北主校区三维模型（Blender）

广东省梅州市梅江区嘉应学院江北校区（OSM“嘉应学院本部”，校界内约 64 公顷）的写实简模，由 Python 脚本在无界面 Blender 中从开放数据生成，可以改参数后重新生成。

| 文件 | 内容 |
|---|---|
| `jiaying-campus-3d.html` | **网页查看器**（单文件，双击打开）：旋转/缩放、预设视角、楼宇标签、点选查看楼宇属性、按名称查找楼宇、开关树木与周边建筑 |
| `blender/jiaying-campus.blend` | Blender 工程（Blender 4.5 可打开，纹理已打包；场景自定义属性记录地理参考、数据来源和假设） |
| `blender/jiaying-campus.glb` | 同一场景的 glTF（楼宇属性在 extras 中，树木用 `EXT_mesh_gpu_instancing` 实例化） |
| `blender/preview-*.png` | Cycles 渲染预览：全景、西北鸟瞰、田家炳图书馆、钟楼、宪梓体育馆、田径场 |
| `jiaying-campus-game.html` | **校园游戏《嘉园飞驰》**（单文件，双击打开；说明见 [`game/README.md`](game/README.md)） |
| `heights.csv` | 建筑高度表：每栋楼的层数、高度、来源（osm / 估算 / 手调）和依据 |

## 模型内容

| 图层 | 做法 |
|---|---|
| 地形 | Copernicus GLO-30 DEM，5 m 网格；GLO-30 是含建筑和树冠的 DSM，先用 90 m 灰度开运算去掉凸起，再高斯平滑，近似地面。运动场、水面所在处整平（外缘 12 m 过渡），水面下挖 1 m。表面贴 Esri World Imagery 航拍（z18 瓦片，重采样到 0.6 m/像素） |
| 建筑（169 栋，校内 103 栋，有名称 84 栋） | OSM 轮廓挤出；墙脚取轮廓所在处最低地面再埋入 0.8 m（坡地不悬空）；平屋顶 + 0.9 m 女儿墙，屋面贴航拍；立面是按楼型（教学楼、宿舍、住宅、食堂、场馆、钟楼）程序生成的窗格贴图，按 3.6 m 开间 × 3.3 m 层高平铺。钟楼加四坡尖顶（示意） |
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
| 钟楼 | 30 m |
| 食堂、餐厅 | 3 层 |
| 未命名建筑 | 按占地：< 80 m² 1 层，< 300 m² 3 层，其余 6 层 |

实地核对后，在 `heights.csv` 中改 `层数`、`高度m`，并把 `来源` 改成 `手调`，重新运行两个脚本即可；手调的行在重新下载数据后也会保留。

其他已知局限：OSM 没有画的建筑（包括校园周边大部分村居）只在航拍底图上可见；屋顶统一做成平屋顶；立面只表现楼型，不是真实立面；10 处 OSM 重复绘制的建筑已去重。

## 重新生成

```bash
python3.11 -m venv bpyenv && bpyenv/bin/pip install "bpy==4.5.*" numpy scipy shapely pillow tifffile imagecodecs
cd models/jiaying_university
../../bpyenv/bin/python prep_data.py                 # 下载 OSM、DEM、航拍 → data/、blender/textures/aerial.jpg、heights.csv
../../bpyenv/bin/python blender/build_campus.py      # → .blend、.glb；加 --render 渲染预览（CPU 约 4 分钟）
(cd ../../video && npm ci) && node viewer/build_viewer.mjs   # → jiaying-campus-3d.html
```

`cache/`（DEM 图幅、航拍瓦片）不入库，`prep_data.py` 会自动下载。

## 数据与许可

- 建筑、道路、场地、水体、校界：© OpenStreetMap 贡献者，ODbL 许可（`data/osm-raw.xml` 及由它导出的数据、模型同样适用 ODbL）
- 地形：Copernicus GLO-30 DEM（© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018，由欧盟 Copernicus 计划提供）
- 航拍底图与屋面纹理：Esri World Imagery — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community（按 Esri 使用条款，仅限非商业学术用途，须保留署名）
