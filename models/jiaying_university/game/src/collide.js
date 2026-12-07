// 静态碰撞：楼宇轮廓边 + 圆形障碍（树干等），均匀网格空间哈希。另提供水体、运动场、步行道判定与视线检测。
import { pointInPoly, closestOnSeg, segsIntersect, bbox } from './geom.js';

const CELL = 10;
const key = (i, j) => i * 100003 + j;

export function createCollider(world, circles = []) {
  const segs = [];      // [ax, ay, bx, by, buildingIndex]
  const cells = new Map();
  const add = (i, j, item) => { const k = key(i, j); let c = cells.get(k); if (!c) cells.set(k, c = { s: [], c: [], b: [] }); c[item[0]].push(item[1]); };
  world.buildings.forEach((b, bi) => {
    for (const ring of b.rings) for (let k = 0; k < ring.length; k++) {
      const [ax, ay] = ring[k], [bx, by] = ring[(k + 1) % ring.length];
      const si = segs.length; segs.push([ax, ay, bx, by, bi]);
      for (let i = Math.floor(Math.min(ax, bx) / CELL); i <= Math.floor(Math.max(ax, bx) / CELL); i++)
        for (let j = Math.floor(Math.min(ay, by) / CELL); j <= Math.floor(Math.max(ay, by) / CELL); j++) add(i, j, ['s', si]);
    }
    const [x0, y0, x1, y1] = bbox(b.rings);
    for (let i = Math.floor(x0 / CELL); i <= Math.floor(x1 / CELL); i++)
      for (let j = Math.floor(y0 / CELL); j <= Math.floor(y1 / CELL); j++) add(i, j, ['b', bi]);
  });
  circles.forEach((c, ci) => add(Math.floor(c[0] / CELL), Math.floor(c[1] / CELL), ['c', ci]));

  const polyIndex = (items) => items.map((it) => ({ rings: it.rings, bb: bbox(it.rings), it }));
  const water = polyIndex(world.water), pitches = polyIndex(world.pitches);
  const paths = world.roads.filter((r) => !r.drive);
  const inAny = (list, x, y) => list.find((p) => x >= p.bb[0] && x <= p.bb[2] && y >= p.bb[1] && y <= p.bb[3] && pointInPoly(x, y, p.rings));

  function near(x, y, r, fn) {
    const seen = new Set();
    for (let i = Math.floor((x - r) / CELL); i <= Math.floor((x + r) / CELL); i++)
      for (let j = Math.floor((y - r) / CELL); j <= Math.floor((y + r) / CELL); j++) {
        const c = cells.get(key(i, j)); if (!c) continue;
        for (const t of ['s', 'c', 'b']) for (const id of c[t]) { const k = t + id; if (!seen.has(k)) { seen.add(k); fn(t, id); } }
      }
  }

  // 圆与静态障碍求解，就地修改 p（{x, y}），返回最大一次接触 {hit, nx, ny, depth, kind}
  function resolveCircle(p, r) {
    let best = { hit: false, nx: 0, ny: 0, depth: 0, kind: '' };
    for (let iter = 0; iter < 3; iter++) {
      let moved = false;
      near(p.x, p.y, r + 1, (t, id) => {
        if (t === 'b') {
          const b = world.buildings[id];
          if (!pointInPoly(p.x, p.y, b.rings)) return;
          // 圆心已进入楼内（隧穿）：移到最近的边外
          let bestD = Infinity, cx = 0, cy = 0;
          for (const ring of b.rings) for (let k = 0; k < ring.length; k++) {
            const [qx, qy] = closestOnSeg(p.x, p.y, ring[k][0], ring[k][1], ring[(k + 1) % ring.length][0], ring[(k + 1) % ring.length][1]);
            const d = Math.hypot(qx - p.x, qy - p.y); if (d < bestD) { bestD = d; cx = qx; cy = qy; }
          }
          const nx = (cx - p.x) / (bestD || 1), ny = (cy - p.y) / (bestD || 1);
          p.x = cx + nx * (r + 0.01); p.y = cy + ny * (r + 0.01); moved = true;
          if (bestD + r > best.depth) best = { hit: true, nx, ny, depth: bestD + r, kind: 'building' };
          return;
        }
        let qx, qy, kind;
        if (t === 's') { const s = segs[id]; [qx, qy] = closestOnSeg(p.x, p.y, s[0], s[1], s[2], s[3]); kind = 'building'; }
        else { const c = circles[id]; const dx = p.x - c[0], dy = p.y - c[1], d = Math.hypot(dx, dy) || 1e-6;
          if (d >= r + c[2]) return; qx = c[0] + (dx / d) * c[2]; qy = c[1] + (dy / d) * c[2]; kind = 'tree'; }
        const dx = p.x - qx, dy = p.y - qy, d = Math.hypot(dx, dy);
        if (d >= r || d < 1e-9) return;
        const nx = dx / d, ny = dy / d, depth = r - d;
        p.x += nx * depth; p.y += ny * depth; moved = true;
        if (depth > best.depth || !best.hit) best = { hit: true, nx, ny, depth, kind };
      });
      if (!moved) break;
    }
    return best;
  }

  function lineOfSight(ax, ay, bx, by) {
    const L = Math.hypot(bx - ax, by - ay), n = Math.ceil(L / (CELL / 2)) + 1;
    const seen = new Set();
    for (let k = 0; k <= n; k++) {
      const x = ax + ((bx - ax) * k) / n, y = ay + ((by - ay) * k) / n;
      const c = cells.get(key(Math.floor(x / CELL), Math.floor(y / CELL))); if (!c) continue;
      for (const id of c.s) {
        if (seen.has(id)) continue; seen.add(id);
        const s = segs[id];
        if (segsIntersect(ax, ay, bx, by, s[0], s[1], s[2], s[3])) return false;
      }
    }
    return true;
  }

  // 视线被挡时返回挡住处离 a 的距离比例（0–1），否则 1；用于相机避让
  function rayFraction(ax, ay, bx, by) {
    const L = Math.hypot(bx - ax, by - ay), n = Math.ceil(L / (CELL / 2)) + 1;
    let tmin = 1; const seen = new Set();
    for (let k = 0; k <= n; k++) {
      const x = ax + ((bx - ax) * k) / n, y = ay + ((by - ay) * k) / n;
      for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
        const c = cells.get(key(Math.floor(x / CELL) + di, Math.floor(y / CELL) + dj)); if (!c) continue;
        for (const id of c.s) {
          if (seen.has(id)) continue; seen.add(id);
          const s = segs[id];
          const rx = bx - ax, ry = by - ay, sx = s[2] - s[0], sy = s[3] - s[1];
          const den = rx * sy - ry * sx; if (Math.abs(den) < 1e-9) continue;
          const t = ((s[0] - ax) * sy - (s[1] - ay) * sx) / den, u = ((s[0] - ax) * ry - (s[1] - ay) * rx) / den;
          if (t >= 0 && t <= 1 && u >= 0 && u <= 1 && t < tmin) tmin = t;
        }
      }
    }
    return tmin;
  }

  function buildingAt(x, y) {
    let found = null;
    near(x, y, 0, (t, id) => { if (t === 'b' && !found && pointInPoly(x, y, world.buildings[id].rings)) found = world.buildings[id]; });
    return found;
  }

  function onFootpath(x, y) {
    for (const r of paths) for (let k = 0; k + 1 < r.pts.length; k++) {
      const [ax, ay] = r.pts[k], [bx, by] = r.pts[k + 1];
      if (x < Math.min(ax, bx) - 4 || x > Math.max(ax, bx) + 4 || y < Math.min(ay, by) - 4 || y > Math.max(ay, by) + 4) continue;
      const [qx, qy] = closestOnSeg(x, y, ax, ay, bx, by);
      if (Math.hypot(qx - x, qy - y) < r.width / 2) return true;
    }
    return false;
  }

  return {
    resolveCircle, lineOfSight, rayFraction, buildingAt, onFootpath,
    inWater: (x, y) => !!inAny(water, x, y),
    onPitch: (x, y) => { const p = inAny(pitches, x, y); return p ? p.it : null; },
  };
}

// 点是否在车行道路面上（用于剔除长在路中间的树的碰撞体）
export function onDriveRoad(world, x, y, pad = 0.3) {
  for (const r of world.roads) {
    if (!r.drive) continue;
    for (let k = 0; k + 1 < r.pts.length; k++) {
      const [ax, ay] = r.pts[k], [bx, by] = r.pts[k + 1];
      if (x < Math.min(ax, bx) - 12 || x > Math.max(ax, bx) + 12 || y < Math.min(ay, by) - 12 || y > Math.max(ay, by) + 12) continue;
      const [qx, qy] = closestOnSeg(x, y, ax, ay, bx, by);
      if (Math.hypot(qx - x, qy - y) < r.width / 2 + pad) return true;
    }
  }
  return false;
}
