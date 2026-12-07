# 毕业论文开题汇报视频

《面向智慧公园的二三维一体化 WebGIS 系统设计与实现——以和平县阳明公园为例》开题汇报，约 2.5 分钟，1920×1080，带字幕和背景音乐。内容来自 Graduation-Thesis 仓库的开题报告。

## 生成

在 `video/` 目录下：

```bash
npm install
python3 thesis/make_music.py 151 out/thesis-music.wav   # 合成背景音乐（时长 = 各场景之和）
node build.mjs thesis/storyboard.json                    # 输出 out/thesis-proposal.mp4，约 6 分钟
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

## 地形数据

`assets/terrain.js` 和 `assets/texture.jpg` 由 `prep_terrain.py` 生成：

- DEM：Copernicus GLO-30（DSM，含植被与建筑，EGM2008 基准），`Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif`
- 影像：Sentinel-2 cloudless 2023 by EOX（CC BY-NC-SA 4.0），画面中已署名

```bash
python prep_terrain.py Copernicus_DSM_COG_10_N24_00_E114_00_DEM.tif   # 需要 numpy、tifffile、imagecodecs、pillow
```

在开题报告坐标（114°56′18″E，24°26′41″N）处，DEM 高程只有约 210 m；向东约 560 m 的局部最高点（114.9438°E，24.4449°N）为 316.8 m，视频中标注的是这个点。它比报告的 301.1 m 高约 16 m，可能来自植被高度（DSM）和高程基准差异（EGM2008 与 1985 国家高程基准），寒假实地核对时可以一并确认。
