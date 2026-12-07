import test from 'node:test';
import assert from 'node:assert/strict';
import { world, terrain, collider, graph, env, insideAnyBuilding } from './helpers.mjs';
import { decodeHeights } from '../src/terrain.js';
import { createVehicle, stepVehicle, bodyCircles, speedOf, VEHICLES } from '../src/vehicle.js';
import { createWalker, stepWalker } from '../src/walker.js';
import { createWanted } from '../src/wanted.js';
import { createSave } from '../src/save.js';
import { createDriverAI } from '../src/ai.js';
import { pointInPoly } from '../src/geom.js';

test('地形：网格节点取值与数据一致，范围合理', () => {
  const H = decodeHeights(world.hm), { w, x0, y0, grid } = world.hm;
  for (const [i, j] of [[0, 0], [100, 120], [322, 266], [160, 133]])
    assert.ok(Math.abs(terrain.height(x0 + j * grid, y0 + i * grid) - H[i * w + j]) < 1e-4);
  const mid = terrain.height(x0 + 100.5 * grid, y0 + 50 * grid);
  assert.ok(Math.abs(mid - (H[50 * w + 100] + H[50 * w + 101]) / 2) < 1e-4);
  assert.ok(Math.min(...H) >= 0 && Math.max(...H) < 120);
  assert.ok(Number.isFinite(terrain.height(-5000, 9999)));   // 越界取边缘值
});

test('碰撞：楼内的圆被推出，视线被楼挡住，湖面判为水', () => {
  const b = world.buildings.find((b) => b.name === '百年纪念大楼');
  const p = world.places['百年纪念大楼'];
  const q = { x: p.x, y: p.y };
  assert.ok(pointInPoly(q.x, q.y, b.rings));
  collider.resolveCircle(q, 1);
  assert.ok(!pointInPoly(q.x, q.y, b.rings));
  // 从楼的一侧看另一侧
  const xs = b.rings[0].map((v) => v[0]), cy = p.y;
  assert.equal(collider.lineOfSight(Math.min(...xs) - 20, cy, Math.max(...xs) + 20, cy), false);
  assert.equal(collider.lineOfSight(-205, 290, -205, 291), true);
  const lake = world.places['情人湖'];
  assert.ok(collider.inWater(lake.x, lake.y));
  assert.ok(!collider.inWater(world.places['校门'].x, world.places['校门'].y));
});

function wallRun(target, from, frames = 1000) {
  const v = createVehicle('car', from[0], from[1], Math.atan2(target[1] - from[1], target[0] - from[0]));
  v.vx = Math.cos(v.heading) * VEHICLES.car.maxSpeed; v.vy = Math.sin(v.heading) * VEHICLES.car.maxSpeed;
  for (let f = 0; f < frames; f++) {
    stepVehicle(v, { throttle: 1, steer: 0 }, 1 / 60, env);
    for (const c of bodyCircles(v)) assert.ok(!insideAnyBuilding(c.x, c.y), `第 ${f} 帧车身进入楼内 (${c.x.toFixed(1)}, ${c.y.toFixed(1)})`);
  }
  return v;
}

test('车辆：全速撞楼 1000 帧不穿模', () => {
  const b = world.buildings.find((b) => b.name === '百年纪念大楼'), p = world.places['百年纪念大楼'];
  wallRun([p.x, p.y], [p.door[0], p.door[1]]);
});

test('车辆：斜撞楼角与贴墙不穿模', () => {
  for (const name of ['宪梓大楼', '田家炳图书馆', '南1', '东区食堂']) {
    const b = world.buildings.find((b) => b.name === name), corner = b.rings[0][0], p = world.places[name];
    const dx = corner[0] - p.x, dy = corner[1] - p.y, L = Math.hypot(dx, dy);
    const from = [corner[0] + (dx / L) * 25 + (dy / L) * 8, corner[1] + (dy / L) * 25 - (dx / L) * 8];
    if (insideAnyBuilding(...from)) continue;
    wallRun(corner, from, 600);
  }
});

test('车辆：长帧被截断，不会瞬移', () => {
  const g = world.places['校门'];
  const v = createVehicle('car', g.x, g.y, 0); v.vx = 20;
  stepVehicle(v, { throttle: 1 }, 1.0, env);
  assert.ok(Math.hypot(v.x - g.x, v.y - g.y) < 20 * 0.05 + 0.5);
});

test('车辆：开向地图边缘会被挡住，开进湖里有落水事件', () => {
  const v = createVehicle('car', world.hm.x0 + 40, -300, Math.PI); v.vx = -25;
  for (let f = 0; f < 300; f++) stepVehicle(v, { throttle: 1 }, 1 / 60, env);
  assert.ok(terrain.inBounds(v.x, v.y, 11));
  const lake = world.places['情人湖'];
  const c = createVehicle('scooter', lake.x, lake.y, 0);
  const ev = stepVehicle(c, {}, 1 / 60, env);
  assert.ok(ev.some((e) => e.type === 'water'));
});

test('车辆：加速、限速、转向方向', () => {
  const g = world.places['校门'];
  const v = createVehicle('scooter', g.x, g.y, 0);
  for (let f = 0; f < 600; f++) stepVehicle(v, { throttle: 1, steer: 0.3 }, 1 / 60, env);
  assert.ok(speedOf(v) <= VEHICLES.scooter.maxSpeed + 0.5);
  const w = createVehicle('car', 0, 0, 0); w.vx = 10;
  const h0 = w.heading; const fake = { terrain: { height: () => 0, inBounds: () => true, bounds: terrain.bounds }, collider: { resolveCircle: () => ({ hit: false }), inWater: () => false } };
  for (let f = 0; f < 30; f++) stepVehicle(w, { throttle: 0.5, steer: 1 }, 1 / 60, fake);
  assert.ok(w.heading > h0, '正 steer 应左转（逆时针）');
});

