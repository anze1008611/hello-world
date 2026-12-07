// AI 驾驶（巡逻车 / 竞速对手）：路网 A* + 纯追踪；近距离且可见时直接冲向目标；卡住时倒车。
import { angDiff, clamp } from './geom.js';
import { speedOf } from './vehicle.js';

export function createDriverAI(graph, collider, opts = {}) {
  const ai = { pts: [], idx: 0, replan: 0, stuck: 0, reverse: 0, maxSpeed: opts.maxSpeed || 99, lastTarget: null };
  ai.update = (v, target, dt) => {
    ai.replan -= dt;
    const direct = Math.hypot(target.x - v.x, target.y - v.y) < (opts.directRange ?? 45) && collider.lineOfSight(v.x, v.y, target.x, target.y);
    if (!direct && (ai.replan <= 0 || !ai.pts.length)) {
      ai.replan = opts.replanEvery || 1.5;
      const p = graph.path(graph.nearest(v.x, v.y), graph.nearest(target.x, target.y));
      ai.pts = p ? p.map((n) => graph.nodes[n]) : []; ai.pts.push([target.x, target.y]); ai.idx = 0;
      // 新路径从离车最近的点接上，避免掉头回到身后的节点
      let bd = Infinity;
      for (let k = 0; k < Math.min(ai.pts.length, 6); k++) { const d = Math.hypot(ai.pts[k][0] - v.x, ai.pts[k][1] - v.y); if (d < bd) { bd = d; ai.idx = k; } }
    }
    let aim;
    if (direct) aim = [target.x, target.y];
    else {
      // 跳过已经接近的点；向前找 9 m 外的追踪点
      const c = Math.cos(v.heading), s = Math.sin(v.heading);
      while (ai.idx < ai.pts.length - 1) {
        const dx = ai.pts[ai.idx][0] - v.x, dy = ai.pts[ai.idx][1] - v.y;
        const nx = ai.pts[ai.idx + 1][0] - ai.pts[ai.idx][0], ny = ai.pts[ai.idx + 1][1] - ai.pts[ai.idx][1];
        // 已经接近，或已越过该点（车在该点之后的路段方向上）
        if (Math.hypot(dx, dy) < 9 || dx * nx + dy * ny < 0) ai.idx++; else break;
      }
      aim = ai.pts[ai.idx] || [target.x, target.y];
    }
    const want = Math.atan2(aim[1] - v.y, aim[0] - v.x), err = angDiff(want, v.heading);
    const sp = speedOf(v);
    // 卡住检测
    if (ai.reverse > 0) {
      ai.reverse -= dt;
      return { throttle: -1, steer: ai.revSteer, handbrake: false };
    }
    if (Math.abs(sp) < 0.6) ai.stuck += dt; else ai.stuck = 0;
    // 卡住：随机时长、随机方向倒车，避免两辆 AI 车同步顶牛
    if (ai.stuck > 1.2 + Math.random() * 0.6) {
      ai.stuck = 0; ai.reverse = 0.7 + Math.random() * 1.0; ai.replan = 0;
      ai.revSteer = Math.random() < 0.7 ? -(Math.sign(err) || 1) : (Math.sign(err) || 1);
    }
    const sharp = Math.abs(err) > 1.2;
    let lim = Math.min(ai.maxSpeed, sharp ? 6 : Math.abs(err) > 0.5 ? 11 : 99);
    if (direct && opts.arrive) {
      // 靠近目标时减速，停在身旁（不然会绕着目标打转）
      const d = Math.hypot(target.x - v.x, target.y - v.y) - v.spec.len / 2;
      lim = Math.min(lim, Math.max(0, (d - 1.5) * 1.1));
      if (d < 2.5) return { throttle: sp > 0.3 ? -1 : sp < -0.3 ? 1 : 0, steer: 0, handbrake: true };
    }
    return { throttle: sp > lim + 0.3 ? -0.8 : lim < 0.3 ? 0 : 1, steer: clamp(err * 2.2, -1, 1), handbrake: false };
  };
  return ai;
}
