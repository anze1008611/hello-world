// 星级（通缉）系统：卡通化的校园保安追逐，最多 3 星。
export const GRACE = 12;      // 刚加星后保安知道你在哪，这段时间不算“没被看见”
export const MAX_STARS = 3, BUST_SPEED = 2 / 3.6, BUST_DIST = 4, BUST_TIME = 2.5, LOSE_TIME = 10, SEEN_DIST = 80;
export const OFFROAD_TIME = 3, GATE_SPEED = 30 / 3.6;

export function createWanted() {
  const w = { stars: 0, unseen: 0, bust: 0, offroad: 0, grace: 0, cool: {}, lastReason: '' };
  w.add = (n, reason) => {
    if ((w.cool[reason] || 0) > 0) return false;
    w.cool[reason] = 5;
    const before = w.stars;
    w.stars = Math.min(MAX_STARS, w.stars + n); w.unseen = 0; w.grace = GRACE; w.lastReason = reason;
    return w.stars > before || before === MAX_STARS;
  };
  w.clear = () => { w.stars = 0; w.unseen = 0; w.bust = 0; w.offroad = 0; };
  // ctx: {seen, playerSpeed(m/s), nearestPatrol(m), driving, offroad(在运动场/步行道), atGate}
  w.update = (dt, ctx) => {
    const ev = [];
    for (const k in w.cool) w.cool[k] -= dt;
    // 违规
    if (ctx.driving && ctx.offroad) { w.offroad += dt; if (w.offroad >= OFFROAD_TIME) { w.offroad = 0; if (w.add(1, '在运动场或步行道上开车')) ev.push({ type: 'star', reason: w.lastReason }); } }
    else w.offroad = 0;
    if (ctx.driving && ctx.atGate && ctx.playerSpeed > GATE_SPEED && w.add(1, '校门口超速')) ev.push({ type: 'star', reason: w.lastReason });
    if (w.stars === 0) return ev;
    // 被抓
    if (ctx.playerSpeed < BUST_SPEED && ctx.nearestPatrol < BUST_DIST) {
      w.bust += dt;
      if (w.bust >= BUST_TIME) { w.clear(); ev.push({ type: 'busted' }); return ev; }
    } else w.bust = Math.max(0, w.bust - dt * 2);
    // 甩脱
    w.grace = Math.max(0, w.grace - dt);
    if (ctx.seen || w.grace > 0) w.unseen = 0;
    else {
      w.unseen += dt;
      if (w.unseen >= LOSE_TIME) {
        w.unseen = 0; w.stars -= 1;
        ev.push({ type: w.stars === 0 ? 'cleared' : 'drop' });
      }
    }
    return ev;
  };
  return w;
}
