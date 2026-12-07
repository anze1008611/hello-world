# 毕业论文开题汇报：视频、旁白版、三维模型、交互式 PPT

《面向智慧公园的二三维一体化 WebGIS 系统设计与实现——以和平县阳明公园为例》开题汇报材料，内容来自 Graduation-Thesis 仓库的开题报告。

| 成果 | 文件 | 说明 |
|---|---|---|
| 汇报视频（字幕 + 音乐） | `out/thesis-proposal.mp4` | 约 2.5 分钟，1920×1080 |
| 旁白版视频 | `out/thesis-proposal-narrated.mp4` | 约 4.5 分钟，AI 旁白 + 逐句字幕 + 背景音乐 |
| 阳明公园三维模型 | `park/yangming-park-3d.html`、`park/yangming-park.glb` | 单文件网页查看器（双击打开）；GLB 可导入 Blender / Cesium |
| 交互式 PPT | `ppt/thesis-proposal-interactive.html` | 单文件，双击打开；含三维模型、二三维联动演示、可悬停的剖面图 |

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

- `prep_park.py`：从 `osm-raw.xml`（OpenStreetMap API 下载）和 Copernicus DEM 生成 `park-data.js`（5 m 网格地形 + 要素）、`park-map.jpg`（要素地图纹理）、`park-sat.jpg`（卫星纹理）。
- `park3d.js`：Three.js 模型与查看器（地形、666 级台阶、阳明博物馆、王阳明雕像、园路、公园边界、标签、点选属性），交互式 PPT 也用它。
- `node thesis/park/build_viewer.mjs`：打包脚本、生成单文件查看器 `yangming-park-3d.html`，并在无头浏览器中导出 `yangming-park.glb`。

模型中的假设：OSM 没有建筑高度，建筑统一按 12 m 示意；天梯宽度按 3 m；雕像为底座 + 立柱的示意造型；地形是 30 m DEM 插值到 5 m 再平滑，台阶高差（约 89 m）、坡度（约 20°）都是估算，需要实测核对。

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
