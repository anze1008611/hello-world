/* 03 熵（86.6–106.4s）
 * 第 17 镜 一块石碑从暗处浮上来，碑上刻着 S = k log W（维也纳中央公墓，玻尔兹曼墓碑）/
 * 第 18 镜 W、S 依次亮金，W 连到尺子上那个 10²⁹ / 第 19 镜 把 C(100,50) 一位一位数出来：30 位，log₁₀ ≈ 29.0 / 第 20 镜 停住。
 * 事实：墓碑上的公式写作 S = k . log W；公式的这个写法出自普朗克，思想出自玻尔兹曼 1877 年的论文；
 *   "熵"这个词是克劳修斯 1865 年起的。墓碑上还有玻尔兹曼的胸像，这里只画石碑和刻字。 */
(function () {
'use strict';
const { clamp, lerp, seg, ss, E, rgba, mix } = VK;
const CH = window.CH;
const SX = 780, SY = 420, SW = 400, SH = 470;
const DIG = '100891344545564193334812497256';

function slab(x, a, rise) {
  if (a <= .003) return;
  const cx = SX, top = SY - SH / 2 + rise, bot = SY + SH / 2 + rise, l = cx - SW / 2, r = cx + SW / 2;
  x.save(); x.globalAlpha = a;
  /* 投在地上的影子 */
  const sh = x.createRadialGradient(cx, bot + 6, 0, cx, bot + 6, SW * .8); sh.addColorStop(0, 'rgba(0,0,0,.55)'); sh.addColorStop(1, 'rgba(0,0,0,0)');
  x.fillStyle = sh; x.fillRect(cx - SW, bot - 30, SW * 2, 80);
  /* 石头：拱顶的碑身 + 左上来的光 */
  x.beginPath(); x.moveTo(l, bot); x.lineTo(l, top + 90); x.quadraticCurveTo(l, top, cx, top); x.quadraticCurveTo(r, top, r, top + 90); x.lineTo(r, bot); x.closePath();
  const g = x.createLinearGradient(l, top, r, bot); g.addColorStop(0, '#959BA4'); g.addColorStop(.45, '#6E737C'); g.addColorStop(1, '#3A3D44');
  x.fillStyle = g; x.fill();
  x.lineWidth = 2; x.strokeStyle = 'rgba(200,210,222,.25)'; x.stroke();
  /* 石头的麻点 */
  for (let i = 0; i < 260; i++) { const px = l + 10 + VK.hash(i * 1.7) * (SW - 20), py = top + 30 + VK.hash(i * 2.9 + 4) * (SH - 40); x.fillStyle = `rgba(${VK.hash(i) < .5 ? '20,22,26' : '150,156,166'},.18)`; x.fillRect(px, py, 2, 2); }
  /* 底座 */
  x.fillStyle = '#2B2E34'; x.fillRect(l - 30, bot - 4, SW + 60, 34); x.fillStyle = 'rgba(200,210,222,.18)'; x.fillRect(l - 30, bot - 4, SW + 60, 2);
  x.restore();
}
/* 刻字：暗的一笔 + 下方偏一点的亮边，看起来是凿进去的 */
function carve(fr, s, x, y, o, a, gold) {
  fr.text(s, x + 1.5, y + 2, Object.assign({}, o, { color: '#E4E8EE', a: .45 * a }));
  fr.text(s, x, y, Object.assign({}, o, { color: gold > 0 ? mix('#15171B', '#F8D893', gold) : '#15171B', a: a, glow: gold > 0 ? 18 * gold : 0, glowColor: '#F8D893', glowA: .8 * gold }));
}

CH.ch3 = function (fr, t) {
  const a = ss(t, 86.9, 88.0) * (1 - ss(t, 105.8, 106.5)); if (a <= 0) return;
  const rise = 70 * (1 - E.out3(seg(t, 86.9, 88.6))), dimS = lerp(1, .55, ss(t, 102.0, 102.8));
  fr.look.under = x => slab(x, a * dimS, rise);
  const top = SY - SH / 2 + rise;
  carve(fr, 'LUDWIG  BOLTZMANN', SX, top + 120, { font: 'latinm', size: 30, track: 5 }, a * dimS, 0);
  carve(fr, '1844 — 1906', SX, top + 162, { font: 'latin', size: 26, track: 4 }, a * dimS, 0);
  fr.line(SX - 120, top + 196, SX + 120, top + 196, { color: '#1A1C21', w: 2, a: .8 * a * dimS });
  /* 公式：S = k . log W，W 和 S 分开画，好让它们各自亮 */
  const fy = top + 300, fo = { font: 'latini', size: 84 }, gW = ss(t, 92.4, 93.0), gS = ss(t, 93.6, 94.2);
  const parts = [['S', gS], [' = k . log ', 0], ['W', gW]], ws = parts.map(p => fr.measure(p[0], fo)), tot = ws.reduce((p, q) => p + q, 0);
  let px = SX - tot / 2; const pos = {};
  parts.forEach((p, i) => { carve(fr, p[0], px, fy, Object.assign({ align: 'l' }, fo), a * dimS, p[1]); pos[p[0].trim() || 'mid'] = px + ws[i] / 2; px += ws[i]; });
  /* 第 18 镜：W 连到尺子上的 10²⁹ */
  const ln = E.io3(seg(t, 93.0, 93.9)) * (1 - ss(t, 101.8, 102.4));
  if (ln > 0) {
    const x0 = pos.W + 30, y0 = fy - 28, x1 = CH.RX - 14, y1 = CH.ry(29), xm = lerp(x0, x1, ln), ym = lerp(y0, y1, E.io3(ln));
    fr.line(x0, y0, xm, ym, { color: CH.GOLD, w: 1.4, a: .7 * a, dash: [7, 6] });
  }
  if (gS > 0) fr.text('熵', pos.S, fy + 70, { font: 'serifr', size: 34, track: 4, color: CH.GOLD, a: gS * a * (1 - ss(t, 101.8, 102.4)) });
  CH.top(fr, '维也纳中央公墓 · 玻尔兹曼墓碑', 'L. BOLTZMANN · 1877', ss(t, 88.2, 88.8) * (1 - ss(t, 91.6, 92.0)));
  CH.top(fr, '"熵"这个词，是克劳修斯 1865 年起的', 'R. CLAUSIUS · ENTROPIE', ss(t, 94.4, 94.9) * (1 - ss(t, 96.4, 96.8)));
  /* 第 19 镜：一位一位地数 */
  const na = ss(t, 96.9, 97.4) * (1 - ss(t, 101.8, 102.4)) * a;
  if (na > 0) {
    const o = { font: 'latin', size: 44 }, w1 = fr.measure('0', o) + 4, x0 = SX - (DIG.length * w1 + 9 * 8) / 2, y = 760;
    const n = Math.floor(30 * E.lin(seg(t, 97.4, 99.6)));
    for (let i = 0; i < DIG.length; i++) {
      const x = x0 + i * w1 + Math.floor(i / 3) * 8 + (i >= 0 ? 0 : 0), on = i < n;
      fr.text(DIG[i], x + w1 / 2, y, { font: 'latin', size: 44, color: on ? '#94FDFF' : CH.INK2, a: na * (on ? 1 : .55) });
    }
    fr.text(n + ' 位', x0 - 30, y, { font: 'serifr', size: 30, color: '#94FDFF', align: 'r', a: na * ss(t, 97.4, 97.6) });
    const la = ss(t, 99.9, 100.4) * na;
    fr.text('log₁₀ W ≈ 29.0', SX + 330, y - 62, { font: 'latini', size: 40, color: CH.GOLD, a: la });
    for (let i = 0; i < 30; i++) fr.sfx(+(97.4 + (i + 1) * 2.2 / 30).toFixed(2), 'tick', { pitch: i % 7, gain: .28 });
  }
  fr.sfx(87.0, 'chord', { root: 3, gain: .6 }); fr.sfx(92.4, 'shimmer', { gain: .5 });
};
})();
