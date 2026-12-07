// 《嘉园飞驰》入口：加载场景与数据，运行游戏循环，编排玩家、车辆、路人、保安、任务与界面。
import * as THREE from 'three';
import { createTerrain } from './terrain.js';
import { createCollider, onDriveRoad } from './collide.js';
import { buildGraph } from './roadgraph.js';
import { createVehicle, stepVehicle, collideVehicles, bodyCircles, speedOf, VEHICLES } from './vehicle.js';
import { createWalker, stepWalker, RADIUS as WALK_R } from './walker.js';
import { createWanted, SEEN_DIST } from './wanted.js';
import { createDriverAI } from './ai.js';
import { MISSIONS, createMissionRunner } from './missions.js';
import { createSave } from './save.js';
import { angDiff } from './geom.js';
import { createRenderer, createWorldScene, loadCampus, loadAssets, poseCharacter, createBeacon, toV3 } from './scene.js';
import { createCameraRig } from './camera.js';
import { createInput } from './input.js';
import { createHUD } from './hud.js';
import { createAudio } from './audio.js';

const $ = (s) => document.querySelector(s);
const MOBILE = matchMedia('(pointer: coarse)').matches || /Android|iPhone|iPad/i.test(navigator.userAgent);
const DEBUG = new URLSearchParams(location.search).has('debug');
const SEAT = { scooter: [-0.4, 0, 0], shuttle: [0.75, -0.06, -0.35] };
const PASSENGER_SEATS = [[-0.35, -0.06, 0.35], [-0.35, -0.06, -0.35], [-1.45, -0.06, 0.35]];
const KEYS = MOBILE ? { use: '点「上车」', start: '点「开始」' } : { use: '按 F', start: '按 E' };
document.body.classList.toggle('mobile', MOBILE);

