// 任务：数据驱动的步骤序列。地点名称对应 world.places（真实楼名）；目标点取楼前车行道上的“门口点”。
import { angDiff } from './geom.js';

export const MISSIONS = [
  { id: 'm1', title: '报到第一天', reward: 200, start: { place: '校门', spawn: 'car', spawnAt: '中2' },
    intro: '欢迎来到嘉应学院！先步行去中区宿舍放行李，再开车去东区食堂吃第一顿饭。',
    steps: [
      { type: 'goto', place: '中2', mode: 'foot', radius: 10, text: '步行到中区宿舍「中2」' },
      { type: 'enter', text: '找一辆车或小电驴，靠近后按 F（手机点「上车」）' },
      { type: 'goto', place: '东区食堂', mode: 'vehicle', radius: 12, text: '开车去「东区食堂」' },
    ] },
  { id: 'm2', title: '外卖速递', reward: 350, timeLimit: 260, start: { place: '东区食堂', spawn: 'scooter' },
    intro: '饭点到了，东区食堂接了三单外卖：南1、南5、南8。限时送达！',
    steps: [
      { type: 'goto', place: '东区食堂', mode: 'any', radius: 12, text: '在「东区食堂」取餐' },
      { type: 'goto', place: '南1', mode: 'any', radius: 12, text: '送到「南1」' },
      { type: 'goto', place: '南5', mode: 'any', radius: 12, text: '送到「南5」' },
      { type: 'goto', place: '南8', mode: 'any', radius: 12, text: '送到「南8」' },
    ] },
  { id: 'm3', title: '赶早八', reward: 300, timeLimit: 230, start: { place: '南3', spawn: 'scooter' },
    intro: '闹钟没响！第一节课在李小平教育大楼，只剩不到四分钟。骑小电驴可以抄步行道近路！',
    steps: [{ type: 'goto', place: '李小平教育大楼', mode: 'any', radius: 14, text: '赶到「李小平教育大楼」' }] },
  { id: 'm4', title: '地标打卡', reward: 400, start: { place: '校门', spawn: 'scooter' },
    intro: '校报约稿：拍下校园五大地标。走到附近、镜头对准地标，按 C（手机点「拍照」）。',
    steps: ['钟楼', '田家炳图书馆', '情人湖', '宪梓体育馆', '宪梓艺术宫'].map((p) =>
      ({ type: 'photo', place: p, range: 75, text: `给「${p}」拍照` })) },
  { id: 'm5', title: '环校竞速', reward: 500, start: { place: '校门', spawn: 'car' },
    intro: '车协的环校赛：依次通过检查点，比两位对手先到终点。',
    steps: [{ type: 'race', route: ['中2', '东区食堂', '李小平教育大楼', '宪梓体育馆', '校门'], radius: 14, rivals: 2, text: '通过检查点' }] },
  { id: 'm6', title: '迎新接站', reward: 600, damageLimit: 0.5, start: { place: '田家炳图书馆', spawn: 'shuttle' },
    intro: '新生到了！开校园观光车去校门口接三位新生，把他们送到南区宿舍「南3」。车损不能超过一半。',
    steps: [
      { type: 'enter', vehicle: 'shuttle', text: '坐上「校园观光车」' },
      { type: 'goto', place: '校门', mode: 'vehicle', radius: 14, npc: 3, text: '去「校门」接三位新生' },
      { type: 'goto', place: '南3', mode: 'vehicle', radius: 14, text: '把新生送到「南3」' },
    ] },
];

export function createMissionRunner(world, defs = MISSIONS) {
  const R = { active: null, step: 0, timeLeft: 0, cp: 0, elapsed: 0 };
  const place = (name) => { const p = world.places[name]; if (!p) throw new Error('没有地点 ' + name); return p; };
  R.def = (id) => defs.find((m) => m.id === id);
  R.start = (id) => {
    const m = R.def(id); R.active = m; R.step = 0; R.cp = 0; R.elapsed = 0; R.timeLeft = m.timeLimit || 0;
    return { type: 'start', text: m.intro, mission: m };
  };
  R.cancel = () => { R.active = null; };
  R.fail = (reason) => { if (!R.active) return []; const m = R.active; R.active = null; return [{ type: 'fail', text: reason, mission: m }]; };
  R.current = () => (R.active ? R.active.steps[R.step] : null);
  // 当前目标：{x, y, radius, label}
  R.target = () => {
    const s = R.current(); if (!s) return null;
    if (s.type === 'goto') { const p = place(s.place); return { x: p.door[0], y: p.door[1], radius: s.radius, label: s.place }; }
    if (s.type === 'photo') { const p = place(s.place); return { x: p.x, y: p.y, radius: s.range, label: s.place, photo: true }; }
    if (s.type === 'race') { const n = s.route[R.cp], p = place(n); return { x: p.door[0], y: p.door[1], radius: s.radius, label: `检查点 ${R.cp + 1}/${s.route.length}` }; }
    return null;
  };
  R.text = () => { const s = R.current(); if (!s) return ''; return s.type === 'race' ? `${s.text}（${R.cp + 1}/${s.route.length}）` : s.text; };
  R.racePoints = () => { const s = R.current(); return s && s.type === 'race' ? s.route.map((n) => place(n).door) : []; };

  // st: {x, y, inVehicle, vehicleType, damage, photo, camYaw, rivalFinished}
  R.update = (dt, st) => {
    const m = R.active; if (!m) return [];
    R.elapsed += dt;
    if (m.timeLimit) { R.timeLeft -= dt; if (R.timeLeft <= 0) return R.fail('时间到了！'); }
    if (m.damageLimit && st.inVehicle && st.damage > m.damageLimit) return R.fail('车损太严重了，新生被吓坏了。');
    const s = m.steps[R.step], t = R.target();
    let done = false;
    if (s.type === 'goto') {
      const modeOk = s.mode === 'any' || (s.mode === 'foot' ? !st.inVehicle : st.inVehicle);
      done = modeOk && Math.hypot(st.x - t.x, st.y - t.y) < t.radius;
    } else if (s.type === 'enter') {
      done = st.inVehicle && (!s.vehicle || st.vehicleType === s.vehicle);
    } else if (s.type === 'photo') {
      if (st.photo) {
        const d = Math.hypot(st.x - t.x, st.y - t.y), facing = Math.abs(angDiff(Math.atan2(t.y - st.y, t.x - st.x), st.camYaw));
        done = d < t.radius && facing < 0.6;
        if (!done) return [{ type: 'hint', text: d >= t.radius ? `离「${s.place}」太远了` : `镜头没对准「${s.place}」` }];
      }
    } else if (s.type === 'race') {
      if (st.rivalFinished) return R.fail('对手先到终点了！');
      if (st.inVehicle && Math.hypot(st.x - t.x, st.y - t.y) < t.radius) {
        R.cp++;
        if (R.cp >= s.route.length) done = true;
        else return [{ type: 'checkpoint', text: `检查点 ${R.cp}/${s.route.length}` }];
      }
    }
    if (!done) return [];
    R.step++;
    if (R.step >= m.steps.length) { R.active = null; return [{ type: 'done', mission: m, reward: m.reward, time: R.elapsed }]; }
    return [{ type: 'step', text: R.text(), prev: s }];
  };
  return R;
}
