/* 02 数（45–86s）+ 全片的「排法数」尺。
 * 第 9 镜 盒子里 4 颗 / 第 10 镜 16 种排法铺成 4×4 / 第 11 镜按"左边几颗"排成 1·4·6·4·1 /
 * 第 12 镜 尺子出场 / 第 13 镜 换成 100 颗，柱子长成钟形 / 第 14 镜 10²⁹ / 第 15 镜 查到宇宙年龄 / 第 16 镜 停住。
 * 数：2⁴ = 16；C(4,k) = 1,4,6,4,1；C(100,50) = 100891344545564193334812497256 ≈ 1.009 × 10²⁹；
 *     10⁶ 次/秒 × 4.36 × 10¹⁷ 秒 ≈ 4.4 × 10²³ 次；× 2⁻¹⁰⁰ ≈ 3.4 × 10⁻⁷。 */
(function () {
'use strict';
const { clamp, lerp, seg, ss, E, hash, rgba, mix } = VK;
const K = VKit, CH = window.CH;
const INKB = '#6A5FD0', GOLDB = '#E8B84A';

/* ---------- 4 颗：盒子里的位置 ---------- */
const BX = 860, BY = 430, BW = 600, BH = 300;
const SLOT = [[-.5, -.5], [.5, -.5], [-.5, .5], [.5, .5]];
/* cfg 的第 i 位 = 1 表示第 i 颗在左边。返回盒子坐标（单位：盒宽） */
function slotPos(cfg, i) { const left = (cfg >> i) & 1, s = SLOT[i]; return [(left ? -.25 : .25) + s[0] * .22, s[1] * .5]; }
const pop = c => ((c & 1) + ((c >> 1) & 1) + ((c >> 2) & 1) + ((c >> 3) & 1));

/* 第 9 镜：一颗颗来回跳 —— 从 0101 开始，依次翻第 0、2、1、3 颗 */
const HOP0 = 47.4, HOPDT = .58, FLIPS = [0, 2, 1, 3];
function cfgAt(t) { let c = 0b0101; FLIPS.forEach((b, n) => { if (t >= HOP0 + n * HOPDT + .3) c ^= 1 << b; }); return c; }
function hopAt(t, i) {                                          // 第 i 颗此刻在盒子里的位置（跳的时候走一道弧）
  let c = 0b0101, from = null, k = 0;
  FLIPS.forEach((b, n) => { const t0 = HOP0 + n * HOPDT; if (t >= t0 + .3) c ^= 1 << b; else if (t >= t0 && b === i) { from = c; k = seg(t, t0, t0 + .3); } });
  if (from == null) return slotPos(c, i);
  const a = slotPos(from, i), b = slotPos(from ^ (1 << i), i), u = E.io3(k);
  return [lerp(a[0], b[0], u), lerp(a[1], b[1], u) - .35 * Math.sin(Math.PI * u)];
}
const FINAL = cfgAt(99);                                        // 跳完以后停在的那一种

/* ---------- 16 个小盒子 ---------- */
const CW = 150, CHh = 72;
const GRID = c => [860 + ((c % 4) - 1.5) * 174, 430 + (Math.floor(c / 4) - 1.5) * 96];
const COLS = (() => { const seen = [0, 0, 0, 0, 0]; return Array.from({ length: 16 }, (_, c) => { const k = pop(c), j = 4 - k, n = seen[j]++; return [860 + (j - 2) * 200, 705 - n * 88]; }); })();
const ORDER = Array.from({ length: 16 }, (_, c) => c).filter(c => c !== FINAL);
function miniBox(fr, cx, cy, s, cfg, a, frame) {
  CH.box(fr, cx, cy, BW * s, BH * s, a, { color: frame, w: 1.6 + 1.2 * s });
  for (let i = 0; i < 4; i++) { const p = slotPos(cfg, i); CH.ball(fr.x, cx + p[0] * BW * s, cy + p[1] * BH * s, Math.max(4, 34 * s), INKB, a); }
}

function four(fr, t) {
  const a = ss(t, 45.2, 45.8) * (1 - ss(t, 65.0, 65.7)); if (a <= 0) return;
  /* 第 9 镜：大盒子 */
  const shrink = E.io3(seg(t, 50.2, 50.9)), g = GRID(FINAL), boxK = E.out3(seg(t, 45.4, 46.3));
  const col = E.io3(seg(t, 56.0, 57.4));
  if (t < 51.0) {
    const s = lerp(1, CW / BW, shrink), cx = lerp(BX, g[0], shrink), cy = lerp(BY, g[1], shrink);
    CH.box(fr, cx, cy, BW * s, BH * s, a, { k: boxK, w: lerp(2.6, 2, shrink) });
    if (shrink < .02) { fr.text('左', cx - BW / 4, cy + BH / 2 + 46, { font: 'serifr', size: 26, color: CH.INK2, a: a * boxK * .8 }); fr.text('右', cx + BW / 4, cy + BH / 2 + 46, { font: 'serifr', size: 26, color: CH.INK2, a: a * boxK * .8 }); }
    for (let i = 0; i < 4; i++) {
      const fly = E.out3(seg(t, 45.9 + i * .15, 46.9 + i * .15)), p = hopAt(t, i), st = [[-760, -330], [700, -360], [-640, 360], [620, 330]][i];
      const x = lerp(BX + st[0], cx + p[0] * BW * s, fly), y = lerp(BY + st[1], cy + p[1] * BH * s, fly);
      CH.ball(fr.x, x, y, 34 * s, INKB, a * ss(fly, 0, .2));
    }
    FLIPS.forEach((b, n) => fr.sfx(+(HOP0 + n * HOPDT + .3).toFixed(2), 'tick', { pitch: 3 + n, gain: .5 }));
  }
  /* 第 10–11 镜：16 种排法，先铺成 4×4，再按左边几颗排成 5 列 */
  if (t >= 50.85) {
    const hi = ss(t, 57.6, 58.2);
    for (let c = 0; c < 16; c++) {
      const n = ORDER.indexOf(c), app = c === FINAL ? 1 : E.outBack(seg(t, 51.0 + n * .16, 51.3 + n * .16)); if (app <= 0) continue;
      const g0 = GRID(c), g1 = COLS[c], u = E.io3(seg(col, c / 40, c / 40 + .6));
      const k = pop(c), frame = mix('#BFD6E2', k === 4 ? CH.GOLD : k === 2 ? CH.ICE : '#BFD6E2', hi);
      miniBox(fr, lerp(g0[0], g1[0], u), lerp(g0[1], g1[1], u), (CW / BW) * app, c, a, frame);
      if (k === 4 && hi > 0) fr.glow(g1[0], g1[1], 120, CH.GOLD, .12 * hi * a);
    }
    ORDER.forEach((c, n) => fr.sfx(+(51.0 + n * .16).toFixed(2), 'tick', { pitch: n % 7, gain: .35 }));
    CH.top(fr, '每颗 2 种 · 4 颗 2 × 2 × 2 × 2 = 16', '', ss(t, 53.6, 54.1) * (1 - ss(t, 55.6, 56.0)));
    /* 列底下的数 */
    const la = ss(t, 57.4, 58.0) * a;
    if (la > 0) [1, 4, 6, 4, 1].forEach((v, j) => {
      const x = 860 + (j - 2) * 200, c = j === 0 ? CH.GOLD : j === 2 ? CH.ICE : CH.INK2;
      fr.text(String(v), x, 790, { font: 'latin', size: 50, color: c, a: la * ss(t, 57.4 + j * .12, 57.8 + j * .12) });
      fr.text('左 ' + (4 - j), x, 822, { font: 'serifr', size: 20, track: 3, color: '#879399', a: la * .8 });
    });
  }
}

/* ---------- 100 颗 ---------- */
const NB = 100;
const C100 = (() => { const o = [1]; for (let k = 1; k <= NB; k++) o.push(o[k - 1] * (NB - k + 1) / k); return o; })();    // C(100,k)，浮点够用
const HALF = (() => { const ids = Array.from({ length: NB }, (_, i) => i).sort((p, q) => hash(p * 3.1 + 7) - hash(q * 3.1 + 7)); const o = new Array(NB); ids.forEach((id, n) => { o[id] = n < 50; }); return o; })();
/* 盒子里 100 颗：每颗在自己那一半里有一个固定的格子（10×10），所以全在一边也不重叠 */
function hundred(fr, cx, cy, w, h, a, leftOf, r) {
  CH.box(fr, cx, cy, w, h, a, { w: 2.4 });
  for (let i = 0; i < NB; i++) {
    const L = leftOf(i), col = i % 10, row = Math.floor(i / 10);
    const x = cx + (L ? -w / 4 : w / 4) + (col - 4.5) * (w / 2 - 30) / 10, y = cy + (row - 4.5) * (h - 30) / 10;
    CH.ball(fr.x, x, y, r, INKB, a);
  }
}
const fmtN = n => { if (n < 1e6) return Math.floor(n).toLocaleString('en-US'); const e = Math.floor(Math.log10(n)), m = n / Math.pow(10, e); return m.toFixed(1) + ' × 10' + CH.sup(e); };

function many(fr, t) {
  const a = ss(t, 65.2, 65.9) * (1 - ss(t, 85.8, 86.5)); if (a <= 0) return;
  /* 第 13–14 镜：上面一盒 100 颗（一半一半），下面 101 根柱子 */
  const histA = a * (1 - ss(t, 75.8, 76.6)), big = E.io3(seg(t, 76.2, 77.2));
  const boxA = a * ss(t, 65.3, 66.3);
  const cx = 860, cy = lerp(268, 410, big), w = lerp(640, 820, big), h = lerp(176, 330, big);
  if (t < 77.2) hundred(fr, cx, cy, w, h, boxA, i => HALF[i], lerp(6.5, 10, big));
  else {
    const f = Math.floor((t - 77.0) * 12), shuf = t > 77.3 && t < 82.6;
    hundred(fr, cx, cy, w, h, boxA, i => shuf ? hash(f * 131.7 + i * 7.13) < .5 : HALF[i], 10);
    /* 计数器 */
    const N = Math.pow(10, 23.64 * E.in3(seg(t, 77.3, 81.6))), ca = a * ss(t, 77.2, 77.7);
    fr.text('已检查', cx - 250, 222, { font: 'serifr', size: 28, track: 6, color: CH.INK2, align: 'r', a: ca });
    fr.text(fmtN(N) + ' 次', cx - 220, 226, { font: 'latin', size: 56, color: '#F8F9F8', align: 'l', a: ca });
    fr.text('全挤在左边：0 次', cx, 640, { font: 'serifr', size: 34, track: 6, color: CH.ROSE, a: ca });
    for (let n = 0; n < 40; n++) fr.sfx(+(77.3 + n * .11).toFixed(2), 'tick', { pitch: n % 7, gain: .18 + .2 * n / 40 });
    CH.top(fr, '全在左边的机会 1/2¹⁰⁰ ≈ 7.9 × 10⁻³¹ · 查 4.4 × 10²³ 次 → 约 3.4 × 10⁻⁷', '', ss(t, 79.9, 80.4) * (1 - ss(t, 85.6, 86.1)));
  }
  if (histA > 0) {
    const x0 = 460, dx = 8, base = 770, H = 300;
    for (let k = 0; k <= NB; k++) {
      const j = NB - k, x = x0 + j * dx, grow = E.out3(seg(t, 65.8 + Math.abs(j - 50) * .012, 66.8 + Math.abs(j - 50) * .012)), hgt = H * C100[k] / C100[50] * grow;
      if (hgt > .3) fr.rect(x - 3, base - hgt, 6, hgt, { fill: rgba(j === 50 ? '#94FDFF' : CH.ICE, j === 50 ? .95 : .7), a: histA });
    }
    fr.line(x0 - 10, base + 2, x0 + NB * dx + 10, base + 2, { color: '#9FB6C8', w: 1.2, a: .6 * histA });
    fr.text('全在左', x0, base + 34, { font: 'serifr', size: 21, color: CH.GOLD, a: .9 * histA });
    fr.text('一半一半', x0 + 50 * dx, base + 34, { font: 'serifr', size: 21, color: CH.ICE, a: .9 * histA });
    fr.text('全在右', x0 + NB * dx, base + 34, { font: 'serifr', size: 21, color: CH.INK2, a: .9 * histA });
    /* 第 14 镜：最左那根细到看不见 —— 只能用一个金点指出来 */
    const p = ss(t, 70.2, 70.7) * histA;
    if (p > 0) { fr.spark(x0, base - 3, 6, CH.GOLD, p); fr.line(x0, base - 10, x0, base - 70, { color: CH.GOLD, w: 1, a: .6 * p }); fr.text('1 种', x0, base - 82, { font: 'serifr', size: 26, color: CH.GOLD, a: p }); }
    const q = ss(t, 72.8, 73.3) * histA;
    if (q > 0) fr.text('≈ 1.0 × 10²⁹ 种', x0 + 50 * dx, base - H - 22, { font: 'latin', size: 40, color: '#94FDFF', a: q });
    CH.top(fr, 'C(100, 50) = 100 891 344 545 564 193 334 812 497 256', '', ss(t, 71.0, 71.5) * (1 - ss(t, 75.4, 75.9)));
  }
  fr.sfx(65.0, 'rise', { dur: 2.2, gain: .35 });
}

/* ---------- 全片的「排法数」尺 ---------- */
const VH = t => t < 106.5 ? 29 * E.io3(seg(t, 70.8, 72.8)) : 29;
CH.rulerAll = function (fr, t) {
  const a = ss(t, 60.8, 61.4) * (1 - ss(t, 117.4, 118.2)) + ss(t, 133.8, 134.6) * (1 - ss(t, 148.2, 149));
  if (a <= .003) return;
  const grow = t < 100 ? E.out3(seg(t, 60.8, 61.8)) : 1, vh = VH(t);
  const marks = [
    { v: 0, color: CH.GOLD, label: '4 颗 · 全在左 · 1', dy: 30, a: ss(t, 61.8, 62.3) * (1 - ss(t, 65.0, 65.5)) },
    { v: Math.log10(6), color: CH.ICE, label: '左右各两 · 6', dy: -34, a: ss(t, 62.6, 63.1) * (1 - ss(t, 65.0, 65.5)) },
    { v: 0, color: CH.GOLD, label: '100 颗 · 全在左 · 1', dy: 30, a: ss(t, 70.2, 70.7) * (1 - ss(t, 86.0, 86.6)) },
    { v: vh, color: '#94FDFF', label: '一半一半 · 10' + CH.sup(Math.round(vh)), a: ss(t, 70.8, 71.2) * (1 - ss(t, 105.8, 106.5)) },
    { v: lerp(14, 9, E.io3(seg(t, 108.4, 110.4))), color: CH.ICE, label: '冰箱里', a: ss(t, 107.6, 108.2) * (1 - ss(t, 117.2, 117.8)) },
    { v: lerp(14, 21, E.io3(seg(t, 112.8, 115.6))), color: CH.ROSE, label: '屋里', dy: -10, a: ss(t, 112.4, 113.0) * (1 - ss(t, 117.2, 117.8)) },
    { v: 0, color: CH.GOLD, label: '宇宙之初', a: ss(t, 134.6, 135.2) * (1 - ss(t, 148.0, 148.8)) },
    { v: 24 * E.io3(seg(t, 139.4, 142.6)), color: '#94FDFF', label: '今天', a: ss(t, 139.4, 139.9) * (1 - ss(t, 148.0, 148.8)) },
  ];
  CH.ruler(fr, a, marks, { grow, entropy: ss(t, 93.6, 94.2) });
  if (t > 70 && t < 76) { K.ripple(fr, t, 72.8, CH.RX, CH.ry(29), { r0: 10, r1: 260, dur: 1.4, color: '#94FDFF' }); fr.sfx(72.8, 'bloom', { gain: .9 }); fr.sfx(73.0, 'hush', { dur: 2 }); }
  if (t > 70.8 && t < 72.8) for (let n = 0; n < 15; n++) fr.sfx(+(70.8 + n * .13).toFixed(2), 'tick', { pitch: Math.min(6, n >> 1), gain: .3 });
};

CH.ch2 = function (fr, t) {
  four(fr, t);
  many(fr, t);
  if (t > 72 && t < 74) K.flash(fr, t, 72.8);
  fr.sfx(45.4, 'chord', { root: 0, gain: .6 });
};
})();
