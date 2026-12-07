// 街机式车辆：自行车模型 + 侧向抓地/漂移；车身用沿纵轴排列的圆近似，与静态障碍求解后按法向反弹。
import { clamp } from './geom.js';

export const VEHICLES = {
  scooter: { name: '小电驴', len: 1.8, wid: 0.7, maxSpeed: 13, accel: 5.5, brake: 12, reverse: 3, steerMax: 0.75, wheelbase: 1.25, grip: 9, drag: 0.06, restitution: 0.25, seats: 1 },
  car:     { name: '小轿车', len: 4.5, wid: 1.8, maxSpeed: 26, accel: 7.5, brake: 16, reverse: 7, steerMax: 0.6, wheelbase: 2.7, grip: 7, drag: 0.05, restitution: 0.2, seats: 4 },
  shuttle: { name: '校园观光车', len: 4.8, wid: 1.6, maxSpeed: 11, accel: 3.6, brake: 9, reverse: 3, steerMax: 0.55, wheelbase: 3.2, grip: 8, drag: 0.06, restitution: 0.2, seats: 8 },
  patrol:  { name: '保安巡逻车', len: 4.6, wid: 1.8, maxSpeed: 24, accel: 8, brake: 16, reverse: 7, steerMax: 0.6, wheelbase: 2.7, grip: 7.5, drag: 0.05, restitution: 0.2, seats: 4 },
};
export const MAX_DT = 0.05;      // 切后台等造成的长帧被截断
const SUB = 1 / 120;

export function createVehicle(type, x, y, heading = 0) {
  const spec = VEHICLES[type];
  if (!spec) throw new Error('未知车型 ' + type);
  return { type, spec, x, y, z: 0, heading, vx: 0, vy: 0, yawRate: 0, pitch: 0, roll: 0, damage: 0, steer: 0, driver: null };
}

export const speedOf = (v) => v.vx * Math.cos(v.heading) + v.vy * Math.sin(v.heading);   // 前向速度（m/s，带符号）

export function bodyCircles(v) {
  const { len, wid } = v.spec, r = wid / 2, n = Math.max(1, Math.round((len - wid) / wid) + 1);
  const out = [];
  for (let k = 0; k < n; k++) {
    const off = n === 1 ? 0 : -len / 2 + r + ((len - 2 * r) * k) / (n - 1);
    out.push({ x: v.x + Math.cos(v.heading) * off, y: v.y + Math.sin(v.heading) * off, r });
  }
  return out;
}

// input: {throttle -1..1, steer -1..1（正 = 左转）, handbrake bool}
// env: {collider, terrain}
export function stepVehicle(v, input, dt, env) {
  const events = [];
  dt = Math.min(Math.max(dt, 0), MAX_DT);
  let t = dt;
  while (t > 1e-6) { const h = Math.min(SUB, t); subStep(v, input, h, env, events); t -= h; }
  // 姿态：四轮采样地形
  const { terrain } = env, c = Math.cos(v.heading), s = Math.sin(v.heading), hl = v.spec.len / 2 - 0.3, hw = v.spec.wid / 2;
  const zf = terrain.height(v.x + c * hl, v.y + s * hl), zb = terrain.height(v.x - c * hl, v.y - s * hl);
  const zl = terrain.height(v.x - s * hw, v.y + c * hw), zr = terrain.height(v.x + s * hw, v.y - c * hw);
  v.z = (zf + zb + zl + zr) / 4;
  v.pitch = Math.atan2(zf - zb, 2 * hl);
  v.roll = Math.atan2(zl - zr, 2 * hw);
  if (env.collider.inWater(v.x, v.y)) events.push({ type: 'water' });
  return events;
}