async function boot() {
  const data = window.GAME_DATA;
  const setLoad = (t) => { $('#loading').textContent = t; };
  setLoad('读取校园数据…');
  const world = data.world;
  const terrain = createTerrain(world.hm);
  const graph = buildGraph(world.graph);
  const renderer = createRenderer($('#view'), MOBILE);
  const { scene, follow } = createWorldScene(MOBILE);
  const camera = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.3, MOBILE ? 650 : 1100);
  setLoad('加载校园模型…');
  const campus = await loadCampus(data.campusGLB, scene, MOBILE ? 0.6 : 1);
  setLoad('加载车辆与角色…');
  const A = await loadAssets(data.assetsGLB);
  // 航拍识别的树偶尔落在车行道上：保留外观，去掉碰撞，免得路中间有“隐形墙”
  const collider = createCollider(world, campus.trees.filter(([x, y]) => !onDriveRoad(world, x, y)).concat(world.props || []));
  const env = { terrain, collider };
  const input = createInput(renderer.domElement, $('#touch'));
  const hud = createHUD(world);
  const audio = createAudio();
  const store = createSave();
  let save = store.load();
  const runner = createMissionRunner(world);
  const wanted = createWanted();
  const rig = createCameraRig(camera);

  // ---------------------------------------------------------------- 实体
  const tmp = new THREE.Vector3();
  const vehicles = [], npcs = [];
  function addVehicle(type, x, y, heading, kind = 'parked', color) {
    const v = createVehicle(type, x, y, heading);
    const p = { x, y }; collider.resolveCircle(p, v.spec.wid / 2 + 0.2); v.x = p.x; v.y = p.y;
    v.z = terrain.height(v.x, v.y);
    const vis = A.vehicle(type, color); scene.add(vis.root);
    const e = { v, vis, kind, spin: 0, ai: null, id: vehicles.length + ':' + type };
    vehicles.push(e); syncVehicle(e, 0); return e;
  }
  function removeVehicle(e) { scene.remove(e.vis.root); vehicles.splice(vehicles.indexOf(e), 1); }
  function addNPC(x, y, heading, tag, shirt) {
    const vis = A.character(shirt); scene.add(vis.root);
    const n = { x, y, z: terrain.height(x, y), heading, tag, vis, phase: Math.random() * 6, dodge: null, seated: null };
    npcs.push(n); return n;
  }
  function removeNPC(n) { (n.seated || scene).remove(n.vis.root); npcs.splice(npcs.indexOf(n), 1); }

  // 停放车辆：按停车点随机车型；校门附近停一辆巡逻车
  const gate = world.places['校门'];
  world.parking.forEach(([x, y, h], i) => {
    const r = (i * 7919) % 100;
    addVehicle(r < 45 ? 'car' : r < 85 ? 'scooter' : 'shuttle', x, y, h);
  });
  {
    let best = null, bd = 1e9;
    for (const e of vehicles) { const d = Math.hypot(e.v.x - gate.x, e.v.y - gate.y); if (d < bd && e.v.type === 'car') { bd = d; best = e; } }
    if (best) { const { x, y, heading } = best.v; removeVehicle(best); addVehicle('patrol', x, y, heading); }
  }
  // 路人：分布在有名字的校内楼宇门口
  const named = Object.entries(world.places).filter(([n, p]) => p && !/^侧门/.test(n));
  named.forEach(([n, p], i) => {
    if (i % 3) return;
    const a = p.heading + ((i % 5) - 2) * 0.3, d = 4 + (i % 4);
    const x = p.door[0] + Math.cos(a) * d, y = p.door[1] + Math.sin(a) * d;
    if (collider.buildingAt(x, y) || collider.inWater(x, y)) return;
    addNPC(x, y, a + Math.PI, 'ambient');
  });

  // 玩家
  const player = { mode: 'foot', w: createWalker(gate.door[0] + 6, gate.door[1] - 4, 0), car: null, vis: A.character('#ff4757') };
  scene.add(player.vis.root);
  rig.snap(Math.atan2(world.places['中2'].door[1] - player.w.y, world.places['中2'].door[0] - player.w.x));

  // 任务点标记
  const markers = MISSIONS.map((m) => {
    const b = createBeacon('#2f8cff'); b.scale.set(0.6, 0.6, 0.6); scene.add(b);
    return { m, b, cool: false };
  });
  const beacon = createBeacon(); beacon.visible = false; scene.add(beacon);

  const patrols = () => vehicles.filter((e) => e.kind === 'patrol');
  const rivals = () => vehicles.filter((e) => e.kind === 'rival');
  const unlocked = (m) => { const i = MISSIONS.indexOf(m); return i === 0 || save.done.includes(MISSIONS[i - 1].id); };

  // ---------------------------------------------------------------- 同步外观
  function syncVehicle(e, dt) {
    const v = e.v, sp = speedOf(v);
    e.vis.root.position.copy(toV3(v.x, v.y, v.z, tmp));
    const lean = v.type === 'scooter' ? Math.max(-0.35, Math.min(0.35, -v.yawRate * sp * 0.05)) : 0;
    e.vis.body.rotation.set(v.roll + lean, v.heading, v.pitch, 'YZX');
    e.spin += (sp * dt) / 0.3;
    for (const w of e.vis.wheels) { w.obj.rotation.z = -e.spin; if (w.front) w.obj.rotation.y = v.steer; }
    if (e.vis.lights.red) {
      const on = e.kind === 'patrol' && wanted.stars > 0, ph = Math.floor(performance.now() / 180) % 2;
      e.vis.lights.red.material.emissiveIntensity = on && ph ? 6 : on ? 0.2 : 0.4;
      e.vis.lights.blue.material.emissiveIntensity = on && !ph ? 6 : on ? 0.2 : 0.4;
    }
  }
  function syncNPC(n, dt) {
    if (n.seated) { poseCharacter(n.vis, 0, 0, true); return; }
    n.vis.root.position.copy(toV3(n.x, n.y, n.z, tmp));
    n.vis.root.rotation.y = n.heading;
    if (n.dodge) poseCharacter(n.vis, (n.phase += dt * 14), 6);
    else { poseCharacter(n.vis, 0, 0); n.vis.body.rotation.y = Math.sin(performance.now() / 900 + n.phase) * 0.15; }
  }

  // ---------------------------------------------------------------- 上下车
  function nearestVehicle(maxD = 2.6) {
    let best = null, bd = maxD;
    for (const e of vehicles) {
      if (e.kind === 'rival' || e === player.car) continue;
      for (const c of bodyCircles(e.v)) { const d = Math.hypot(c.x - player.w.x, c.y - player.w.y) - c.r; if (d < bd) { bd = d; best = e; } }
    }
    return best;
  }
  function seatPlayer(e) {
    const s = SEAT[e.v.type];
    if (s) { e.vis.body.add(player.vis.root); player.vis.root.position.set(...s); player.vis.root.rotation.set(0, 0, 0); player.vis.body.rotation.set(0, 0, 0); poseCharacter(player.vis, 0, 0, true); }
    else player.vis.root.removeFromParent();
  }
  function enter(e) {
    if (e.kind === 'patrol' && speedOf(e.v) > 1.5) return;
    const wasPatrol = e.v.type === 'patrol';
    e.kind = 'player'; e.ai = null; player.car = e; player.mode = 'drive';
    seatPlayer(e);
    audio.tone(520, 0.08); hud.toast(`坐上了${e.v.spec.name}`);
    if (wasPatrol) addStar(2, '开走了保安巡逻车');
  }
  function exit() {
    const e = player.car, v = e.v; if (!e) return;
    if (Math.abs(speedOf(v)) > 4) { hud.toast('车速太快，先停下来（空格 / 刹车）'); return; }
    const side = v.spec.wid / 2 + 0.7;
    const spots = [[-Math.sin(v.heading), Math.cos(v.heading)], [Math.sin(v.heading), -Math.cos(v.heading)], [-Math.cos(v.heading), -Math.sin(v.heading)]];
    let pos = null;
    for (const [dx, dy] of spots) {
      const x = v.x + dx * (side + (dx === -Math.cos(v.heading) ? v.spec.len / 2 : 0)), y = v.y + dy * side;
      if (!collider.buildingAt(x, y) && !collider.inWater(x, y)) { pos = [x, y]; break; }
    }
    pos = pos || [v.x, v.y];
    player.w.x = pos[0]; player.w.y = pos[1]; player.w.heading = v.heading; player.w.speed = 0;
    scene.add(player.vis.root); player.vis.root.rotation.set(0, 0, 0);
    e.kind = 'parked'; player.car = null; player.mode = 'foot';
  }

  // ---------------------------------------------------------------- 星级、保安、事件
  let spawnCool = 0;
  function addStar(n, reason) {
    if (wanted.add(n, reason)) { hud.toast(`★ 保安注意到你了：${reason}`); audio.star(); }
  }
  // 在玩家附近、沿路网 110–280 m 处、且看不见玩家的路口刷出巡逻车（保证能较快赶到）
  function spawnPatrol(px, py) {
    const near = [...graph.reach(graph.nearest(px, py), 280)].filter(([n, d]) => d > 110)
      .map(([n]) => world.graph.nodes[n]).filter(([x, y]) => !collider.lineOfSight(x, y, px, py) || Math.hypot(x - px, y - py) > 90);
    if (!near.length) return null;
    const [x, y] = near[Math.floor(Math.random() * near.length)];
    const e = addVehicle('patrol', x, y, Math.atan2(py - y, px - x), 'patrol');
    e.ai = createDriverAI(graph, collider, { maxSpeed: 15 + wanted.stars * 3, arrive: true });
    return e;
  }
  const playerPos = () => (player.car ? player.car.v : player.w);
  function respawnOnFoot(x, y, heading) {
    if (player.car) { const e = player.car; player.car = null; e.kind = 'parked'; scene.add(player.vis.root); }
    player.mode = 'foot'; Object.assign(player.w, { x, y, heading, speed: 0 }); player.vis.root.rotation.set(0, 0, 0);
    rig.snap(heading);
  }
  function clearPatrols() { for (const e of patrols()) removeVehicle(e); wanted.clear(); }
  function busted() {
    const fine = Math.min(save.money, 50); save.money -= fine; store.save(save);
    failMission('被保安拦下了');
    hud.banner('请去保卫处喝茶', fine ? `批评教育 + 罚款 ¥${fine}` : '批评教育一次，下次注意', 'bad', 4200);
    audio.fail(); clearPatrols();
    respawnOnFoot(gate.door[0] + 5, gate.door[1] - 6, 0);
  }
  function drown() {
    const e = player.car, v = e.v;
    const ni = graph.nearest(v.x, v.y), [x, y] = world.graph.nodes[ni];
    respawnOnFoot(x, y, v.heading); removeVehicle(e);
    failMission('车开进水里了');
    hud.banner('扑通！', '车开进湖里了，人没事，下次看路', 'bad'); audio.fail();
  }

  // ---------------------------------------------------------------- 任务
  let raceCountdown = 0, missionNPCs = [];
  function placeBeside(place, offset = 4) {
    const p = world.places[place], ni = graph.nearest(p.door[0], p.door[1]);
    const nb = graph.adj[ni].find(([, , d]) => d);
    const [ax, ay] = world.graph.nodes[ni], [bx, by] = nb ? world.graph.nodes[nb[0]] : [ax + 1, ay];
    const h = Math.atan2(by - ay, bx - ax);
    return { x: p.door[0] + Math.sin(h) * offset, y: p.door[1] - Math.cos(h) * offset, h };
  }
  function startMission(m, teleport) {
    if (player.car && teleport) exit();
    clearPatrols();
    for (const e of [...vehicles]) if (e.kind === 'rival' || (e.missionSpawn && e !== player.car)) removeVehicle(e);
    let spawned = null;
    if (m.start.spawn) {
      const s = placeBeside(m.start.spawnAt || m.start.place, 3.2);
      spawned = addVehicle(m.start.spawn, s.x, s.y, s.h, 'parked', m.start.spawn === 'car' ? '#f0c419' : undefined);
      spawned.missionSpawn = true;
    }
    if (teleport || !player.car) {
      // 站到任务车左侧（靠路中一侧）；任务车不在起点时（如任务 1）站在起点门口
      const v = spawned && !m.start.spawnAt ? spawned.v : null;
      if (v) { const d = v.spec.wid / 2 + 0.9; respawnOnFoot(v.x - Math.sin(v.heading) * d, v.y + Math.cos(v.heading) * d, v.heading); }
      else { const s = placeBeside(m.start.place, -1); respawnOnFoot(s.x, s.y, s.h); }
    }
    const ev = runner.start(m.id);
    hud.banner(m.title, ev.text, 'info', 4500); audio.beep();
    const step = runner.current();
    if (step.type === 'race') {
      const s = placeBeside(m.start.place, 3.2);
      for (let k = 0; k < step.rivals; k++) {
        const off = 6 + k * 6;
        const r = addVehicle('car', s.x - Math.cos(s.h) * off, s.y - Math.sin(s.h) * off, s.h, 'rival', ['#ff8c1a', '#8e44ad'][k]);
        r.ai = createDriverAI(graph, collider, { maxSpeed: 14.5 - k * 1.5, directRange: 25 }); r.cp = 0;
      }
      raceCountdown = 4;
    }
    onStep();
  }
  function onStep() {
    const s = runner.current();
    if (s && s.npc) {
      const p = world.places[s.place];
      for (let k = 0; k < s.npc; k++) missionNPCs.push(addNPC(p.door[0] + 3 + k * 1.2, p.door[1] + 2, 0, 'freshman', ['#f0c419', '#5cb85c', '#ef7aa6'][k]));
    }
  }
  function boardPassengers() {
    const car = player.car; if (!car) return;
    missionNPCs.forEach((n, k) => { car.vis.body.add(n.vis.root); n.vis.root.position.set(...PASSENGER_SEATS[k % 3]); n.vis.root.rotation.set(0, 0, 0); n.seated = car.vis.body; });
  }
  function endMissionCleanup() {
    for (const n of missionNPCs) removeNPC(n); missionNPCs = [];
    for (const e of rivals()) removeVehicle(e);
    raceCountdown = 0;
  }
  function failMission(reason) {
    if (!runner.active) return;
    runner.fail(reason); endMissionCleanup();
    hud.setMission(null); hud.setTimer(null);
  }
  function handleMissionEvents(evs) {
    for (const e of evs) {
      if (e.type === 'step') {
        if (e.prev.npc) boardPassengers();
        hud.toast(e.text); audio.beep(); onStep();
      } else if (e.type === 'checkpoint') { hud.toast(e.text); audio.beep(); }
      else if (e.type === 'hint') hud.toast(e.text, 1600);
      else if (e.type === 'done') {
        save.money += e.reward;
        const first = !save.done.includes(e.mission.id);
        if (first) save.done.push(e.mission.id);
        const best = save.best[e.mission.id]; if (!best || e.time < best) save.best[e.mission.id] = Math.round(e.time);
        store.save(save);
        const next = MISSIONS[MISSIONS.indexOf(e.mission) + 1];
        hud.banner('任务完成！', `${e.mission.title}　+¥${e.reward}　用时 ${Math.round(e.time)} 秒` + (first && next && !save.done.includes(next.id) ? `<br>解锁新任务「${next.title}」` : first && save.done.length === MISSIONS.length ? '<br>六个任务全部完成，嘉园车神就是你！' : ''), 'ok', 5000);
        audio.success(); endMissionCleanup(); hud.setMission(null); hud.setTimer(null);
      } else if (e.type === 'fail') {
        hud.banner('任务失败', e.text + '　可以回到蓝色任务点重新开始', 'bad', 4000); audio.fail(); endMissionCleanup();
        hud.setMission(null); hud.setTimer(null);
      }
    }
  }

  // ---------------------------------------------------------------- 菜单与对话框
  let state = 'title', dialogMission = null;
  const show = (id, v) => { $(id).hidden = !v; };
  function openDialog(m) {
    dialogMission = m; state = 'dialog';
    $('#dialog h2').textContent = m.title;
    $('#dialog p').textContent = m.intro;
    $('#dialog .reward').textContent = `奖励 ¥${m.reward}` + (m.timeLimit ? `　限时 ${m.timeLimit} 秒` : '') + (save.best[m.id] ? `　最佳 ${save.best[m.id]} 秒` : '');
    show('#dialog', true);
  }
  function closeDialog(go) {
    show('#dialog', false); state = 'play';
    if (go && dialogMission) startMission(dialogMission, false);
    dialogMission = null;
  }
  $('#dialog .go').onclick = () => closeDialog(true);
  $('#dialog .no').onclick = () => closeDialog(false);
  function renderMissionList() {
    $('#mlist').innerHTML = MISSIONS.map((m, i) => {
      const ok = unlocked(m), done = save.done.includes(m.id);
      return `<li class="${ok ? '' : 'locked'}"><span>${i + 1}. ${m.title}${done ? ' <b>✓</b>' : ''}</span>` +
        (ok ? `<button data-m="${m.id}">${done ? '重玩' : '开始'}</button>` : '<em>完成上一个任务解锁</em>') + '</li>';
    }).join('');
    $('#mlist').querySelectorAll('button').forEach((b) => (b.onclick = () => { closePause(); startMission(MISSIONS.find((m) => m.id === b.dataset.m), true); }));
  }
  function openPause() { state = 'pause'; renderMissionList(); $('#sound').textContent = audio.muted ? '声音：关' : '声音：开'; show('#pause', true); }
  function closePause() { show('#pause', false); state = 'play'; }
  $('#resume').onclick = closePause;
  $('#sound').onclick = () => { audio.setMuted(!audio.muted); $('#sound').textContent = audio.muted ? '声音：关' : '声音：开'; };
  $('#reset').onclick = () => { if (confirm('确定清空存档（金币与任务进度）？')) { store.reset(); save = store.load(); renderMissionList(); hud.setMoney(save.money); } };
  $('#help-btn').onclick = () => show('#help', true);
  $('#help .close').onclick = () => show('#help', false);
  $('#pause-btn').onclick = () => (state === 'play' ? openPause() : state === 'pause' ? closePause() : 0);
  $('#map-btn').onclick = () => hud.toggleBig();
  $('#bigmap').onclick = () => hud.toggleBig(false);
  $('#start').onclick = () => {
    audio.start(); show('#title', false); state = 'play';
    hud.toast(MOBILE ? '左下摇杆移动，拖动右半屏转视角。走到蓝色光柱开始任务' : 'WASD 移动，鼠标拖动转视角。走到蓝色光柱开始任务', 5000);
  };
  $('#start').disabled = false; $('#start').textContent = save.done.length ? '继续游戏' : '开始游戏';
  setLoad(store.persistent ? '' : '（当前环境无法长期存档，进度只保留到关闭页面）');
  hud.setMoney(save.money); hud.setStars(0);

  // ---------------------------------------------------------------- 主循环
  let last = performance.now(), mapT = 0, fps = 60;
  addEventListener('resize', () => { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden && state === 'play') openPause(); });

  function frame(now) {
    requestAnimationFrame(frame);
    const rawDt = (now - last) / 1000; last = now;
    const dt = Math.min(rawDt, 0.05); fps += (1 / Math.max(rawDt, 1e-3) - fps) * 0.2;
    const inp = input.poll();
    if (inp.act.has('pause')) { if (state === 'play') openPause(); else if (state === 'pause') closePause(); else if (state === 'dialog') closeDialog(false); }
    if (state === 'dialog' && inp.act.has('start')) closeDialog(true);
    if (inp.act.has('map') && state === 'play') hud.toggleBig();
    // 低帧率时把一帧拆成多个子步（最多 4 步，每步 ≤ 0.05 s），保证游戏时间与现实同步
    if (state === 'play') {
      const span = Math.min(rawDt, 0.2), steps = Math.max(1, Math.ceil(span / 0.05 - 1e-6));
      for (let k = 0; k < steps; k++) update(span / steps, k === 0 ? inp : { ...inp, act: new Set(), look: { dx: 0, dy: 0, zoom: 0 } });
    }
    hud.tick(dt);
    const P = playerPos();
    follow(toV3(P.x, P.y, P.z, tmp));
    renderer.render(scene, camera);
    if ((mapT -= rawDt) <= 0 || hud.bigOpen) { mapT = 0.05; drawMaps(); }
  }

  function update(dt, inp) {
    if (inp.act.size) audio.start();
    const P = playerPos();
    // ---- 玩家
    let photo = false;
    if (inp.act.has('photo')) { photo = true; hud.flash(); audio.shutter(); }
    if (inp.act.has('horn')) audio.horn();
    if (inp.act.has('use')) {
      if (player.mode === 'foot') { const e = nearestVehicle(); if (e) enter(e); else hud.toast('附近没有可以上的车', 1200); }
      else exit();
    }
    if (player.mode === 'foot') {
      stepWalker(player.w, inp, rig.yaw, dt, env);
      for (const e of vehicles) for (const c of bodyCircles(e.v)) {
        const dx = player.w.x - c.x, dy = player.w.y - c.y, d = Math.hypot(dx, dy), m = c.r + WALK_R;
        if (d < m && d > 1e-6) { player.w.x = c.x + (dx / d) * m; player.w.y = c.y + (dy / d) * m; }
      }
      const vis = player.vis;
      vis.root.position.copy(toV3(player.w.x, player.w.y, player.w.z, tmp)); vis.root.rotation.y = player.w.heading;
      poseCharacter(vis, player.w.phase, player.w.speed);
    } else {
      const ctl = raceCountdown > 0 ? { throttle: 0, steer: inp.steer, handbrake: true } : inp;
      const ev = stepVehicle(player.car.v, ctl, dt, env);
      for (const e of ev) {
        if (e.type === 'crash') { audio.crash(e.impact); if (e.impact > 8) hud.toast('砰！', 700); }
        if (e.type === 'water') { drown(); break; }
      }
    }
    // ---- 其他车辆
    if (raceCountdown > 0) {
      const before = Math.ceil(raceCountdown); raceCountdown -= dt; const after = Math.ceil(raceCountdown);
      if (after !== before) { hud.banner(after > 0 ? String(after) : '出发！', '', 'info', 900); audio.tone(after > 0 ? 660 : 990, 0.2, 'square', 0.15); }
    }
    let rivalFinished = false;
    const step = runner.current(), route = runner.racePoints();
    for (const e of vehicles) {
      if (e === player.car) continue;
      const v = e.v;
      if (e.ai && e.kind === 'patrol') {
        const target = wanted.stars > 0 ? P : { x: v.x + Math.cos(v.heading) * 50, y: v.y + Math.sin(v.heading) * 50 };
        stepVehicle(v, wanted.stars > 0 ? e.ai.update(v, target, dt) : { throttle: 0, handbrake: true }, dt, env);
      } else if (e.ai && e.kind === 'rival') {
        if (raceCountdown > 0 || !route.length) { stepVehicle(v, { handbrake: true }, dt, env); continue; }
        const t = route[Math.min(e.cp, route.length - 1)];
        stepVehicle(v, e.ai.update(v, { x: t[0], y: t[1] }, dt), dt, env);
        if (Math.hypot(v.x - t[0], v.y - t[1]) < 14) { e.cp++; e.ai.replan = 0; }
        if (e.cp >= route.length) rivalFinished = true;
      } else if (Math.hypot(v.vx, v.vy) > 0.05) {
        stepVehicle(v, { throttle: 0, handbrake: true }, dt, env);
      }
    }
    // ---- 车与车
    for (let i = 0; i < vehicles.length; i++) for (let j = i + 1; j < vehicles.length; j++) {
      const a = vehicles[i], b = vehicles[j];
      if (Math.abs(a.v.x - b.v.x) > 8 || Math.abs(a.v.y - b.v.y) > 8) continue;
      const imp = collideVehicles(a.v, b.v);
      if (imp > 3 && (a === player.car || b === player.car)) {
        const other = a === player.car ? b : a;
        audio.crash(imp);
        player.car.v.damage = Math.min(1, player.car.v.damage + imp * 0.01);
        if (other.kind === 'patrol') addStar(1, '撞了保安巡逻车');
        else if (other.kind === 'parked' && imp > 4) addStar(1, '撞了停着的车');
      }
    }
    // ---- 路人：车靠近时跳开
    for (const n of npcs) {
      if (n.seated) continue;
      if (n.dodge) {
        n.dodge.t -= dt; n.x += n.dodge.vx * dt; n.y += n.dodge.vy * dt;
        const p = { x: n.x, y: n.y }; collider.resolveCircle(p, 0.35); n.x = p.x; n.y = p.y; n.z = terrain.height(n.x, n.y);
        if (n.dodge.t <= 0) n.dodge = null;
      }
      for (const e of vehicles) {
        const v = e.v, sp = Math.hypot(v.vx, v.vy); if (sp < 2.5) continue;
        const dx = n.x - v.x, dy = n.y - v.y, d = Math.hypot(dx, dy);
        if (d > 7) continue;
        const ahead = (dx * v.vx + dy * v.vy) / sp;
        if (!n.dodge && ahead > -1) {
          const side = Math.sign(dx * -v.vy + dy * v.vx) || 1;
          n.dodge = { vx: (-v.vy / sp) * side * 7, vy: (v.vx / sp) * side * 7, t: 0.45 };
          n.heading = Math.atan2(n.dodge.vy, n.dodge.vx);
        }
        if (d < v.spec.wid / 2 + 0.45 && e === player.car) {
          v.vx *= 0.1; v.vy *= 0.1; addStar(1, '差点撞到同学'); audio.horn();
        }
      }
    }
    // ---- 星级与保安
    const pats = patrols();
    let seen = false, nearest = 1e9;
    for (const e of pats) {
      const d = Math.hypot(e.v.x - P.x, e.v.y - P.y);
      for (const c of bodyCircles(e.v)) nearest = Math.min(nearest, Math.hypot(c.x - P.x, c.y - P.y) - c.r);   // 到车身边缘的距离
      if (d < SEEN_DIST && collider.lineOfSight(e.v.x, e.v.y, P.x, P.y)) seen = true;
    }
    const pSpeed = player.car ? Math.abs(speedOf(player.car.v)) : player.w.speed;
    const offroad = !!player.car && (!!collider.onPitch(P.x, P.y) || (player.car.v.type !== 'scooter' && collider.onFootpath(P.x, P.y)));
    const atGate = world.gates.some((g) => Math.hypot(g[0] - P.x, g[1] - P.y) < 15);
    for (const e of wanted.update(dt, { seen, playerSpeed: pSpeed, nearestPatrol: nearest, driving: !!player.car, offroad, atGate })) {
      if (e.type === 'star') { hud.toast(`★ 保安注意到你了：${e.reason}`); audio.star(); }
      else if (e.type === 'busted') busted();
      else if (e.type === 'drop') hud.toast('保安跟丢了一点…');
      else if (e.type === 'cleared') hud.toast('甩掉保安了！');
    }
    spawnCool -= dt;
    if (wanted.stars > pats.length && spawnCool <= 0) { spawnPatrol(P.x, P.y); spawnCool = 2; }
    if (wanted.stars === 0) for (const e of pats) {
      const d = Math.hypot(e.v.x - P.x, e.v.y - P.y);
      if (d > 60 || !collider.lineOfSight(e.v.x, e.v.y, P.x, P.y)) removeVehicle(e);
    }
    // ---- 任务
    if (runner.active) {
      handleMissionEvents(runner.update(dt, {
        x: P.x, y: P.y, inVehicle: !!player.car, vehicleType: player.car?.v.type, damage: player.car?.v.damage || 0,
        photo, camYaw: rig.yaw, rivalFinished,
      }));
    } else if (photo) hud.toast('咔嚓！拍了一张校园照片', 1200);
    // 任务点
    let promptText = null;
    for (const mk of markers) {
      const vis = !runner.active && unlocked(mk.m);
      const p = world.places[mk.m.start.place].door;
      mk.b.visible = vis;
      if (!vis) continue;
      mk.b.position.copy(toV3(p[0], p[1], terrain.height(p[0], p[1]), tmp));
      const d = Math.hypot(P.x - p[0], P.y - p[1]);
      if (d < 5) {
        promptText = `${KEYS.start} 开始任务「${mk.m.title}」`;
        if (!mk.cool && (inp.act.has('start') || MOBILE)) { mk.cool = true; openDialog(mk.m); }
      } else if (d > 8) mk.cool = false;
    }
    if (!promptText && player.mode === 'foot') { const e = nearestVehicle(); if (e) promptText = `${KEYS.use} 上车（${e.v.spec.name}）`; }
    hud.prompt(promptText);
    // 目标光柱
    const tgt = runner.target();
    beacon.visible = !!tgt;
    if (tgt) { beacon.position.copy(toV3(tgt.x, tgt.y, terrain.height(tgt.x, tgt.y), tmp)); const s = tgt.photo ? 2.5 : Math.max(1, tgt.radius / 4.2); beacon.scale.set(s, 1, s); }
    // ---- 外观同步
    // 远处的车与路人不画（雾里也看不清），省 draw call
    const vr = MOBILE ? 140 : 200, nr = MOBILE ? 70 : 100;
    for (const e of vehicles) { e.vis.root.visible = e === player.car || Math.hypot(e.v.x - P.x, e.v.y - P.y) < vr; if (e.vis.root.visible) syncVehicle(e, dt); }
    for (const n of npcs) { n.vis.root.visible = !!n.seated || Math.hypot(n.x - P.x, n.y - P.y) < nr; if (n.vis.root.visible) syncNPC(n, dt); }
    // ---- 相机、界面、声音
    const tv = player.car ? player.car.v : player.w;
    rig.update(dt, { x: tv.x, y: tv.y, z: tv.z, heading: tv.heading, speed: player.car ? speedOf(tv) : player.w.speed, driving: !!player.car, vehicleLen: player.car ? tv.spec.len : 0 }, inp.look, env);
    hud.setStars(wanted.stars, seen);
    hud.setMoney(save.money);
    hud.setSpeed(player.car ? speedOf(player.car.v) * 3.6 : null);
    if (runner.active) { hud.setMission(runner.active.title, runner.text()); hud.setTimer(runner.active.timeLimit ? runner.timeLeft : null); }
    const ratio = player.car ? Math.min(1, Math.abs(speedOf(player.car.v)) / player.car.v.spec.maxSpeed) : 0;
    audio.engine(!!player.car, ratio, player.car && player.car.v.type !== 'car' && player.car.v.type !== 'patrol');
    audio.siren(wanted.stars > 0 && nearest < 200 ? Math.max(0.15, 1 - nearest / 200) : 0);
  }

  function drawMaps() {
    const P = playerPos(), marks = [];
    const tgt = runner.target(); if (tgt) marks.push({ x: tgt.x, y: tgt.y, kind: 'target' });
    for (const mk of markers) if (mk.b.visible) { const p = world.places[mk.m.start.place].door; marks.push({ x: p[0], y: p[1], kind: 'mission' }); }
    for (const e of vehicles) if (e.kind === 'patrol' && wanted.stars > 0) marks.push({ x: e.v.x, y: e.v.y, kind: 'patrol' }); else if (e.kind === 'rival') marks.push({ x: e.v.x, y: e.v.y, kind: 'rival' });
    hud.drawMaps({ x: P.x, y: P.y, yaw: rig.yaw, heading: P.heading, marks });
  }

  // 调试与自动化测试钩子
  window.__game = {
    ready: true, MOBILE,
    state: () => ({ state, mode: player.mode, x: playerPos().x, y: playerPos().y, z: playerPos().z, heading: playerPos().heading, stars: wanted.stars,
      patrols: patrols().length, mission: runner.active?.id || null, step: runner.step, money: save.money, done: [...save.done], fps: Math.round(fps),
      vehicle: player.car?.v.type || null, rivals: rivals().map((e) => [Math.round(e.v.x), Math.round(e.v.y), e.cp]), patrolPos: patrols().map((e) => [Math.round(e.v.x), Math.round(e.v.y), Math.round(speedOf(e.v))]), cp: runner.cp, speed: player.car ? speedOf(player.car.v) : player.w.speed, calls: renderer.info.render.calls, tris: renderer.info.render.triangles }),
    ...(DEBUG ? {
      teleport: (x, y, h = 0) => { const p = player.car ? player.car.v : player.w; p.x = x; p.y = y; p.heading = h; if (player.car) { p.vx = p.vy = 0; } rig.snap(h); },
      startMission: (id) => startMission(MISSIONS.find((m) => m.id === id), true),
      setStars: (n) => { wanted.add(n, '调试'); },
      target: () => runner.target(), places: world.places, buildings: world.buildings, car: () => player.car?.v, collider, trees: campus.trees,
      nearestVehicle: () => { const e = nearestVehicle(5); return e && { type: e.v.type, x: e.v.x, y: e.v.y }; },
    } : {}),
  };
  requestAnimationFrame(frame);
}

boot().catch((e) => { console.error(e); const l = document.querySelector('#loading'); if (l) l.textContent = '加载失败：' + e.message; });
