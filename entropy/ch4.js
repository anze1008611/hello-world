/* 04 冷（106.6–128s）
 * 第 21 镜 剖开的冰箱：冷冻格里乱跑的水分子排成整齐的冰格 / 第 22 镜 背后的散热管变红，热气里的小球乱飞进屋 /
 * 第 23 镜 一个人的背影，一碗饭里排得整整齐齐的米粒进了身体，身上散出一圈热 / 第 24 镜 薛定谔的原话。
 * 事实：冰箱靠压缩机把热从里面搬到背后的冷凝管散掉，屋里增加的熵大于冰箱里减少的熵（热力学第二定律）；
 *   E. Schrödinger, What is Life?, 1944, 第 6 章："What an organism feeds upon is negative entropy."
 * 示意：尺子上"冰箱里""屋里"两个点只表示升降方向，不是算出来的数。 */
(function () {
'use strict';
const { clamp, lerp, seg, ss, E, hash, rng, rgba, mix } = VK;
const CH = window.CH;
const FX = 640, FY = 445, FW = 360, FH = 620;              // 冰箱
const ZX = FX, ZY = FY - FH / 2 + 120, ZW = 280, ZH = 170;  // 冷冻格

function fridge(x, a, heat) {
  if (a <= .003) return;
  const l = FX - FW / 2, tp = FY - FH / 2;
  x.save(); x.globalAlpha = a;
  const g = x.createLinearGradient(l, 0, l + FW, 0); g.addColorStop(0, '#8D98A3'); g.addColorStop(.3, '#B4BEC7'); g.addColorStop(1, '#5E6873');
  x.fillStyle = g; rr(x, l, tp, FW, FH, 22); x.fill();
  /* 剖开的两格：冷冻格、冷藏格 */
  x.fillStyle = '#0D1C2A'; rr(x, ZX - ZW / 2 - 20, ZY - ZH / 2 - 20, ZW + 40, ZH + 40, 10); x.fill();
  x.fillStyle = '#132636'; rr(x, l + 20, tp + 290, FW - 40, FH - 320, 10); x.fill();
  x.strokeStyle = 'rgba(160,200,220,.18)'; x.lineWidth = 2; [400, 480, 560].forEach(y => { x.beginPath(); x.moveTo(l + 26, tp + y); x.lineTo(l + FW - 26, tp + y); x.stroke(); });
  x.fillStyle = '#3C4550'; x.fillRect(l + FW - 46, tp + 300, 10, 120);                       // 把手
  /* 霜 */
  const fg = x.createLinearGradient(0, ZY - ZH / 2 - 20, 0, ZY - ZH / 2 + 30); fg.addColorStop(0, 'rgba(210,240,255,.35)'); fg.addColorStop(1, 'rgba(210,240,255,0)'); x.fillStyle = fg; x.fillRect(ZX - ZW / 2 - 20, ZY - ZH / 2 - 20, ZW + 40, 50);
  /* 背后的散热管：之字形 */
  const cx0 = l + FW + 18, pts = []; for (let i = 0; i <= 12; i++) pts.push([cx0 + (i % 2 ? 46 : 0), tp + 40 + i * 46]);
  x.lineWidth = 7; x.lineJoin = 'round'; x.strokeStyle = mix('#4A525C', '#FF6A55', heat);
  if (heat > 0) { x.shadowColor = rgba('#FF4F3A', .9 * heat); x.shadowBlur = 22 * heat; }
  x.beginPath(); pts.forEach((p, i) => i ? x.lineTo(p[0], p[1]) : x.moveTo(p[0], p[1])); x.stroke();
  x.restore();
}
function rr(x, l, t, w, h, r) { x.beginPath(); x.moveTo(l + r, t); x.arcTo(l + w, t, l + w, t + h, r); x.arcTo(l + w, t + h, l, t + h, r); x.arcTo(l, t + h, l, t, r); x.arcTo(l, t, l + w, t, r); x.closePath(); }

/* 冷冻格里的 30 个水分子：先乱跑，后排成 6×5 的冰格 */
const WM = Array.from({ length: 30 }, (_, i) => ({ x: (hash(i * 3.3) - .5) * (ZW - 30), y: (hash(i * 5.1 + 2) - .5) * (ZH - 30), ph: hash(i * 7.7) * 6.28, w: 2 + 3 * hash(i * 1.9),
  gx: ((i % 6) - 2.5) * 42, gy: (Math.floor(i / 6) - 2) * 30 }));
/* 热气里的小球：从散热管出发，向右上乱飞 */
const HEAT = Array.from({ length: 70 }, (_, i) => { const r = rng(300 + i); return { t0: 112.6 + r() * 4.2, y0: -250 + r() * 520, vx: 90 + 120 * r(), vy: -20 - 50 * r(), ph: r() * 6.28 }; });
/* 第 23 镜：米粒排成整齐的一碗，再一颗颗飞进身体 */
const RICE = Array.from({ length: 36 }, (_, i) => ({ x: ((i % 9) - 4) * 15, y: -Math.floor(i / 9) * 11 + (Math.abs((i % 9) - 4) * 2.4), t0: 118.8 + hash(i * 2.2) * 1.6 }));
const WARM = Array.from({ length: 90 }, (_, i) => { const r = rng(900 + i); return { t0: 119.4 + r() * 2.6, an: -Math.PI / 2 + (r() - .5) * 3.2, sp: 110 + 140 * r(), ph: r() * 6.28 }; });

CH.ch4 = function (fr, t) {
  const a = ss(t, 106.8, 107.6) * (1 - ss(t, 127.4, 128.1)); if (a <= 0) return;
  const heat = ss(t, 112.3, 113.2) * (1 - ss(t, 117.4, 118.4) * .6);
  const shift = E.io3(seg(t, 117.4, 118.6)), fa = a * lerp(1, .22, shift) * (1 - ss(t, 122.2, 122.8));
  const quote = ss(t, 122.4, 123.0);
  fr.look.under = x => { x.save(); x.translate(-260 * shift, 0); fridge(x, fa, heat); x.restore(); };
  /* 冷冻格里的分子 */
  const ice = E.io3(seg(t, 108.4, 110.4));
  fr.g({ at: [-260 * shift, 0] }, () => {
    WM.forEach((m, i) => {
      const jit = 1 - ice, lt = t - 106;
      const x = lerp(m.x + 14 * Math.sin(lt * m.w + m.ph), m.gx, ice), y = lerp(m.y + 12 * Math.cos(lt * m.w * 1.2 + m.ph), m.gy, ice);
      CH.ball(fr.x, ZX + x, ZY + y, 11, mix('#4E9DB8', '#BFF4FF', ice), fa);
    });
    if (ice > 0) fr.g({ a: ice * fa * .5 }, () => { for (let c = 0; c < 6; c++) fr.line(ZX + (c - 2.5) * 42, ZY - 62, ZX + (c - 2.5) * 42, ZY + 62, { color: '#BFF4FF', w: 1, a: .5 }); for (let r = 0; r < 5; r++) fr.line(ZX - 110, ZY + (r - 2) * 30, ZX + 110, ZY + (r - 2) * 30, { color: '#BFF4FF', w: 1, a: .5 }); });
    /* 热气 */
    HEAT.forEach(h => { const d = t - h.t0; if (d < 0 || d > 4) return; const x = FX + FW / 2 + 70 + h.vx * d + 18 * Math.sin(d * 5 + h.ph), y = FY + h.y0 + h.vy * d + 16 * Math.cos(d * 4 + h.ph);
      CH.ball(fr.x, x, y, 8, '#FF6A55', fa * ss(d, 0, .3) * (1 - ss(d, 3, 4))); });
  });
  CH.top(fr, '屋里升起的熵 ＞ 冰箱里降掉的熵', 'SECOND LAW', ss(t, 114.4, 114.9) * (1 - ss(t, 116.8, 117.3)));
  fr.sfx(107.0, 'chord', { root: -2, gain: .6 }); fr.sfx(110.4, 'shimmer', { gain: .4 }); fr.sfx(112.4, 'rise', { dur: 3, gain: .3 });
  /* 第 23 镜：一个人的背影 + 一碗饭 */
  const pa = a * ss(t, 117.8, 118.6) * (1 - ss(t, 122.2, 122.8));
  if (pa > 0) {
    const px = 1080, py = 520;
    fr.look.under = (x0 => x => { x0(x); person(x, px, py, pa, ss(t, 119.6, 121.0)); })(fr.look.under);
    const bx = 820, by = 690;
    fr.g({ a: pa }, () => {
      fr.path(`M ${bx - 90} ${by - 10} Q ${bx} ${by + 90} ${bx + 90} ${by - 10} Z`, { fill: '#C9D4DC', color: '#EAF2F7', w: 2 });
      RICE.forEach(r => { const u = E.in2(seg(t, r.t0, r.t0 + .7)); if (u >= 1) return;
        const x = lerp(bx + r.x, px - 10, u), y = lerp(by - 16 + r.y, py - 40, u) - 120 * Math.sin(Math.PI * u);
        fr.ellipse(x, y, 6, 3.4, { fill: '#FFFBEF', a: 1 - ss(u, .8, 1) }); });
    });
    WARM.forEach(w => { const d = t - w.t0; if (d < 0 || d > 2.6) return; const r = 150 + w.sp * d;
      CH.ball(fr.x, px + r * Math.cos(w.an) + 10 * Math.sin(d * 6 + w.ph), py - 40 + r * Math.sin(w.an) * .9, 7, '#FFB07A', pa * ss(d, 0, .3) * (1 - ss(d, 1.8, 2.6))); });
    fr.sfx(118.8, 'tick', { pitch: 5, gain: .4 }); fr.sfx(119.6, 'bloom', { gain: .5 });
  }
  /* 第 24 镜：引文卡 */
  if (quote > 0) {
    const qa = quote * a, s = 'What an organism feeds upon is negative entropy.', n = Math.floor(s.length * seg(t, 123.0, 125.0));
    fr.text(s.slice(0, n), 960, 400, { font: 'type', size: 44, color: '#F8F9F8', a: qa });
    fr.text('生物赖以为生的，是负熵。', 960, 480, { font: 'serifr', size: 40, track: 8, color: CH.GOLD, a: qa * ss(t, 125.2, 125.8) });
    fr.text('E. SCHRÖDINGER  ·  WHAT IS LIFE?  ·  1944', 960, 560, { font: 'mono', size: 17, track: 5, color: '#879399', a: qa * ss(t, 125.6, 126.2) });
    for (let i = 0; i < 24; i++) fr.sfx(+(123.0 + i * 2 / 24).toFixed(2), 'tick', { pitch: 6, gain: .15 });
  }
};
/* 背影：头 + 肩 + 一圈暖色的边光；heat 时身上发出暖光 */
function person(x, cx, cy, a, heat) {
  x.save(); x.globalAlpha = a;
  const gl = x.createRadialGradient(cx, cy - 40, 40, cx, cy - 40, 360); gl.addColorStop(0, rgba('#FF9A5A', .28 * heat)); gl.addColorStop(1, 'rgba(255,154,90,0)'); x.fillStyle = gl; x.fillRect(cx - 400, cy - 440, 800, 800);
  x.fillStyle = '#1C1513';
  x.beginPath(); x.ellipse(cx, cy - 200, 66, 78, 0, 0, 6.2832); x.fill();
  x.beginPath(); x.moveTo(cx - 40, cy - 130); x.quadraticCurveTo(cx - 170, cy - 110, cx - 190, cy + 20); x.lineTo(cx - 210, cy + 300); x.lineTo(cx + 210, cy + 300); x.lineTo(cx + 190, cy + 20); x.quadraticCurveTo(cx + 170, cy - 110, cx + 40, cy - 130); x.closePath(); x.fill();
  x.strokeStyle = rgba('#FFB07A', .35 + .4 * heat); x.lineWidth = 3; x.stroke(); x.beginPath(); x.ellipse(cx, cy - 200, 66, 78, 0, 0, 6.2832); x.stroke();
  x.restore();
}
})();
