// 第三人称相机：拖动可转视角；驾驶时松手 1.5 s 后自动回到车后；被楼挡住时拉近。
import { angDiff, clamp } from './geom.js';

export function createCameraRig(camera) {
  const rig = { yaw: 0, pitch: 0.32, dist: 7, idle: 99, cx: 0, cy: 0, cz: 10, curDist: 7 };
  rig.snap = (yaw) => { rig.yaw = yaw; rig.idle = 99; };
  // t: {x, y, z, heading, speed, driving, vehicleLen}
  rig.update = (dt, t, look, env) => {
    if (look.dx || look.dy) { rig.yaw -= look.dx * 0.006; rig.pitch = clamp(rig.pitch + look.dy * 0.004, -0.05, 1.25); rig.idle = 0; }
    else rig.idle += dt;
    if (look.zoom) rig.dist = clamp(rig.dist * (1 + look.zoom * 0.001), 3.5, 22);
    const want = t.driving ? Math.max(rig.dist, 5 + t.vehicleLen) : rig.dist;
    if (t.driving && rig.idle > 1.5 && Math.abs(t.speed) > 1.5) {
      const target = t.speed < -1 ? t.heading : t.heading;
      rig.yaw += angDiff(target, rig.yaw) * Math.min(1, dt * 2.5);
      rig.pitch += (0.28 - rig.pitch) * Math.min(1, dt * 1.5);
    }
    // 遮挡：沿水平方向检测楼宇
    const ch = Math.cos(rig.pitch), dx = -Math.cos(rig.yaw) * ch, dy = -Math.sin(rig.yaw) * ch;
    const f = env.collider.rayFraction(t.x, t.y, t.x + dx * (want + 0.6), t.y + dy * (want + 0.6));
    const d = f < 1 ? Math.max(1.6, (want + 0.6) * f - 0.6) : want;
    rig.curDist += (d - rig.curDist) * Math.min(1, dt * (d < rig.curDist ? 14 : 3));
    const D = rig.curDist;
    rig.cx = t.x + dx * D; rig.cy = t.y + dy * D;
    const head = t.z + (t.driving ? 1.7 : 1.55);
    rig.cz = Math.max(head + Math.sin(rig.pitch) * D, env.terrain.height(rig.cx, rig.cy) + 0.7);
    camera.position.set(rig.cx, rig.cz, -rig.cy);
    camera.lookAt(t.x, head + 0.2, -t.y);
    return rig;
  };
  return rig;
}
