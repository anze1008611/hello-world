/* ★ 《熵》· C 夜曲 · 前 33 秒样片（序 + 片名 + 01 散 的第一镜）。分镜表见 storyboard.md。
 * 同一个世界：一杯清水和一滴墨水。镜头只做推近。
 * 事实：墨水扩散是不可逆过程的日常例子；一滴墨水约含 10²⁰ 个分子（数量级）。
 * 示意：墨水在杯里散开的形状是按粒子路径画的，不是流体模拟；分子画成小球。 */
(function () {
'use strict';
const { W, H, clamp, lerp, seg, smooth, ss, E, fade, hash, rng, rgba, mix } = VK;
const K = VKit, P = K.PAL.night, CH = window.CH;

const T = { drop: .6, hit: 1.1, revHit: 5.2, stamp: 6.1, solo: 9.9, arrow: 11.2, ask: 13.9, rise: 15.9, title: 16.6, titleOut: 27.6,
            back: 28.0, push: 28.7, pushEnd: 31.2, end: 160 };
const SUBS = [
  { a: 2.4,  b: 5.5,  zh: '哪一杯，是倒放的？', en: 'Which glass is playing backwards?' },
  { a: 5.9,  b: 9.3,  zh: '右边那杯。你一眼就看出来了。', en: 'The right one. You knew at a glance.' },
  { a: 9.7,  b: 13.4, zh: '墨水只会散开，从不会自己{聚回}一滴。', en: 'Ink only spreads. It never gathers back into a drop.' },
  { a: 13.9, b: 16.3, zh: '可是，谁规定的？', en: 'But who made that rule?' },
  { a: 28.4, b: 32.6, zh: '推近看，墨水是一颗颗{乱撞}的小颗粒。', en: 'Up close, ink is countless tiny grains, bumping at random.' },
  { a: 33.0, b: 36.6, zh: '每一颗都只是乱跑，没有谁要往外走。', en: 'Each one just wanders. None of them is trying to get out.' },
  { a: 37.0, b: 41.2, zh: '把一次碰撞倒着放，它也一样说得通。', en: 'Play one collision backwards, and it still makes sense.' },
  { a: 41.6, b: 44.6, zh: '那它们为什么从来不聚回去？', en: 'So why do they never gather back?' },
  { a: 45.4, b: 49.8, zh: '把杯子缩小成一个盒子，只放 4 颗。', en: 'Shrink the glass to a box, with just 4 grains.' },
  { a: 50.2, b: 55.0, zh: '每颗不在左边就在右边：一共 16 种排法。', en: 'Each is either left or right: 16 arrangements in all.' },
  { a: 55.4, b: 60.4, zh: '全挤在左边，只有 {1} 种；左右各两颗，有 6 种。', en: 'All on the left: just 1 way. Two and two: 6 ways.' },
  { a: 60.8, b: 64.4, zh: '我们看到的"均匀"，就是排法最多的那一种。', en: 'What we call "evenly mixed" is the one with the most arrangements.' },
  { a: 65.0, b: 69.6, zh: '换成 100 颗——', en: 'Now make it 100 —' },
  { a: 70.0, b: 75.0, zh: '全在左边：1 种；一半一半：约 {10²⁹} 种。', en: 'All on the left: 1 way. Half and half: about 10²⁹ ways.' },
  { a: 77.0, b: 79.6, zh: '每秒查一百万次，一直查到宇宙的年龄——', en: 'Check a million times a second, for the age of the universe —' },
  { a: 79.9, b: 82.6, zh: '碰上一次的机会，也只有千万分之三。', en: 'and your chance of seeing it once is about 3 in 10 million.' },
  { a: 83.0, b: 86.0, zh: '不是不能聚回去，是这样的排法太少。', en: 'It is not forbidden. There are just too few ways to do it.' },
  { a: 87.0, b: 91.6, zh: '1877 年，玻尔兹曼把这件事写成了一行字。', en: 'In 1877, Boltzmann wrote this down in a single line.' },
  { a: 92.0, b: 96.4, zh: 'W 是排法有多少，S 就叫{熵}。', en: 'W counts the arrangements. S is called entropy.' },
  { a: 96.8, b: 101.6, zh: '取对数，差不多就是数一数它有几位。', en: 'Taking the log is roughly counting its digits.' },
  { a: 102.0, b: 106.0, zh: '所谓变乱，就是从少数的排法，走向多数的排法。', en: 'Disorder is just a move from the few arrangements to the many.', tone: 'gold' },
  { a: 107.0, b: 111.6, zh: '冰箱里的水结成了冰：排法变少了。', en: 'In the freezer, water turns to ice: fewer arrangements.' },
  { a: 112.0, b: 117.0, zh: '代价是背后的散热片在{!发烫}，把更多的乱排进屋里。', en: 'The price: the coils at the back get hot, pushing more disorder into the room.' },
  { a: 117.4, b: 122.0, zh: '你也一样：吃进整齐的饭菜，散出一身的热。', en: 'So do you: in goes orderly food, out goes body heat.' },
  { a: 122.4, b: 127.6, zh: '生命，以负熵为食。', en: 'Life feeds on negative entropy.' },
  { a: 128.6, b: 133.2, zh: '那么，最初是谁把一切摆整齐的？', en: 'Then who set everything in order to begin with?' },
  { a: 133.6, b: 138.4, zh: '宇宙开场时，所有东西都挤在一个极整齐的状态里。', en: 'At its start, the universe was packed into an extremely ordered state.' },
  { a: 138.8, b: 143.6, zh: '从那以后，它一直在散开——就像那滴墨水。', en: 'Ever since, it has been spreading out — like that drop of ink.' },
  { a: 144.0, b: 148.4, zh: '你记得昨天，却记不得明天，也是因为这个。', en: 'That is also why you remember yesterday, but not tomorrow.' },
  { a: 148.8, b: 152.4, zh: '熵，就是{时间}的箭头。', en: 'Entropy is the arrow of time.', big: 1 },
];
const MARKS = [{ t: .4, no: '00', zh: '序', en: 'PROLOGUE' }, { t: 28.2, no: '01', zh: '散', en: 'SPREAD' }, { t: 45.0, no: '02', zh: '数', en: 'COUNT' },
  { t: 86.6, no: '03', zh: '熵', en: 'ENTROPY' }, { t: 106.6, no: '04', zh: '冷', en: 'COLD' }, { t: 128.2, no: '05', zh: '时', en: 'TIME' }];
const ROSE = '#FF4F7E', INK2 = '#AEB8C2';

/* ---------- 杯子（世界坐标：杯心为原点，单位约等于像素） ---------- */
const GW = 190, GT = -270, GB = 250, WL = -205;            // 半宽（杯口）、杯口 y、杯底 y、水面 y
const halfW = y => lerp(GW, GW * .86, (y - GT) / (GB - GT)); // 杯身略收

/* ---------- 墨水：900 颗粒，路径由序号决定 ---------- */
const NI = 900;
const INK = Array.from({ length: NI }, (_, i) => {
  const h = k => hash(i * 13.37 + k * 101.9);
  let plume;                                                                        // 中途的样子：一根细茎 + 一顶往下沉的蘑菇帽
  if (h(1) < .32) plume = [(h(3) - .5) * 22, WL + 20 + 230 * h(2)];
  else { const th = 6.2832 * h(3), rc = 45 + 75 * Math.sqrt(h(4)); plume = [rc * Math.cos(th) * 1.15, WL + 255 + 60 * h(2) + rc * .32 * Math.sin(th)]; }
  let ty = lerp(WL + 15, GB - 18, h(5)), tx = (h(6) * 2 - 1) * (halfW(ty) - 16);   // 最后均匀铺满
  return { plume, tgt: [tx, ty], lag: .25 * h(7), r: 11 + 9 * h(8), ph: 6.28 * h(9), w: .6 + h(10) };
});
const D = tau => tau < T.hit ? 0 : 1 - Math.exp(-(tau - T.hit) / 2.6);              // 扩散进度：滴下后先快后慢
function inkPos(p, tau) {
  const u = clamp((D(tau) - p.lag * .4) / (1 - p.lag * .4));
  const a = [0, WL + 6], m = p.plume, b = p.tgt;
  let x, y;
  if (u < .35) { const k = E.out2(u / .35); x = lerp(a[0], m[0], k); y = lerp(a[1], m[1], k); }
  else { const k = E.io3((u - .35) / .65); x = lerp(m[0], b[0], k); y = lerp(m[1], b[1], k); }
  const wig = 7 * Math.min(1, u * 3);
  return [x + wig * Math.sin(tau * p.w * 1.7 + p.ph), y + wig * Math.cos(tau * p.w * 1.3 + p.ph * 1.7)];
}
/* 那一滴：落下（tau < hit）；倒放时从水面跳出去 */
function dropPos(tau) {
  if (tau >= T.hit) return null;
  const k = seg(tau, T.drop, T.hit); if (tau < T.drop - .25) return null;
  return [0, lerp(-470, WL + 6, k * k)];
}

/* 一只杯子画在底层（ctx 原生；不吃辉光）。tr：世界 → 屏幕；tau：这杯水的"片内时间" */
CH.glass = glass; CH.CY = 470;
function glass(x, tr, s, tau, o) {
  const a = o.a; if (a <= .003) return;
  const P2 = (px, py) => tr(px, py);
  x.save(); x.globalAlpha = a;
  /* 水体 */
  const deep = o.deep || 0;
  x.globalAlpha = a * (1 - deep) * lerp(1, .42, ss(s, 1.4, 4));
  const [l0x, l0y] = P2(-halfW(WL), WL), [r0x] = P2(halfW(WL), WL), [l1x, l1y] = P2(-halfW(GB), GB), [r1x] = P2(halfW(GB), GB);
  const g = x.createLinearGradient(l0x, 0, r0x, 0);
  g.addColorStop(0, '#2E5C74'); g.addColorStop(.28, '#6FA2BA'); g.addColorStop(.5, '#86B8CE'); g.addColorStop(.8, '#5D8FA8'); g.addColorStop(1, '#244A60');
  x.fillStyle = g; x.beginPath(); x.moveTo(l0x, l0y); x.lineTo(r0x, l0y); x.lineTo(r1x, l1y); x.lineTo(l1x, l1y); x.closePath(); x.fill();
  /* 墨水：在水里叠出一团云（剪在水体里） */
  x.save(); x.clip();
  const ns = Math.max(1, s);
  for (let i = 0; i < NI; i++) {
    const p = INK[i]; if (tau < T.hit) break;
    const [wx, wy] = inkPos(p, tau), [sx, sy] = P2(wx, wy), rr = p.r * ns * lerp(.7, 1.25, D(tau));
    if (sx < -rr || sx > W + rr || sy < -rr || sy > H + rr) continue;
    const gg = x.createRadialGradient(sx, sy, 0, sx, sy, rr); const da = lerp(.3, .17, D(tau)); gg.addColorStop(0, `rgba(4,10,24,${da})`); gg.addColorStop(1, 'rgba(4,10,24,0)');
    x.fillStyle = gg; x.fillRect(sx - rr, sy - rr, rr * 2, rr * 2);
  }
  x.restore();
  /* 水面一条亮边 */
  x.lineWidth = 2 * ns; x.strokeStyle = 'rgba(200,236,250,.55)'; x.beginPath(); x.ellipse((l0x + r0x) / 2, l0y, (r0x - l0x) / 2, 10 * s, 0, 0, 6.2832); x.stroke();
  x.globalAlpha = a;
  /* 杯壁 */
  const [t0x, t0y] = P2(-GW, GT), [t1x] = P2(GW, GT), rim = o.rim || '#BFD6E2';
  x.lineWidth = 2.6 * ns; x.strokeStyle = rgba(rim, .75); x.lineJoin = 'round';
  x.beginPath(); x.moveTo(t0x, t0y); x.lineTo(l1x, l1y); x.stroke(); x.beginPath(); x.moveTo(t1x, t0y); x.lineTo(r1x, l1y); x.stroke();
  x.beginPath(); x.ellipse((t0x + t1x) / 2, t0y, (t1x - t0x) / 2, 14 * s, 0, 0, 6.2832); x.stroke();
  x.beginPath(); x.ellipse((l1x + r1x) / 2, l1y, (r1x - l1x) / 2, 12 * s, 0, 0, Math.PI); x.stroke();
  x.lineWidth = 7 * ns; x.strokeStyle = rgba('#E8F6FF', .22);                          // 左边一道高光
  const [h0x, h0y] = P2(-GW * .78, GT + 40), [h1x, h1y] = P2(-GW * .68, GB - 40); x.beginPath(); x.moveTo(h0x, h0y); x.lineTo(h1x, h1y); x.stroke();
  /* 那一滴 */
  const dp = dropPos(tau);
  if (dp) { const [dx, dy] = P2(dp[0], dp[1]), r = 15 * s;
    x.fillStyle = '#2A3C78'; x.beginPath(); x.moveTo(dx - r * .92, dy - r * .3); x.quadraticCurveTo(dx, dy - r * 3 * (o.rev ? -1 : 1), dx + r * .92, dy - r * .3); x.fill();
    ball(x, dx, dy, r, '#2A3C78'); }
  /* 入水的一圈涟漪（倒放时是收回去的） */
  const rp = o.rev ? seg(T.hit + .55 - tau, 0, .55) : seg(tau, T.hit, T.hit + .9);
  if (rp > 0 && rp < 1) { const [cx, cy] = P2(0, WL); x.lineWidth = 2; x.strokeStyle = rgba('#E8F6FF', .7 * (1 - rp)); x.beginPath(); x.ellipse(cx, cy, (20 + 150 * rp) * s, (5 + 14 * rp) * s, 0, 0, 6.2832); x.stroke(); }
  x.restore();
}

/* ---------- 摄影机：推近时缩放在对数空间里走，焦点按 1/s 走 ---------- */
const FOC = [40, 70];                                       // 推近的落点：墨云中间一块
function cam(t) {
  if (t < T.push) return { s: 1, fx: 0, fy: 0 };
  const k = E.io3(seg(t, T.push, T.pushEnd)), s0 = 1, s1 = 16, s = Math.exp(lerp(Math.log(s0), Math.log(s1), k)), w = (1 / s - 1 / s0) / (1 / s1 - 1 / s0);
  return { s, fx: FOC[0] * w, fy: FOC[1] * w };
}
/* 杯子在屏幕上的位置：开场两杯并排，第 3 镜左杯滑到正中 */
const leftCX = t => lerp(590, 960, E.io3(seg(t, T.solo + .2, T.solo + 1.4)));
const CY = 470;

/* 微观：推近以后，墨云里的一小块变成一颗颗小球（墨色）和水分子（冰蓝） */
const MICRO = (() => { const r = rng(42), o = []; for (let i = 0; i < 1100; i++) o.push({ x: (r() - .5) * 240, y: (r() - .5) * 130, ink: r() < .3, ph: r() * 6.28, w: 2 + 3 * r(), w2: 3 + 4 * r(), dx: r() * 6.28, dv: .5 + r() }); return o; })();
function ball(x, px, py, r, col, a = 1) {
  if (r < .5 || a <= .004) return;
  x.save(); x.globalAlpha *= clamp(a);
  const g = x.createRadialGradient(px - r * .34, py - r * .38, r * .05, px, py, r * 1.04);
  g.addColorStop(0, mix(col, '#FFFFFF', .85)); g.addColorStop(.22, mix(col, '#FFFFFF', .25)); g.addColorStop(.65, col); g.addColorStop(1, mix(col, '#020510', .7));
  x.fillStyle = g; x.beginPath(); x.arc(px, py, r, 0, 6.2832); x.fill(); x.restore();
}
const TRK = MICRO.findIndex(m => m.ink && Math.abs(m.x) < 14 && Math.abs(m.y) < 8);   // 第 6 镜跟住的那一颗：离画面中心最近的一颗墨水
const WALK = (() => { const r = rng(9), o = [[0, 0]]; for (let i = 0; i < 32; i++) { const p = o[o.length - 1], an = r() * 6.2832, l = 4 + 5 * r();
  o.push([clamp(p[0] + l * Math.cos(an), -48, 48), clamp(p[1] + l * Math.sin(an), -18, 14)]); } return o; })();
const WT0 = 33.2, WDT = .11;
function walkAt(t) { const f = clamp((t - WT0) / WDT, 0, WALK.length - 1), i = Math.min(WALK.length - 2, Math.floor(f)), u = E.io3(f - i); return [lerp(WALK[i][0], WALK[i + 1][0], u), lerp(WALK[i][1], WALK[i + 1][1], u)]; }
function micro(fr, t, c) {
  const vis = ss(c.s, 7, 12) * (1 - ss(t, 44.6, 45.6)) * lerp(1, .22, ss(t, 36.8, 37.5)); if (vis <= 0) return;
  const lt = t - T.push;
  MICRO.forEach((m, i) => {
    if (i === TRK && t > WT0 - .3) return;
    const drift = 3.5 * Math.sin(lt * .6 * m.dv + m.dx), jx = drift + 1.4 * (Math.sin(lt * m.w + m.ph) + .6 * Math.sin(lt * m.w2 * 1.3 + m.ph * 2)), jy = 1.6 * (Math.cos(lt * m.w * 1.1 + m.ph * 1.4) + .6 * Math.sin(lt * m.w2 + m.ph));
    const sx = 960 + (FOC[0] + m.x + jx - c.fx) * c.s, sy = CY + (FOC[1] + m.y + jy - c.fy) * c.s;
    if (sx < -40 || sx > W + 40 || sy < -40 || sy > 840) return;
    const top = lerp(.35, 1, ss(sy, 150, 210));
    if (m.ink) ball(fr.x, sx, sy, 2.3 * c.s, '#4E46A8', vis * top);
    else ball(fr.x, sx, sy, 1.15 * c.s, '#4E9DB8', vis * .75 * top);
  });
  /* 第 6 镜：跟住一颗，画出它折来折去的路 */
  const tr = ss(t, WT0 - .3, WT0); if (tr <= 0) return;
  const m = MICRO[TRK], toS = (wx, wy) => [960 + (FOC[0] + m.x + wx - c.fx) * c.s, CY + (FOC[1] + m.y + wy - c.fy) * c.s];
  const n = clamp((t - WT0) / WDT, 0, WALK.length - 1), pts = [];
  for (let i = 0; i <= Math.floor(n); i++) pts.push(toS(WALK[i][0], WALK[i][1]));
  const cur = walkAt(t), cp = toS(cur[0], cur[1]); pts.push(cp);
  const ta = (1 - ss(t, 36.8, 37.4)) * tr;
  if (pts.length > 1) fr.poly(pts, { color: CH.GOLD, w: 1.6, a: .55 * ta, glow: 6 });
  ball(fr.x, cp[0], cp[1], 2.5 * c.s, '#E8B84A', ta * (1 - ss(t, 44.6, 45.6)));
  for (let i = 1; i < WALK.length; i++) fr.sfx(+(WT0 + i * WDT).toFixed(3), 'tick', { pitch: (i * 5) % 7, gain: .22 });
}

/* ---------- 第 1–4 镜：两杯水 ---------- */
function hook(fr, t) {
  if (t > 46) return;
  const out = 1 - ss(t, T.rise - .1, T.title);
  const back = ss(t, T.back, T.back + .6), c = cam(t);
  const prolog = t < T.title + .1, a1 = prolog ? out : back * (1 - ss(t, 44.6, 45.6));
  const lx = prolog ? leftCX(t) : 960;
  /* 左杯：正放；第 5 镜回来时是同一杯（已经散匀） */
  const tauL = prolog ? t : 20 + (t - T.back);
  const trL = (px, py) => [lx + (px - c.fx) * c.s, CY + (py - c.fy) * c.s];
  /* 右杯：倒放 */
  const tauR = t < T.revHit ? T.hit + (T.revHit - t) * 1.7 : T.hit - (t - T.revHit) * 1.2;
  const ra = (1 - ss(t, T.solo - .2, T.solo + .5)) * out;
  const stamp = ss(t, T.stamp, T.stamp + .25);
  fr.look.under = x => {
    glass(x, trL, c.s, tauL, { a: a1, deep: ss(c.s, 5, 12) });
    if (ra > 0) glass(x, (px, py) => [1330 + px, CY + py], 1, tauR, { a: ra, rev: 1, rim: mix('#BFD6E2', ROSE, stamp) });
  };
  if (a1 > 0 && prolog) fr.sfx(T.hit, 'tock', { pitch: 3, gain: .7 });
  fr.sfx(1.4, 'rise', { dur: 3.6, gain: .25 });
  /* 第 2 镜：右杯底下一枚"倒放"的印 */
  if (ra > 0 && stamp > 0) {
    const sc = lerp(1.5, 1, E.out3(stamp)), a = stamp * ra;
    fr.g({ a, at: [1330, 790], rot: -.05, s: sc }, () => {
      fr.rect(-120, -36, 240, 72, { color: ROSE, w: 3, r: 6 });
      fr.text('◀◀  倒放', 0, 13, { font: 'serif', size: 36, track: 8, color: ROSE });
    });
    fr.sfx(T.stamp, 'stamp', {});
  }
  /* 第 3 镜：杯下长出"时间 →" */
  const ar = E.out3(seg(t, T.arrow, T.arrow + 1.2)) * out;
  if (ar > 0) {
    const x0 = 960 - 260, x1 = x0 + 520 * ar, y = 795;
    fr.line(x0, y, x1, y, { color: INK2, w: 1.6, a: .8 });
    fr.line(x1, y, x1 - 16, y - 9, { color: INK2, w: 1.6, a: .8 * ar }); fr.line(x1, y, x1 - 16, y + 9, { color: INK2, w: 1.6, a: .8 * ar });
    fr.text('时间', x0 - 20, y + 10, { font: 'serifr', size: 26, track: 6, color: INK2, align: 'r', a: ar });
    fr.text('TIME', x1 + 24, y + 9, { font: 'latin', size: 24, track: 6, color: P.label, align: 'l', a: ar });
  }
  fr.sfx(T.ask, 'rise', { dur: 1.6, gain: .35 });
  /* 第 5 镜的小字 */
  const la = ss(t, 30.4, 30.9) * (1 - ss(t, 32.4, 32.9));
  if (la > 0) fr.text('示意 · 一滴墨水约有 10²⁰ 个分子', 960, 128, { font: 'serifr', size: 27, track: 5, color: INK2, a: la });
  if (!prolog) { micro(fr, t, c); fr.sfx(T.push, 'rise', { dur: 2.4, gain: .4 }); }
}

/* ---------- 第 7–8 镜：一次碰撞，正放和倒放并排 ---------- */
const CR = 34, CD = 3.0, CA0 = [-240, 70], CVA = [170, -50], CB0 = [230, -40], CVB = [-150, 30];
const CHIT = (() => {                                         // 解出两球相碰的时刻和碰后的速度（等质量弹性碰撞）
  const dp = [CA0[0] - CB0[0], CA0[1] - CB0[1]], dv = [CVA[0] - CVB[0], CVA[1] - CVB[1]];
  const a = dv[0] ** 2 + dv[1] ** 2, b = 2 * (dp[0] * dv[0] + dp[1] * dv[1]), c = dp[0] ** 2 + dp[1] ** 2 - 4 * CR * CR, th = (-b - Math.sqrt(b * b - 4 * a * c)) / (2 * a);
  const A = [CA0[0] + CVA[0] * th, CA0[1] + CVA[1] * th], B = [CB0[0] + CVB[0] * th, CB0[1] + CVB[1] * th], L = Math.hypot(A[0] - B[0], A[1] - B[1]), n = [(A[0] - B[0]) / L, (A[1] - B[1]) / L];
  const p = (CVA[0] - CVB[0]) * n[0] + (CVA[1] - CVB[1]) * n[1];
  return { th, A, B, vA: [CVA[0] - p * n[0], CVA[1] - p * n[1]], vB: [CVB[0] + p * n[0], CVB[1] + p * n[1]] };
})();
function collide(tau) {
  if (tau < CHIT.th) return [[CA0[0] + CVA[0] * tau, CA0[1] + CVA[1] * tau], [CB0[0] + CVB[0] * tau, CB0[1] + CVB[1] * tau]];
  const d = tau - CHIT.th; return [[CHIT.A[0] + CHIT.vA[0] * d, CHIT.A[1] + CHIT.vA[1] * d], [CHIT.B[0] + CHIT.vB[0] * d, CHIT.B[1] + CHIT.vB[1] * d]];
}
function panels(fr, t) {
  const a = ss(t, 36.9, 37.6) * (1 - ss(t, 44.4, 45.2)); if (a <= 0) return;
  const tau = clamp(t - 37.7, 0, CD);
  [[560, 0], [1360, 1]].forEach(([cx, rev]) => {
    const col = rev ? CH.ROSE : '#9FB6C8', w = 640, h = 400, cy = 450;
    fr.g({ a }, () => {
      fr.rect(cx - w / 2, cy - h / 2, w, h, { color: col, w: 2, a: .6, r: 8, fill: 'rgba(4,8,18,.55)' });
      fr.text(rev ? '◀◀  倒放' : '▶  正放', cx - w / 2 + 26, cy - h / 2 + 44, { font: 'serifr', size: 28, track: 6, color: col, align: 'l' });
      fr.g({ clip: [cx - w / 2, cy - h / 2, w, h] }, () => {
        const [A, B] = collide(rev ? CD - tau : tau);
        [[A, '#6A5FD0'], [B, '#E8B84A']].forEach(([p, c]) => CH.ball(fr.x, cx + p[0], cy + p[1], CR, c, 1));
      });
    });
  });
  CH.top(fr, '单看一次碰撞 · 牛顿定律倒过来也成立', 'TIME-REVERSIBLE', ss(t, 38.6, 39.1) * (1 - ss(t, 44.2, 44.7)));
  fr.sfx(+(37.7 + CHIT.th).toFixed(3), 'tock', { pitch: 2, gain: .6 }); fr.sfx(+(37.7 + CD - CHIT.th).toFixed(3), 'tock', { pitch: 2, gain: .6 });
  fr.sfx(41.6, 'rise', { dur: 1.8, gain: .35 });
}

/* ---------- 片名：墨云里的一点光升到正中 → 一闪 → 点阵聚成"熵" ---------- */
function title(fr, t) {
  if (t > T.rise - .05 && t < T.title + .05) {
    const k = E.io3(seg(t, T.rise, T.title)); fr.spark(lerp(960, 960, k), lerp(CY + 60, 438, k), lerp(6, 14, k), '#CFE6FF', ss(t, T.rise - .05, T.rise + .2));
  }
  if (t < T.title || t > T.back + .1) return;
  const a = 1 - ss(t, T.titleOut, T.back);
  K.titleNight(fr, t - T.title, { zh: '熵', sub: '为什么东西总会变乱', en: 'ENTROPY  ·  WHY THINGS FALL APART', a, size: 230, track: 0 });
  fr.sfx(T.title, 'bloom', { gain: .8 });
}

VK.film({
  dur: T.end, theme: 'night', meta: { title: '熵' },
  draw(fr, t) {
    fr.look.bgo = { stars: lerp(1, 1.6, ss(t, T.title, T.title + 1) * (1 - ss(t, T.titleOut, T.back))) * K.dips(t, [45.0, 86.4, 106.4, 128.0]) };
    K.chapterMark(fr, t, MARKS, 153);
    hook(fr, t);
    title(fr, t);
    panels(fr, t);
    K.flash(fr, t, T.title);
    if (t > 44 && t < 107) CH.ch2(fr, t);
    if (t > 86 && t < 129) CH.ch3(fr, t);
    if (t > 106 && t < 129) CH.ch4(fr, t);
    if (t > 127) CH.ch5(fr, t);
    CH.rulerAll(fr, t);
    K.subs(fr, t, SUBS, 'night');
  },
});
})();
