/* 05 时（128.2–160s）
 * 第 25 镜 几乎全黑，一个光点 / 第 26 镜 光点就是"宇宙之初"，尺子上它在最底下 /
 * 第 27 镜 光点散成一团云，云收进杯子——是开头那杯墨水 / 第 28 镜 左"昨天"（刚滴进的一滴），右"明天"（散匀了），中间那条时间线回场 /
 * 第 29 镜 时间线亮起，定理落地 / 第 30 镜 片尾：片名 + 文献。
 * 事实：宇宙早期熵极低，常被用来解释时间之箭（"过去假说"，见 D. Albert, Time and Chance, 2000；R. Penrose 等）。属于解释，屏上标"一种解释"。 */
(function () {
'use strict';
const { clamp, lerp, seg, ss, E, hash, rng, rgba, mix } = VK;
const K = VKit, CH = window.CH;
const CX = 960, CY0 = 430;
const CLOUD = Array.from({ length: 700 }, (_, i) => { const r = rng(5000 + i), an = r() * 6.2832, d = Math.pow(r(), .6); return { an, d, col: r() < .3 ? '#8477D0' : r() < .6 ? '#64E3F6' : '#F8F9F8', s: .6 + r() }; });

CH.ch5 = function (fr, t) {
  const a = ss(t, 128.4, 129.0); if (a <= 0) return;
  /* 第 25–27 镜：光点 → 一团云 */
  const burst = E.out3(seg(t, 139.0, 141.6)), toGlass = E.io3(seg(t, 141.4, 143.0)), cloudA = ss(t, 139.0, 139.3) * (1 - ss(t, 142.6, 143.4));
  const pointA = a * (1 - ss(t, 139.0, 139.6));
  if (pointA > 0) { const p = 1 + .15 * Math.sin((t - 128) * 2.2); fr.spark(CX, CY0, 9 * p, '#CFE6FF', pointA); fr.glow(CX, CY0, 90 * p, '#9FC8FF', .25 * pointA); }
  if (cloudA > 0) CLOUD.forEach((c, i) => {
    const R = lerp(lerp(0, 520, burst), 150, toGlass) * c.d, x = CX + R * Math.cos(c.an) * lerp(1, .7, toGlass), y = lerp(CY0, CH.CY + 40, toGlass) + R * Math.sin(c.an) * lerp(.62, 1.2, toGlass);
    fr.spark(x, y, 1.6 * c.s, c.col, cloudA * .9);
  });
  const lab = ss(t, 134.2, 134.8) * (1 - ss(t, 138.6, 139.0));
  if (lab > 0) { fr.line(CX + 20, CY0 - 14, CX + 110, CY0 - 80, { color: CH.GOLD, w: 1, a: .6 * lab }); fr.text('宇宙之初', CX + 120, CY0 - 86, { font: 'serifr', size: 30, track: 6, color: CH.GOLD, align: 'l', a: lab }); }
  CH.top(fr, '一种解释 · "过去假说"', 'PAST HYPOTHESIS', ss(t, 135.0, 135.5) * (1 - ss(t, 138.4, 138.8)));
  /* 第 27–29 镜：杯子回来；再分成"昨天""明天"两杯 */
  const gA = ss(t, 141.6, 142.8) * (1 - ss(t, 152.6, 153.4)), split = E.io3(seg(t, 144.0, 145.4));
  if (gA > 0) fr.look.under = x => {
    const s = lerp(1, .78, split);
    CH.glass(x, (px, py) => [lerp(960, 1300, split) + px * s, CH.CY + py * s], s, 30, { a: gA });
    if (split > 0) CH.glass(x, (px, py) => [620 + px * .78, CH.CY + py * .78], .78, lerp(30, 1.75, 1), { a: gA * split });
  };
  const ya = ss(t, 145.0, 145.6) * gA;
  if (ya > 0) { fr.text('昨天', 620, 200, { font: 'serifr', size: 34, track: 10, color: CH.GOLD, a: ya }); fr.text('明天', 1300, 200, { font: 'serifr', size: 34, track: 10, color: CH.INK2, a: ya }); }
  CH.top(fr, '一种解释', '', ss(t, 146.0, 146.4) * (1 - ss(t, 148.4, 148.8)));
  const ar = E.out3(seg(t, 145.4, 146.6)) * gA, lit = ss(t, 149.0, 149.6);
  if (ar > 0) {
    const x0 = 700, x1 = x0 + 520 * ar, y = 800, col = mix(CH.INK2, CH.GOLD, lit);
    fr.line(x0, y, x1, y, { color: col, w: 1.6 + 1.4 * lit, a: .85, glow: 10 * lit });
    fr.line(x1, y, x1 - 16, y - 9, { color: col, w: 1.6 + lit, a: .85 * ar }); fr.line(x1, y, x1 - 16, y + 9, { color: col, w: 1.6 + lit, a: .85 * ar });
    fr.text('时间', x0 - 20, y + 10, { font: 'serifr', size: 26, track: 6, color: col, align: 'r', a: ar });
    fr.text('TIME', x1 + 24, y + 9, { font: 'latin', size: 24, track: 6, color: '#879399', align: 'l', a: ar });
  }
  if (t > 149 && t < 152) { K.flash(fr, t, 149.3); K.ripple(fr, t, 149.3, 960, 800, { r0: 10, r1: 500, dur: 1.6 }); }
  fr.sfx(128.6, 'rise', { dur: 2, gain: .3 }); fr.sfx(139.0, 'bloom', { gain: .7 }); fr.sfx(141.8, 'chord', { root: 0, gain: .5 });
  fr.sfx(149.3, 'bloom', { gain: 1 }); fr.sfx(149.5, 'hush', { dur: 2.5 });
  /* 第 30 镜：片尾 */
  const e = ss(t, 153.4, 154.4) * (1 - ss(t, 158.8, 159.8));
  if (e > 0) {
    fr.text('熵', 960, 420, { font: 'serifl', size: 170, color: '#F8F9F8', a: e, glow: 14, glowColor: '#BFD9F2', glowA: .35 });
    fr.text('ENTROPY', 960, 490, { font: 'mono', size: 16, track: 8, color: '#879399', a: e });
    ['R. Clausius · Annalen der Physik · 1865', 'L. Boltzmann · Wiener Berichte · 1877', 'E. Schrödinger · What is Life? · 1944', 'D. Albert · Time and Chance · 2000']
      .forEach((s, i) => fr.text(s, 960, 590 + i * 40, { font: 'latin', size: 26, track: 2, color: CH.INK2, a: e * ss(t, 154.2 + i * .25, 154.8 + i * .25) }));
    fr.text('示意：分子画成小球，墨水的散开是画出来的，尺子上冰箱、宇宙的点只表示升降', 960, 790, { font: 'serifr', size: 20, track: 3, color: '#5D6570', a: e * ss(t, 155.4, 156.0) });
    fr.sfx(153.6, 'chord', { root: -5, gain: .5 });
  }
};
})();
