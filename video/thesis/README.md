# 毕业论文开题汇报：视频、旁白版、三维模型、交互式 PPT

《面向智慧公园的二三维一体化 WebGIS 系统设计与实现——以和平县阳明公园为例》开题汇报材料，内容来自 Graduation-Thesis 仓库的开题报告。

| 成果 | 文件 | 说明 |
|---|---|---|
| 汇报视频（字幕 + 音乐） | `out/thesis-proposal.mp4` | 约 2.5 分钟，1920×1080 |
| 旁白版视频 | `out/thesis-proposal-narrated.mp4` | 约 4.5 分钟，AI 旁白 + 逐句字幕 + 背景音乐 |
| 阳明公园精细三维模型 | `park/blender/yangming-park-detail.blend`、`park/blender/yangming-park-detail.glb` | Blender 文件（纹理已打包）和 GLB；由 `park/blender/build_park.py` 生成，预览图 `park/blender/preview-*.png` |
| 三维模型网页查看器 | `park/yangming-park-3d.html` | 单文件（双击打开），加载上面的精细模型；可切换视角、点选查看属性 |
| 交互式 PPT | `ppt/thesis-proposal-interactive.html` | 单文件，双击打开；含精细三维模型、二三维联动演示、可悬停的剖面图 |

`out/` 不入库，按下面的命令重新生成。

## 生成

在 `video/` 目录下：

```bash
npm install
python3 thesis/make_music.py 151 out/thesis-music.wav   # 合成背景音乐（时长 = 各场景之和）
node build.mjs thesis/storyboard.json                    # 输出 out/thesis-proposal.mp4（渲染约 6 分钟）
```

## 场景

| 文件 | 内容 | 时长 |
|---|---|---|
| 01-cover | 封面（卫星影像背景） | 9 s |
| 02-terrain | 研究区三维地形飞行（Three.js，真实 DEM + 影像） | 16 s |
| 03-background | 选题背景：滑坡治理 → 阳明公园 | 18 s |
| 04-status | 研究现状与不足 | 18 s |
| 05-mechanism | 研究目标与二三维一体化四个方面 | 16 s |
| 06-route | 技术路线 | 16 s |
| 07-architecture | 系统总体架构 | 14 s |
| 08-analysis | 空间分析 + 过山顶的真实地形剖面 | 16 s |
| 09-plan | 研究计划甘特图 | 14 s |
| 10-outcome | 预期成果与致谢 | 14 s |

字幕写在每个场景的 `makeScene({ captions: [[开始秒, 结束秒, '文字'], ...] })` 里，改文字或时间直接改这里。以后录了旁白，可以把 `storyboard.json` 的 `audio` 换成旁白文件。

## 旁白版

- 旁白文本：`narration.json`（每个场景一段）。语音由 ElevenLabs（eleven_v4，声音 “Lan Chen – Relaxed University Lecturer”）生成，存于 `voice/<场景>.mp3`，逐字时间戳在 `voice/words.json`。
- `build_narrated.py` 根据时间戳切分字幕、把场景拉长到能放下旁白（动画时间不变，结尾停留），并混音：

```bash
python3 thesis/build_narrated.py                 # 生成 scenes/narration.js、storyboard-narrated.json、out/thesis-narrated-mix.wav
node build.mjs thesis/storyboard-narrated.json   # 输出 out/thesis-proposal-narrated.mp4
```

场景以 `?narrated=1` 打开时使用旁白版的时长和字幕，否则仍是原版。改了旁白文字需要重新生成对应的语音。

## 阳明公园三维模型（`park/`）

### 精细模型（Blender，`park/blender/`）

- `build_park.py`：用 bpy（Blender 4.5 的 Python 模块）从零生成整个场景，输出
  - `yangming-park-detail.blend`：Blender 文件（纹理已打包，可直接用 Blender 4.x 打开；场景自定义属性里记录了坐标参考、数据来源和假设）
  - `yangming-park-detail.glb`：同一场景的 glTF（树木用 `EXT_mesh_gpu_instancing` 实例化），网页查看器和交互式 PPT 都加载它
  - `preview-*.png`：Cycles 渲染预览（加 `--render` 时生成）
- 运行：`python -m venv bpyenv && bpyenv/bin/pip install bpy==4.5.* numpy pillow`（需 Python 3.11），然后在 `park/blender/` 下 `../../../bpyenv/bin/python build_park.py [--render]`（venv 路径按实际调整）。
- 坐标：Blender 原点 = 王阳明雕像（114.9402°E 附近，本地坐标 725.5 E / 613.0 N），X 东、Y 北、Z 上，Z = 0 对应海拔 252 m（EGM2008）。
- 内容与依据：

