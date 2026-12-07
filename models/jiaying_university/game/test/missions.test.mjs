import test from 'node:test';
import assert from 'node:assert/strict';
import { world, graph, collider, env } from './helpers.mjs';
import { MISSIONS, createMissionRunner } from '../src/missions.js';
import { createVehicle, stepVehicle } from '../src/vehicle.js';
import { createDriverAI } from '../src/ai.js';

const base = { inVehicle: false, vehicleType: null, damage: 0, photo: false, camYaw: 0, rivalFinished: false };

// 按任务要求“瞬移”到每个目标，验证状态机能走完
function playThrough(r, id) {
  const events = [r.start(id)];
  for (let guard = 0; guard < 50 && r.active; guard++) {
    const s = r.current(), t = r.target();
    const st = { ...base };
    if (s.type === 'enter') Object.assign(st, { inVehicle: true, vehicleType: s.vehicle || 'car' });
    else if (s.type === 'goto') Object.assign(st, { x: t.x, y: t.y, inVehicle: s.mode !== 'foot', vehicleType: 'shuttle' });
    else if (s.type === 'photo') Object.assign(st, { x: t.x - 30, y: t.y, photo: true, camYaw: 0 });
    else if (s.type === 'race') Object.assign(st, { x: t.x, y: t.y, inVehicle: true, vehicleType: 'car' });
    events.push(...r.update(0.1, st));
  }
  return events;
}

test('六个任务的状态机都能走完', () => {
  const r = createMissionRunner(world);
  for (const m of MISSIONS) {
    const ev = playThrough(r, m.id);
    const done = ev.find((e) => e.type === 'done');
    assert.ok(done, `${m.title} 没有完成`); assert.equal(done.reward, m.reward);
  }
});

test('拍照：太远或没对准时不算', () => {
  const r = createMissionRunner(world); r.start('m4');
  const t = r.target();
  assert.equal(r.update(0.1, { ...base, x: t.x - 200, y: t.y, photo: true })[0].type, 'hint');
  assert.equal(r.update(0.1, { ...base, x: t.x - 30, y: t.y, photo: true, camYaw: Math.PI })[0].type, 'hint');
  assert.equal(r.update(0.1, { ...base, x: t.x - 30, y: t.y, photo: true, camYaw: 0.2 })[0].type, 'step');
});

test('步行步骤开着车不算到达', () => {
  const r = createMissionRunner(world); r.start('m1');
  const t = r.target();
  assert.deepEqual(r.update(0.1, { ...base, x: t.x, y: t.y, inVehicle: true }), []);
  assert.equal(r.update(0.1, { ...base, x: t.x, y: t.y })[0].type, 'step');
});

test('超时、车损、对手先到、被抓都判失败，之后可以重开', () => {
  const r = createMissionRunner(world);
  r.start('m3');
  let ev = []; for (let t = 0; t < 300 && r.active; t += 1) ev = r.update(1, { ...base, x: 0, y: 0 });
  assert.equal(ev[0].type, 'fail'); assert.equal(r.active, null);
  r.start('m6'); r.update(0.1, { ...base, inVehicle: true, vehicleType: 'shuttle' });
  assert.equal(r.update(0.1, { ...base, x: 0, y: 0, inVehicle: true, vehicleType: 'shuttle', damage: 0.6 })[0].type, 'fail');
  r.start('m5'); assert.equal(r.update(0.1, { ...base, x: 0, y: 0, rivalFinished: true })[0].type, 'fail');
  r.start('m2'); assert.equal(r.fail('被保安请去喝茶')[0].type, 'fail'); assert.equal(r.active, null);
  assert.ok(playThrough(r, 'm2').some((e) => e.type === 'done'));
});

// 让 AI 驾驶小电驴按任务路线跑一遍：限时要留出余量（玩家比 AI 慢 30% 也能完成）
function aiTime(type, names, start) {
  let p = world.places[start].door;
  const v = createVehicle(type, p[0], p[1], 0), ai = createDriverAI(graph, collider);
  let t = 0;
  for (const n of names) {
    const d = world.places[n].door;
    for (; t < 600; t += 1 / 30) {
      stepVehicle(v, ai.update(v, { x: d[0], y: d[1] }, 1 / 30), 1 / 30, env);
      if (Math.hypot(v.x - d[0], v.y - d[1]) < 12) break;
    }
  }
  return t;
}

test('限时任务留有余量', () => {
  const m2 = MISSIONS.find((m) => m.id === 'm2'), m3 = MISSIONS.find((m) => m.id === 'm3');
  const t2 = aiTime('scooter', ['南1', '南5', '南8'], '东区食堂');
  const t3 = aiTime('scooter', ['李小平教育大楼'], '南3');
  console.log(`AI 用时：外卖 ${t2.toFixed(0)} s（限时 ${m2.timeLimit}），早八 ${t3.toFixed(0)} s（限时 ${m3.timeLimit}）`);
  assert.ok(t2 * 1.3 < m2.timeLimit && t2 * 2.2 > m2.timeLimit, '外卖限时不合适');
  assert.ok(t3 * 1.3 < m3.timeLimit && t3 * 2.2 > m3.timeLimit, '早八限时不合适');
});
