/* 全片共用：有光泽的小球、「排法数」尺、两半的盒子、上标数字。挂在 window.CH 上。 */
(function () {
'use strict';
const { clamp, lerp, seg, ss, E, rgba, mix } = VK;
const CH = window.CH = window.CH || {};

CH.ROSE = '#FF4F7E'; CH.INK2 = '#AEB8C2'; CH.GOLD = '#F8D893'; CH.ICE = '#64E3F6'; CH.INKB = '#6A5FD0';

/* 一颗有光泽的小球（x 是 canvas 上下文） */
CH.ball = function (x, px, py, r, col, a = 1) {
  if (r < .5 || a <= .004) return;
  x.save(); x.globalAlpha *= clamp(a);
  const g = x.createRadialGradient(px - r * .34, py - r * .38, r * .05, px, py, r * 1.04);
  g.addColorStop(0, mix(col, '#FFFFFF', .85)); g.addColorStop(.22, mix(col, '#FFFFFF', .25)); g.addColorStop(.65, col); g.addColorStop(1, mix(col, '#020510', .7));
  x.fillStyle = g; x.beginPath(); x.arc(px, py, r, 0, 6.2832); x.fill(); x.restore();
};

const SUP = '⁰¹²³⁴⁵⁶⁷⁸⁹';
CH.sup = n => String(n).replace(/[0-9]/g, d => SUP[+d]).replace('-', '⁻');

/* 屏上小字：顶部居中一行（一镜最多一条） */
CH.top = function (fr, zh, en, a) {
  if (a <= 0) return;
  const wz = fr.measure(zh, { font: 'serifr', size: 27, track: 5 }), we = en ? fr.measure(en, { font: 'latin', size: 26, track: 6 }) : 0, x0 = 960 - (wz + (en ? 26 + we : 0)) / 2;
  fr.text(zh, x0, 128, { font: 'serifr', size: 27, track: 5, color: CH.INK2, align: 'l', a });
  if (en) fr.text(en, x0 + wz + 26, 129, { font: 'latin', size: 26, track: 6, color: '#879399', align: 'l', a });
};

/* 「排法数」尺：右侧竖挂，对数刻度 10⁰…10³⁰ */
CH.RX = 1700; CH.RY0 = 770; CH.RY1 = 200;
CH.ry = v => lerp(CH.RY0, CH.RY1, v / 30);
CH.ruler = function (fr, a, marks = [], o = {}) {
  if (a <= .003) return;
  const X = CH.RX, k = o.grow == null ? 1 : o.grow;
  fr.g({ a }, () => {
    const yTop = lerp(CH.RY0, CH.RY1 - 20, k);
    fr.line(X, CH.RY0, X, yTop, { color: '#9FB6C8', w: 1.4, a: .7 });
    for (let v = 0; v <= 30; v++) {
      const y = CH.ry(v); if (y < yTop) break;
      const big = v % 10 === 0;
      fr.line(X, y, X + (big ? 18 : v % 5 === 0 ? 11 : 6), y, { color: '#9FB6C8', w: 1, a: big ? .7 : .35 });
      if (big) fr.text('10' + CH.sup(v), X + 28, y + 9, { font: 'latin', size: 28, color: '#879399', align: 'l', a: .9 });
    }
    fr.text('排法数', X + 8, CH.RY1 - 62, { font: 'serifr', size: 24, track: 6, color: CH.INK2, a: k });
    if (o.entropy) fr.text('↑ 熵', X + 8, CH.RY1 - 30, { font: 'serifr', size: 22, track: 4, color: CH.GOLD, a: k * o.entropy });
  });
  marks.forEach(m => {
    const ma = a * (m.a == null ? 1 : m.a); if (ma <= .003) return;
    const y = CH.ry(m.v);
    fr.spark(X, y, 7, m.color, ma);
    if (m.label) {
      const ly = y + (m.dy || 0);
      if (m.dy) fr.line(X - 12, y, X - 40, ly - 8, { color: m.color, w: 1, a: .5 * ma });
      fr.text(m.label, X - 46, ly, { font: 'serifr', size: 25, track: 3, color: m.color, align: 'r', a: ma });
    }
  });
};

/* 分左右两半的透明盒子；返回 {L, R} 两半的中心 */
CH.box = function (fr, cx, cy, w, h, a, o = {}) {
  if (a <= .003) return;
  const k = o.k == null ? 1 : o.k, col = o.color || '#BFD6E2';
  fr.g({ a }, () => {
    const p = [[cx - w / 2, cy - h / 2], [cx + w / 2, cy - h / 2], [cx + w / 2, cy + h / 2], [cx - w / 2, cy + h / 2], [cx - w / 2, cy - h / 2]];
    fr.poly(p, { color: col, w: o.w || 2.2, a: .75, k });
    fr.line(cx, cy - h / 2 + 4, cx, cy + h / 2 - 4, { color: col, w: 1.2, a: .45 * ss(k, .6, 1), dash: [6, 7] });
    if (o.fill) fr.rect(cx - w / 2, cy - h / 2, w, h, { fill: rgba(o.fill, .07 * k) });
  });
};
})();