| 对象 | 依据 |
|---|---|
| 地形（2.5 m 网格，贴 Esri 航拍影像） | Copernicus GLO-30 DEM；山顶平台按公园范围整平到 252 m，西坡削坡按天梯剖面重塑成阶地 |
| 666 级天梯 | 网络资料：666 级、水平投影 213 m、宽 12 m、级高 15 cm（总高差 99.9 m）；影像量得水平 214.4 m、可见 5 处平台 → 建成 6 跑 × 111 级 |
| 中心广场、环形园路、放射园路、花坛、停车场、坡顶观景长廊 | 在 0.35 m 分辨率 Esri World Imagery 上逐一量测 |
| 阳明博物馆 | 平面（台基、三座殿堂、连廊、天井）据影像量测；占地约 1500 m²、建筑面积 2973 m² 据网络资料 |
| 王阳明雕像 | 位置据 OSM 与影像 |
| 树木（5115 株） | 按影像中的树冠位置自动布设 |

模型中的假设（无公开资料，示意）：博物馆层数（主殿两层、侧殿一层）、檐高、屋顶为灰瓦四坡顶及细部、红柱白墙与门窗；雕像为站姿青铜像、像高约 5 m、面向西；天梯两侧 1.2 m 侧墙；树种与树高。网上照片未能抓取（页面需脚本渲染或拒绝访问），有现场照片可进一步细化博物馆和雕像。

> 注意：旁白版视频与 PPT 第 8 页的“水平约 240 m、升高约 90 m”来自 DEM 剖面（含植被的 DSM，且剖面线与天梯不完全重合），与资料值 213 m / 100 m 不同。

### 网页查看器

- `park3d.js`：Three.js 查看器，加载上面的 GLB（视角切换、标签、点选属性、树木开关、垂直夸张），交互式 PPT 也用它。
- `node thesis/park/build_viewer.mjs`：打包脚本，并把 GLB 内联成单文件查看器 `yangming-park-3d.html`。
- `prep_park.py`：从 `osm-raw.xml`（OpenStreetMap）和 Copernicus DEM 生成 `park-data.js` 等，PPT 的二维地图和第一版简易模型（`yangming-park.glb`）用它。

## 交互式 PPT（`ppt/`）

`slides.html` 是源文件（引用上级目录的数据和脚本，可直接打开）；`node thesis/ppt/build_ppt.mjs` 把讲稿（来自 `narration.json`）、数据、脚本、图片全部内联成 `thesis-proposal-interactive.html`。

操作：`→` / 空格 下一步，`←` 上一页，`S` 讲稿，`O` 目录，`F` 全屏，`?` 帮助；网址末尾 `#5` 可直接跳到第 5 页。

## 地形数据

`assets/terrain.js` 和 `assets/texture.jpg` 由 `prep_terrain.py` 生成：

- DEM：Copernicus GLO-30（DSM，含植被与建筑，EGM2008 基准），`Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif`
- 影像：Sentinel-2 cloudless 2023 by EOX（CC BY-NC-SA 4.0），画面中已署名

```bash
python prep_terrain.py Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif   # 需要 numpy、tifffile、imagecodecs、pillow
```

在开题报告坐标（114°56′18″E，24°26′41″N）处，DEM 高程只有约 210 m；向东约 560 m 的局部最高点（114.9438°E，24.4449°N）为 316.8 m，视频中标注为“东山岭高点”。

注意：根据 OpenStreetMap，阳明公园（阳明博物馆、王阳明雕像）位于这个高点以西约 300–400 m、DEM 高程约 251–255 m 的山脊平台上，从县城一侧沿 666 级“天梯”上山。早期版本的视频把 316.8 m 的点标成了“阳明公园”，现已更正。它比报告的 301.1 m 高约 16 m，可能来自植被高度（DSM）和高程基准差异（EGM2008 与 1985 国家高程基准），寒假实地核对时可以一并确认。

## 数据与许可

- 地形：Copernicus GLO-30 DEM（© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018，由欧盟 Copernicus 计划提供）
- 要素：© OpenStreetMap 贡献者，ODbL 许可（`park/osm-raw.xml` 及由它导出的数据同样适用 ODbL）
- 影像：Sentinel-2 cloudless 2023 by EOX IT Services GmbH，CC BY-NC-SA 4.0（非商业使用，须署名）
- 精细模型的航拍纹理与量测：Esri World Imagery — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community（按 Esri 使用条款，仅限非商业学术用途，须保留署名）
- 天梯、博物馆数据：百度百科“阳明公园”词条及旅游网站资料
