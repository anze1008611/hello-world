# 《嘉园飞驰》 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal：** 做一个第三人称、开放世界的驾驶任务网页游戏，场景是嘉应学院江北校区。打包成单个 HTML，电脑和手机都能玩。

**Architecture：**
- 可视场景直接复用已有的 `jiaying-campus.glb`。
- 玩法逻辑（地形、碰撞、车辆、星级、任务、寻路）写成不依赖 three 的纯 ES 模块，在二维数据坐标 (x 东, y 北, z 上) 下运行，用 `node --test` 测试。
- 渲染层负责把坐标换成 three 的 (x, z, -y)。
- 车辆和角色由 bpy 脚本生成，放在一个资产 GLB 里。

**Tech Stack：** three 0.170、esbuild（取自 `video/node_modules`），bpy 4.5（`/home/user/bpyenv`），Python 3.11 + numpy，Playwright。

**Spec：** `docs/superpowers/specs/2026-12-07-jiaying-campus-game-design.md`

## Global Constraints
- 原创作品：界面、代码和文件里都不出现 “GTA”、Rockstar 或任何现成游戏的名字和素材。游戏名为《嘉园飞驰》。
- 没有枪械，不伤人：被抓后显示“请去保卫处喝茶”；撞到路人时，人跳开，车停下，加 1 星。
- 星级上限 3。被抓的判定：时速低于 2 km/h，且 4 m 内有巡逻车，持续 2.5 s。甩脱的判定：看不见玩家持续 10 s，降 1 星。看不见的标准是距离超过 80 m，或视线被楼挡住。
- 加星条件：开走巡逻车 +2；在运动场或步行道上开车超过 3 s +1；校门测速超过 30 km/h +1；撞巡逻车或停着的车 +1。
- 单文件不超过 16 MB，手机端 draw call 少于 150，所有界面文字用中文。
- 标题页和 README 署名 OSM ODbL、Copernicus、Esri，并注明仅限非商业用途。

## Review Focus
1. 车高速撞到楼角，或贴着两堵墙之间的窄缝开，不能穿模、卡死或抖动。测试 `vehicle.test` 里的“高速撞墙 1000 帧”和“墙角”两项。
2. 开出地形范围或掉进水里时，要落水重生，不能掉进虚空。测试 `world 边界` 和 `水体重生`。
3. 任务进行中被抓或落水，任务判定失败，不会卡在半完成的状态。测试 `missions.test` 里的“失败后可重开”。
4. 手机竖屏、窗口缩放、切到后台再回来时，dt 要被限制住（不超过 0.05），车不会瞬移。测试 `stepVehicle` 在 dt=1 时被钳制。
5. localStorage 不可用时游戏照常运行。测试 `save.test` 中的“localStorage 抛错时退回内存存储”。

---

### Task 1：world.json 数据（`models/jiaying_university/game/prep_game.py`）
**Produces：** `game/data/world.json`，字段如下：
- `hm`：高程，`{w,h,x0,y0,grid,b64}`，b64 是行主序的 Int16 厘米值，行 0 对应 y0
- `buildings[]`：`{id,name,h,campus,rings}`
- `water[]`、`pitches[]`：`rings`
- `roads[]`：`{kind,width,drive,pts}`
- `graph`：`{nodes:[[x,y]], edges:[[a,b,len,drive]]}`
- `gates[]`：`[x,y]`
- `places{名称:{x,y,door:[x,y]}}`
- `parking[]`：`[x,y,heading]`
- `extent`

- [ ] 生成后自检：路网里车行道的最大连通分量覆盖每个 `places` 的最近节点。
- [ ] 提交。

### Task 2：纯逻辑核心（`game/src/{terrain,collide,roadgraph,vehicle,walker,wanted,missions,save}.js`，测试在 `game/test/*.test.mjs`）
**Produces：**
- `createTerrain(hm)`：返回 `{height(x,y), inBounds(x,y)}`
- `createCollider(world, extraCircles)`：返回以下方法
  - `resolveCircle(p,r)`：返回 `{hit,nx,ny,depth}`，并就地修改 p
  - `lineOfSight(ax,ay,bx,by)`：返回 bool
  - `inWater(x,y)`、`onPitch(x,y)`：返回 bool
- `buildGraph(graph)`：返回 `{nearest(x,y,drive), path(a,b)}`
- `VEHICLES` 规格表（scooter、shuttle、car、patrol）
- `createVehicle(type,x,y,heading)`
- `stepVehicle(v,input,dt,env)`：返回 `events[]`
- `createWalker`、`stepWalker`
- `createWanted()`：返回 `{stars, add(n,reason), update(dt,ctx)}`，`update` 返回事件，取值为 `'busted' | 'drop' | 'cleared'`
- `MISSIONS`、`createMissionRunner(world)`：`.start(id)`、`.update(dt,state)`，返回事件 `{type:'step'|'done'|'fail', text}`
- `createSave()`

- [ ] 先写失败的测试，再实现，直到全部通过（覆盖上面 Review Focus 的 1–5 条）。
- [ ] 提交。

### Task 3：游戏资产（`models/jiaying_university/blender/build_game_assets.py`）
**Produces：** `game/assets/game-assets.glb`，其中对象名为 `veh_scooter`、`veh_shuttle`、`veh_car`、`veh_patrol`（带子对象 `light_red`、`light_blue`）和 `chr_student`（子对象 `torso`、`head`、`arm_l`、`arm_r`、`leg_l`、`leg_r`）。车头朝 +X，原点在地面中心。
- [ ] 导出后自检每个对象的三角面少于 3k，渲染一张 `game/assets/preview.png`。
- [ ] 提交。

### Task 4：渲染与交互（`game/src/{main,scene,camera,input,hud,minimap,audio,patrol}.js`、`game/index.html`）
- [ ] 加载两个 GLB 和 world.json，让人走动、上车、开车，镜头跟随。
- [ ] 巡逻车 AI 和对手 AI。
- [ ] HUD、小地图、大地图、暂停菜单、触屏操作、音效、任务流程。
- [ ] 加 `?debug=1` 调试钩子 `window.__game`，提供 `teleport`、`state`、`startMission`。
- [ ] 提交。

### Task 5：打包、端到端测试、文档、发布
- [ ] 用 `game/build_game.mjs` 生成 `../jiaying-campus-game.html`。
- [ ] 跑 `game/test/e2e.mjs`（Playwright），覆盖桌面端和 iPhone 13 两种视口，检查项见设计文档的“验证”一节。
- [ ] 写 README，根 README 加一行。
- [ ] 提交、推送，并发布为私有 artifact。
