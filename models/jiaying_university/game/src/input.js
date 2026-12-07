// 输入：键盘鼠标与触屏（虚拟摇杆 + 按钮）。poll() 返回本帧的持续量与一次性动作。
export function createInput(canvas, touchRoot) {
  const keys = new Set(), once = new Set();
  const look = { dx: 0, dy: 0, zoom: 0 };
  const touch = { jx: 0, jy: 0, brake: false, run: false };
  const keyAct = { KeyF: 'use', KeyE: 'start', Enter: 'start', KeyC: 'photo', KeyH: 'horn', KeyM: 'map', Escape: 'pause', KeyP: 'pause' };
  addEventListener('keydown', (e) => {
    if (e.repeat) { keys.add(e.code); return; }
    keys.add(e.code);
    if (keyAct[e.code]) once.add(keyAct[e.code]);
    if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault();
  });
  addEventListener('keyup', (e) => keys.delete(e.code));
  addEventListener('blur', () => keys.clear());

  // 鼠标拖动转视角、滚轮缩放
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => { if (e.pointerType === 'mouse') { drag = { x: e.clientX, y: e.clientY }; canvas.setPointerCapture(e.pointerId); } });
  canvas.addEventListener('pointermove', (e) => { if (drag && e.pointerType === 'mouse') { look.dx += e.clientX - drag.x; look.dy += e.clientY - drag.y; drag = { x: e.clientX, y: e.clientY }; } });
  canvas.addEventListener('pointerup', () => { drag = null; });
  canvas.addEventListener('wheel', (e) => { look.zoom += e.deltaY; e.preventDefault(); }, { passive: false });

  // 触屏
  const stick = touchRoot.querySelector('.stick'), knob = touchRoot.querySelector('.knob');
  let stickId = null, lookId = null, lookLast = null, center = null;
  const R = 55;
  const setStick = (x, y) => {
    let dx = x - center.x, dy = y - center.y; const L = Math.hypot(dx, dy);
    if (L > R) { dx *= R / L; dy *= R / L; }
    knob.style.transform = `translate(${dx}px, ${dy}px)`;
    touch.jx = dx / R; touch.jy = -dy / R;
  };
  touchRoot.addEventListener('touchstart', (e) => {
    for (const t of e.changedTouches) {
      const btn = t.target.closest('[data-act]');
      if (btn) {
        const a = btn.dataset.act; btn.classList.add('on');
        if (a === 'brake') touch.brake = true; else if (a === 'run') touch.run = !touch.run; else once.add(a);
        continue;
      }
      if (t.clientX < innerWidth * 0.45 && stickId === null) {
        stickId = t.identifier;
        const r = stick.getBoundingClientRect(); center = { x: r.left + r.width / 2, y: r.top + r.height / 2 };
        setStick(t.clientX, t.clientY);
      } else if (lookId === null) { lookId = t.identifier; lookLast = { x: t.clientX, y: t.clientY }; }
    }
    e.preventDefault();
  }, { passive: false });
  touchRoot.addEventListener('touchmove', (e) => {
    for (const t of e.changedTouches) {
      if (t.identifier === stickId) setStick(t.clientX, t.clientY);
      else if (t.identifier === lookId) { look.dx += (t.clientX - lookLast.x) * 1.4; look.dy += (t.clientY - lookLast.y) * 1.4; lookLast = { x: t.clientX, y: t.clientY }; }
    }
    e.preventDefault();
  }, { passive: false });
  const end = (e) => {
    for (const t of e.changedTouches) {
      const btn = t.target.closest('[data-act]');
      if (btn) { btn.classList.remove('on'); if (btn.dataset.act === 'brake') touch.brake = false; }
      if (t.identifier === stickId) { stickId = null; touch.jx = touch.jy = 0; knob.style.transform = ''; }
      if (t.identifier === lookId) lookId = null;
    }
  };
  touchRoot.addEventListener('touchend', end); touchRoot.addEventListener('touchcancel', end);

  const k = (...c) => c.some((x) => keys.has(x)) ? 1 : 0;
  return {
    keys, touch,
    poll() {
      const fwd = k('KeyW', 'ArrowUp') - k('KeyS', 'ArrowDown'), side = k('KeyD', 'ArrowRight') - k('KeyA', 'ArrowLeft');
      const out = {
        mx: side || touch.jx, my: fwd || touch.jy,
        run: k('ShiftLeft', 'ShiftRight') === 1 || touch.run || Math.hypot(touch.jx, touch.jy) > 0.95,
        throttle: fwd || touch.jy, steer: -(side || touch.jx), handbrake: keys.has('Space') || touch.brake,
        look: { ...look }, act: new Set(once),
      };
      look.dx = look.dy = look.zoom = 0; once.clear();
      return out;
    },
    press: (a) => once.add(a),
  };
}