test('步行：不能走进楼和水里', () => {
  const p = world.places['百年纪念大楼'], lake = world.places['情人湖'];
  const w = createWalker(p.door[0], p.door[1]);
  for (let f = 0; f < 600; f++) stepWalker(w, { mx: 0, my: 1, run: true }, Math.atan2(p.y - p.door[1], p.x - p.door[0]), 1 / 60, env);
  assert.ok(!insideAnyBuilding(w.x, w.y));
  assert.ok(!collider.inWater(w.x, w.y) || !collider.inWater(lake.x, lake.y));
});

test('路网：从校门出发能开到每个任务地点', () => {
  const from = graph.nearest(world.places['校门'].door[0], world.places['校门'].door[1]);
  for (const name of ['中2', '东区食堂', '南1', '南5', '南8', '南3', '李小平教育大楼', '宪梓体育馆']) {
    const d = world.places[name].door, to = graph.nearest(d[0], d[1]);
    assert.ok(graph.path(from, to), `到不了 ${name}`);
    assert.ok(Math.hypot(graph.nodes[to][0] - d[0], graph.nodes[to][1] - d[1]) < 20, `${name} 离路网太远`);
  }
});

test('星级：加星封顶、被抓、甩脱、违规', () => {
  const w = createWanted();
  w.add(2, 'a'); w.add(2, 'b'); assert.equal(w.stars, 3);
  assert.equal(w.add(1, 'b'), false, '同一原因 5 秒内不重复加星');
  let ev = [];
  for (let t = 0; t < 2.4; t += 0.1) ev = w.update(0.1, { seen: true, playerSpeed: 0, nearestPatrol: 3 });
  assert.equal(w.stars, 3);
  for (let t = 0; t < 0.3; t += 0.1) ev = ev.concat(w.update(0.1, { seen: true, playerSpeed: 0, nearestPatrol: 3 }));
  assert.ok(ev.some((e) => e.type === 'busted')); assert.equal(w.stars, 0);
  const u = createWanted(); u.add(2, 'x'); const all = [];
  for (let t = 0; t < 21.9; t += 0.05) all.push(...u.update(0.05, { seen: false, playerSpeed: 10, nearestPatrol: 200 }));
  assert.equal(u.stars, 2, '加星后 12 秒宽限期内保安知道你在哪，不会降星');
  for (let t = 0; t < 10.2; t += 0.05) all.push(...u.update(0.05, { seen: false, playerSpeed: 10, nearestPatrol: 200 }));
  for (let t = 0; t < 10.2; t += 0.05) all.push(...u.update(0.05, { seen: false, playerSpeed: 10, nearestPatrol: 200 }));
  assert.deepEqual(all.map((e) => e.type), ['drop', 'cleared']); assert.equal(u.stars, 0);
  const o = createWanted(); let got = [];
  for (let t = 0; t < 3.05; t += 0.05) got.push(...o.update(0.05, { driving: true, offroad: true, playerSpeed: 5, nearestPatrol: 999, seen: true }));
  assert.equal(o.stars, 1); assert.equal(got[0].type, 'star');
  const g = createWanted(); g.update(0.016, { driving: true, atGate: true, playerSpeed: 31 / 3.6, nearestPatrol: 999, seen: true });
  assert.equal(g.stars, 1);
  const g2 = createWanted(); g2.update(0.016, { driving: true, atGate: true, playerSpeed: 29 / 3.6, nearestPatrol: 999, seen: true });
  assert.equal(g2.stars, 0);
});

test('存档：localStorage 抛错时退回内存', () => {
  const bad = { setItem() { throw new Error('denied'); }, getItem() { throw new Error('denied'); }, removeItem() {} };
  const s = createSave(bad);
  assert.equal(s.persistent, false);
  const d = s.load(); d.money = 50; s.save(d);
  assert.equal(s.load().money, 50);
  const mem = new Map(), ok = { setItem: (k, v) => mem.set(k, v), getItem: (k) => mem.get(k) ?? null, removeItem: (k) => mem.delete(k) };
  const s2 = createSave(ok); const d2 = s2.load(); d2.done.push('m1'); s2.save(d2);
  assert.deepEqual(createSave(ok).load().done, ['m1']);
});

test('AI：巡逻车能沿路网从校门开到东区食堂', () => {
  const g = world.places['校门'], dst = world.places['东区食堂'].door;
  const v = createVehicle('patrol', g.door[0], g.door[1], 0), ai = createDriverAI(graph, collider);
  let t = 0;
  for (; t < 150; t += 1 / 30) {
    stepVehicle(v, ai.update(v, { x: dst[0], y: dst[1] }, 1 / 30), 1 / 30, env);
    if (Math.hypot(v.x - dst[0], v.y - dst[1]) < 12) break;
  }
  assert.ok(t < 150, `150 秒内没开到，停在 (${v.x.toFixed(0)}, ${v.y.toFixed(0)})`);
});

test('路网：reach 返回的距离不超过上限且与 A* 一致', () => {
  const a = graph.nearest(138, 161), R = graph.reach(a, 280);
  assert.ok(R.size > 5);
  for (const [n, d] of [...R].slice(0, 30)) {
    assert.ok(d <= 280);
    const p = graph.path(a, n); let L = 0;
    for (let i = 1; i < p.length; i++) L += Math.hypot(graph.nodes[p[i]][0] - graph.nodes[p[i - 1]][0], graph.nodes[p[i]][1] - graph.nodes[p[i - 1]][1]);
    assert.ok(Math.abs(L - d) < 1, `节点 ${n}：A* ${L.toFixed(1)} vs reach ${d.toFixed(1)}`);
  }
});
