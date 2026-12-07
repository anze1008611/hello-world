// 步行角色：圆形碰撞，水体与地图边界不可进入。
import { clamp } from './geom.js';
export const WALK = 2.4, RUN = 6.2, RADIUS = 0.35;

export function createWalker(x, y, heading = 0) { return { x, y, z: 0, heading, speed: 0, phase: 0 }; }

// input: {mx, my}（-1..1，相对镜头：my>0 向前），run；camYaw：镜头朝向（世界角，0 = 东）
export function stepWalker(w, input, camYaw, dt, env) {
  dt = Math.min(Math.max(dt, 0), 0.05);
  const mx = clamp(input.mx || 0, -1, 1), my = clamp(input.my || 0, -1, 1), mag = Math.min(1, Math.hypot(mx, my));
  const target = mag * (input.run ? RUN : WALK);
  w.speed += (target - w.speed) * Math.min(1, dt * 10);
  if (mag > 0.05) {
    const dir = camYaw + Math.atan2(-mx, my);            // my 前、mx 右
    let d = dir - w.heading; while (d > Math.PI) d -= 2 * Math.PI; while (d < -Math.PI) d += 2 * Math.PI;
    w.heading += d * Math.min(1, dt * 12);
    const nx = w.x + Math.cos(dir) * w.speed * dt, ny = w.y + Math.sin(dir) * w.speed * dt;
    if (!env.collider.inWater(nx, ny) && env.terrain.inBounds(nx, ny, 12)) { w.x = nx; w.y = ny; }
  }
  const p = { x: w.x, y: w.y };
  env.collider.resolveCircle(p, RADIUS); w.x = p.x; w.y = p.y;
  w.z = env.terrain.height(w.x, w.y);
  w.phase += w.speed * dt * 2.2;
}