function subStep(v, input, dt, env, events) {
  const sp = v.spec, c = Math.cos(v.heading), s = Math.sin(v.heading);
  let vf = v.vx * c + v.vy * s, vr = v.vx * s - v.vy * c;
  const thr = clamp(input.throttle || 0, -1, 1);
  if (thr > 0) {
    if (vf < -0.3) vf = Math.min(0, vf + sp.brake * thr * dt);
    else vf += sp.accel * thr * dt * Math.max(0, 1 - (Math.max(0, vf) / sp.maxSpeed) ** 2);
  } else if (thr < 0) {
    if (vf > 0.3) vf = Math.max(0, vf + sp.brake * thr * dt);
    else vf = Math.max(-sp.reverse, vf + sp.accel * 0.6 * thr * dt);
  } else {
    vf -= Math.sign(vf) * Math.min(Math.abs(vf), 1.2 * dt);       // 松油门滑行减速
  }
  if (input.handbrake) vf -= Math.sign(vf) * Math.min(Math.abs(vf), sp.brake * 0.45 * dt);
  vf -= vf * sp.drag * dt;
  // 坡度
  const { terrain } = env, ahead = terrain.height(v.x + c, v.y + s) - terrain.height(v.x - c, v.y - s);
  vf -= 9.8 * (ahead / 2) * 0.6 * dt;
  // 转向：高速时转角收小
  const target = clamp(input.steer || 0, -1, 1) * sp.steerMax / (1 + Math.abs(vf) / 14);
  v.steer += (target - v.steer) * Math.min(1, dt * 10);
  v.yawRate = (vf / sp.wheelbase) * Math.tan(v.steer) * (input.handbrake ? 1.35 : 1);
  v.heading += v.yawRate * dt;
  vr *= Math.exp(-(input.handbrake ? sp.grip * 0.15 : sp.grip) * dt);
  const c2 = Math.cos(v.heading), s2 = Math.sin(v.heading);
  v.vx = c2 * vf + s2 * vr; v.vy = s2 * vf - c2 * vr;
  v.x += v.vx * dt; v.y += v.vy * dt;
  // 地图边界视作墙
  const b = terrain.bounds, m = 12;
  if (!terrain.inBounds(v.x, v.y, m)) {
    const nx = v.x < b.x0 + m ? 1 : v.x > b.x1 - m ? -1 : 0, ny = v.y < b.y0 + m ? 1 : v.y > b.y1 - m ? -1 : 0;
    v.x = clamp(v.x, b.x0 + m, b.x1 - m); v.y = clamp(v.y, b.y0 + m, b.y1 - m);
    collide(v, nx, ny, 'edge', events);
  }
  // 车身与楼宇、树
  for (let pass = 0; pass < 2; pass++) {
    let hitAny = false;
    for (const circ of bodyCircles(v)) {
      const p = { x: circ.x, y: circ.y };
      const h = env.collider.resolveCircle(p, circ.r);
      if (!h.hit) continue;
      hitAny = true;
      v.x += p.x - circ.x; v.y += p.y - circ.y;
      collide(v, h.nx, h.ny, h.kind, events);
    }
    if (!hitAny) break;
  }
}

function collide(v, nx, ny, kind, events) {
  const L = Math.hypot(nx, ny); if (!L) return; nx /= L; ny /= L;
  const vn = v.vx * nx + v.vy * ny;
  if (vn >= 0) return;
  const e = v.spec.restitution;
  v.vx -= (1 + e) * vn * nx; v.vy -= (1 + e) * vn * ny;
  v.vx *= 0.85; v.vy *= 0.85;
  const impact = -vn;
  if (impact > 2.5) {
    v.damage = Math.min(1, v.damage + (impact - 2.5) * 0.012);
    events.push({ type: 'crash', impact, kind });
  }
}

// 两车之间（圆近似）的推开与动量交换；返回撞击速度（m/s）
export function collideVehicles(a, b) {
  let best = 0;
  for (const ca of bodyCircles(a)) for (const cb of bodyCircles(b)) {
    const dx = ca.x - cb.x, dy = ca.y - cb.y, d = Math.hypot(dx, dy), min = ca.r + cb.r;
    if (d >= min || d < 1e-6) continue;
    const nx = dx / d, ny = dy / d, push = (min - d) / 2;
    a.x += nx * push; a.y += ny * push; b.x -= nx * push; b.y -= ny * push;
    const rel = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny;
    if (rel < 0) {
      const j = -rel * 0.6;
      a.vx += nx * j; a.vy += ny * j; b.vx -= nx * j; b.vy -= ny * j;
      best = Math.max(best, -rel);
    }
  }
  return best;
}
