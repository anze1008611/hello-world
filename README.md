# hello-world

GIS 与可视化作品集，主要服务于毕业论文《面向智慧公园的二三维一体化 WebGIS 系统设计与实现——以和平县阳明公园为例》。

| 目录 | 内容 |
|---|---|
| [`video/`](video/README.md) | 视频制作流程：HTML + GSAP 画面、Playwright 逐帧截图、FFmpeg 编码 |
| [`video/thesis/`](video/thesis/README.md) | 开题汇报材料：汇报视频、旁白版视频、阳明公园精细三维模型（Blender `.blend` + GLB + 网页查看器）、交互式 PPT |
| [`models/jiaying_university/`](models/jiaying_university/README.md) | 嘉应学院江北主校区三维模型（Blender 脚本生成：OSM 楼宇 + DEM 地形 + 航拍底图，`.blend` + GLB + 网页查看器） |
| [`models/jiaying_university/game/`](models/jiaying_university/game/README.md) | 《嘉园飞驰》：以嘉应学院江北校区模型为场景的第三人称开放世界驾驶任务网页游戏（Three.js，电脑和手机都能玩） |
| [`maps/guangzhou_pop_density_2024/`](maps/guangzhou_pop_density_2024/README.md) | 广州市各区常住人口密度分级图（2024 年，A4 300 dpi，PyQGIS 出图） |

## 快速查看

- 阳明公园三维模型：双击 `video/thesis/park/yangming-park-3d.html`；Blender 文件为 `video/thesis/park/blender/yangming-park-detail.blend`
- 交互式 PPT：双击 `video/thesis/ppt/thesis-proposal-interactive.html`
- 嘉应学院三维模型：双击 `models/jiaying_university/jiaying-campus-3d.html`；Blender 文件为 `models/jiaying_university/blender/jiaying-campus.blend`
- 嘉应学院校园游戏《嘉园飞驰》：双击 `models/jiaying_university/jiaying-campus-game.html`
- 人口密度图：`maps/guangzhou_pop_density_2024/output/`

视频文件（`video/out/`）不入库，按 [`video/thesis/README.md`](video/thesis/README.md) 中的命令重新生成。

## 数据与许可

各目录 README 列出了所用数据及其许可，主要有 Copernicus GLO-30 DEM、© OpenStreetMap 贡献者（ODbL）、Esri World Imagery（仅限非商业学术用途，须署名）、Sentinel-2 cloudless by EOX（CC BY-NC-SA 4.0）和《广州统计年鉴 2025》。
