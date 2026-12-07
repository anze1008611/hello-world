# 《嘉园飞驰》：嘉应学院江北校区开放世界驾驶任务游戏

以本目录的嘉应学院江北校区三维模型为场景的第三人称网页游戏。可以步行，也可以上任意一辆停着的车（小电驴、小轿车、校园观光车，甚至保安巡逻车）开遍校园，完成六个校园任务。闯祸会被校园保安追，有星级；甩掉他们，或者被请去保卫处喝茶。

这是同类型的原创作品，不使用任何现有游戏的名称、角色、美术或音乐。考虑到场景是真实的学校，游戏里**没有武器，也没有伤害**：路人会跳开躲车，被保安拦下的结果只是“批评教育 + 罚款”。

**直接玩：** 双击 `../jiaying-campus-game.html`（单文件，约 13 MB，电脑和手机浏览器都能打开）。

## 玩法

| | |
|---|---|
| 移动 / 驾驶 | WASD 或方向键；Shift 跑步；空格手刹（可以漂移） |
| 上下车 | F（手机点「上车」）。任何停着的车都能上；开走巡逻车会直接加 2 星 |
| 任务 | 走到蓝色光柱处按 E（手机自动弹出），目标是黄色光柱；Esc 打开暂停菜单，可以直接选任务开始 |
| 其他 | C 拍照，H 喇叭，M 地图，鼠标拖动转视角、滚轮调远近 |
| 手机 | 左下摇杆移动，拖动右半屏转视角，右下按钮上车、刹车、拍照、喇叭 |

**星级（最多 3 星）：** 撞巡逻车或停着的车、在运动场或步行道上开车超过 3 秒（小电驴可以走步行道）、校门口超过 30 km/h、差点撞到同学，都会加星。星级越高，出动的巡逻车越多、越快。脱离所有巡逻车的视线（80 m 外或被楼挡住）10 秒降一星。停下来被巡逻车贴住 2.5 秒就会被拦下。

**六个任务（依次解锁）：**

| 任务 | 内容 |
|---|---|
| 1 报到第一天 | 教程：从校门步行到中2，上车，开到东区食堂 |
| 2 外卖速递 | 骑小电驴从东区食堂把外卖送到南1、南5、南8，限时 260 秒 |
| 3 赶早八 | 从南3 赶到李小平教育大楼，限时 230 秒（骑小电驴可以抄步行道） |
| 4 地标打卡 | 给钟楼、田家炳图书馆、情人湖、宪梓体育馆、宪梓艺术宫拍照 |
| 5 环校竞速 | 校门 → 中2 → 东区食堂 → 李小平教育大楼 → 宪梓体育馆 → 校门，跑赢两位对手 |
| 6 迎新接站 | 开观光车去校门接三位新生，送到南3，车损不超过一半 |

进度和金币存在浏览器 localStorage 里。如果当前环境不允许（例如在沙盒 iframe 中打开），标题页会提示，进度只保留到关闭页面。

## 实现

| 文件 | 作用 |
|---|---|
| `prep_game.py` | 从 `../data/campus.json`、`../data/terrain.npz`、`../heights.csv`、`../data/landmarks.json` 生成 `data/world.json`：高程网格、楼宇轮廓（碰撞）、地标碰撞圆（门柱、门卫室、喷泉、钟楼基座、校训石等，字段 `props`）、路网图（寻路）、校门、任务地点、停车点 |
| `../blender/build_game_assets.py` | 在 bpy 中生成低模车辆与角色，导出 `assets/game-assets.glb`（加 `--render` 渲染 `assets/preview.png`） |
| `src/terrain.js`、`collide.js`、`vehicle.js`、`walker.js`、`roadgraph.js`、`ai.js`、`wanted.js`、`missions.js`、`save.js` | 玩法逻辑，不依赖 three，可以在 Node 里测试 |
| `src/scene.js`、`camera.js`、`input.js`、`hud.js`、`audio.js`、`main.js` | 渲染、第三人称相机、键鼠与触屏输入、界面与小地图、WebAudio 合成音效、主循环 |
| `index.html`、`build_game.mjs` | 页面与打包：esbuild 打包脚本，把两个 GLB 和 world.json 内联成单文件 `../jiaying-campus-game.html` |
| `test/*.test.mjs`、`test/e2e.mjs` | 单元测试（碰撞不穿模、星级、任务状态机、AI 寻路与限时余量等）与 Playwright 端到端测试（桌面 + iPhone 13 模拟） |

一些处理：
- 校园 GLB 载入后按材质合并网格。车和人在载入时“烘焙”成顶点色网格，只有车轮、四肢、警灯单独保留。远处的车和路人不画。桌面端一帧约 30 次 draw call，手机端少于 150 次。
- 车辆用街机式自行车模型，有侧向抓地、手刹漂移和坡度。车身用一串圆近似，与楼宇轮廓求解后反弹。每帧最多 4 个子步，低帧率时游戏时间仍与现实同步。
- OSM 里有 7 段车行道穿过楼宇轮廓（骑楼或轮廓偏差），不参与寻路。航拍识别出的树如果落在车行道上，只保留外观，不做碰撞。
- 手机端关闭阴影，随机保留 60% 的树。

## 重新生成

在 `models/jiaying_university/` 下运行（Python 环境同上一级 README）：

```bash
../../bpyenv/bin/python game/prep_game.py                      # → game/data/world.json
../../bpyenv/bin/python blender/build_game_assets.py --render  # → game/assets/game-assets.glb、preview.png
(cd ../../video && npm ci) && node game/build_game.mjs         # → jiaying-campus-game.html
(cd game && npm test)                                           # 单元测试
node game/test/e2e.mjs                                          # 端到端测试（截图写到系统临时目录，可用 OUT= 指定）
```

## 数据与许可

场景数据与上一级模型相同：© OpenStreetMap 贡献者（ODbL）、Copernicus GLO-30 DEM、Esri World Imagery 航拍（仅限非商业学术用途，须保留署名）。楼高多为估算，立面为示意。本游戏是原创同人作品，与嘉应学院没有官方关联。
