// 界面：任务栏、星级、金币、时速、提示、横幅、小地图与大地图。
const $ = (s) => document.querySelector(s);

export function createHUD(world) {
  const el = {
    mission: $('#mission'), mTitle: $('#mission .title'), mText: $('#mission .text'), timer: $('#timer'),
    stars: $('#stars'), money: $('#money'), speed: $('#speed'), toast: $('#toast'), prompt: $('#prompt'),
    banner: $('#banner'), mini: $('#minimap'), big: $('#bigmap'), bigCanvas: $('#bigmap canvas'), flash: $('#flash'),
  };
  // 静态底图：1 m = S 像素
  const [x0, x1, y0, y1] = world.extent, S = 1.2;
  const base = document.createElement('canvas');
  base.width = Math.round((x1 - x0) * S); base.height = Math.round((y1 - y0) * S);
  const P = (p) => [(p[0] - x0) * S, (y1 - p[1]) * S];
  {
    const c = base.getContext('2d');
    c.fillStyle = '#c9d6bd'; c.fillRect(0, 0, base.width, base.height);
    const poly = (rings, fill) => { c.beginPath(); for (const r of rings) r.forEach((p, i) => { const [x, y] = P(p); i ? c.lineTo(x, y) : c.moveTo(x, y); }); c.fillStyle = fill; c.fill('evenodd'); };
    c.beginPath(); world.campus.forEach((p, i) => { const [x, y] = P(p); i ? c.lineTo(x, y) : c.moveTo(x, y); }); c.closePath();
    c.fillStyle = '#d9e4cc'; c.fill();
    for (const p of world.pitches) poly(p.rings, p.sport === 'athletics' || p.kind === 'track' ? '#d88a6f' : '#8fc08a');
    for (const w of world.water) poly(w.rings, '#7fb6e8');
    c.lineCap = c.lineJoin = 'round';
    for (const pass of [0, 1]) for (const r of world.roads) {
      if (!r.drive && pass === 0) continue;
      c.beginPath(); r.pts.forEach((p, i) => { const [x, y] = P(p); i ? c.lineTo(x, y) : c.moveTo(x, y); });
      c.strokeStyle = r.drive ? (pass ? '#fbfbf7' : '#9b9b9b') : '#efe4c8';
      c.lineWidth = r.drive ? (r.width + (pass ? 0 : 2)) * S : 1.6 * S; c.stroke();
    }
    for (const b of world.buildings) poly(b.rings, b.campus ? '#8f97a6' : '#b3b6bb');
    c.strokeStyle = '#4c6b3c'; c.lineWidth = 2; c.setLineDash([6, 4]);
    c.beginPath(); world.campus.forEach((p, i) => { const [x, y] = P(p); i ? c.lineTo(x, y) : c.moveTo(x, y); }); c.closePath(); c.stroke();
    c.setLineDash([]);
    c.textAlign = 'center'; c.lineJoin = 'round';
    for (const b of world.buildings) if (b.campus && b.name) {
      const r = b.rings[0]; let sx = 0, sy = 0; for (const p of r) { sx += p[0]; sy += p[1]; }
      const [x, y] = P([sx / r.length, sy / r.length]), small = /^[东南中]\d/.test(b.name);
      c.font = `bold ${small ? 15 : 19}px sans-serif`;
      c.lineWidth = 4; c.strokeStyle = 'rgba(255,255,255,.85)'; c.strokeText(b.name, x, y + 6);
      c.fillStyle = small ? '#4a5160' : '#1d2530'; c.fillText(b.name, x, y + 6);
    }
  }

  let toastT = 0, bannerT = 0;
  const hud = {
    setMission(title, text) { el.mission.hidden = !title; el.mTitle.textContent = title || ''; el.mText.textContent = text || ''; },
    setTimer(sec) { el.timer.hidden = sec == null; if (sec != null) { const s = Math.max(0, Math.ceil(sec)); el.timer.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; el.timer.classList.toggle('low', s <= 15); } },
    setStars(n, flash) { el.stars.innerHTML = [0, 1, 2].map((i) => `<i class="${i < n ? 'on' : ''}">★</i>`).join(''); el.stars.classList.toggle('flash', !!flash && n > 0); },
    setMoney(n) { el.money.textContent = '¥' + n; },
    setSpeed(kmh) { el.speed.hidden = kmh == null; if (kmh != null) el.speed.innerHTML = `${Math.round(Math.abs(kmh))}<small>km/h</small>`; },
    toast(text, ms = 2600) { el.toast.textContent = text; el.toast.classList.add('show'); toastT = ms / 1000; },
    prompt(text) { el.prompt.hidden = !text; if (text) el.prompt.textContent = text; },
    banner(title, sub, kind = 'ok', ms = 3500) { el.banner.className = 'show ' + kind; el.banner.innerHTML = `<b>${title}</b><span>${sub || ''}</span>`; bannerT = ms / 1000; },
    flash() { el.flash.classList.remove('go'); void el.flash.offsetWidth; el.flash.classList.add('go'); },
    tick(dt) {
      if (toastT > 0 && (toastT -= dt) <= 0) el.toast.classList.remove('show');
      if (bannerT > 0 && (bannerT -= dt) <= 0) el.banner.className = '';
    },
    get bigOpen() { return !el.big.hidden; },
    toggleBig(v) { el.big.hidden = v === undefined ? !el.big.hidden : !v; },
    // m: {x, y, yaw, heading, target, marks:[{x,y,kind}]}
    drawMaps(m) {
      drawMini(el.mini, m);
      if (!el.big.hidden) drawBig(el.bigCanvas, m);
    },
  };

  function marker(c, x, y, kind, t) {
    const col = { target: '#ffd21f', mission: '#2f8cff', patrol: Math.floor(t * 6) % 2 ? '#ff3030' : '#3060ff', rival: '#ff8c1a', npc: '#ffffff' }[kind] || '#fff';
    c.beginPath(); c.arc(x, y, kind === 'target' || kind === 'mission' ? 6 : 4.5, 0, 7); c.fillStyle = col; c.fill();
    c.lineWidth = 1.5; c.strokeStyle = '#1b1b1b'; c.stroke();
    if (kind === 'mission') { c.fillStyle = '#fff'; c.font = 'bold 9px sans-serif'; c.textAlign = 'center'; c.fillText('!', x, y + 3); }
  }
  function drawMini(cv, m) {
    const dpr = Math.min(2, devicePixelRatio || 1), W = cv.clientWidth;
    if (cv.width !== W * dpr) { cv.width = cv.height = W * dpr; }
    const c = cv.getContext('2d'), R = W / 2, scale = 0.55;          // 小地图 1 m = 0.55 px（半径约 150 m）
    c.setTransform(dpr, 0, 0, dpr, 0, 0); c.clearRect(0, 0, W, W);
    c.save(); c.beginPath(); c.arc(R, R, R - 2, 0, 7); c.clip();
    c.fillStyle = '#c9d6bd'; c.fillRect(0, 0, W, W);
    c.translate(R, R); c.rotate(m.yaw - Math.PI / 2); c.scale(scale / S, scale / S);
    const [px, py] = P([m.x, m.y]); c.drawImage(base, -px, -py);
    c.restore();
    // 标记（屏幕坐标：随视角旋转）
    const t = performance.now() / 1000, cs = Math.cos(m.yaw - Math.PI / 2), sn = Math.sin(m.yaw - Math.PI / 2);
    const scr = (x, y) => { const dx = (x - m.x) * scale, dy = -(y - m.y) * scale; return [R + dx * cs - dy * sn, R + dx * sn + dy * cs]; };
    for (const k of m.marks) {
      let [sx, sy] = scr(k.x, k.y); const d = Math.hypot(sx - R, sy - R);
      if (d > R - 9) { if (k.kind !== 'target' && k.kind !== 'mission') continue; sx = R + ((sx - R) / d) * (R - 9); sy = R + ((sy - R) / d) * (R - 9); }
      marker(c, sx, sy, k.kind, t);
    }
    // 玩家箭头
    c.save(); c.translate(R, R); c.rotate(-(m.heading - m.yaw));
    c.beginPath(); c.moveTo(0, -9); c.lineTo(6.5, 7); c.lineTo(0, 3.5); c.lineTo(-6.5, 7); c.closePath();
    c.fillStyle = '#ff4757'; c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 1.5; c.stroke(); c.restore();
    c.beginPath(); c.arc(R, R, R - 2, 0, 7); c.lineWidth = 3; c.strokeStyle = 'rgba(20,24,30,.85)'; c.stroke();
    c.fillStyle = '#fff'; c.font = 'bold 11px sans-serif'; c.textAlign = 'center';
    const north = scr(m.x, m.y + 1000); const dn = Math.hypot(north[0] - R, north[1] - R);
    c.fillText('北', R + ((north[0] - R) / dn) * (R - 12), R + ((north[1] - R) / dn) * (R - 12) + 4);
  }
  function drawBig(cv, m) {
    const dpr = Math.min(2, devicePixelRatio || 1), W = cv.clientWidth, H = cv.clientHeight;
    if (cv.width !== W * dpr || cv.height !== H * dpr) { cv.width = W * dpr; cv.height = H * dpr; }
    const c = cv.getContext('2d'); c.setTransform(dpr, 0, 0, dpr, 0, 0);
    const k = Math.min(W / base.width, H / base.height), ox = (W - base.width * k) / 2, oy = (H - base.height * k) / 2;
    c.fillStyle = '#1c2026'; c.fillRect(0, 0, W, H); c.drawImage(base, ox, oy, base.width * k, base.height * k);
    const scr = (x, y) => { const [a, b] = P([x, y]); return [ox + a * k, oy + b * k]; };
    const t = performance.now() / 1000;
    for (const mk of m.marks) { const [sx, sy] = scr(mk.x, mk.y); marker(c, sx, sy, mk.kind, t); }
    const [sx, sy] = scr(m.x, m.y);
    c.save(); c.translate(sx, sy); c.rotate(-m.heading + Math.PI / 2);
    c.beginPath(); c.moveTo(0, -10); c.lineTo(7, 8); c.lineTo(0, 4); c.lineTo(-7, 8); c.closePath();
    c.fillStyle = '#ff4757'; c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 2; c.stroke(); c.restore();
  }
  return hud;
}
