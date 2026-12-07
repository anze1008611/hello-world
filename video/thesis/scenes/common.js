// 开题汇报视频的公共逻辑：章节标签、定时字幕、场景淡入淡出、渲染约定。
// 用法：
//   const tl = makeScene({ no: '02', name: '研究区概况', duration: 16,
//                          captions: [[0.5, 5, '第一句字幕'], [5, 10, '第二句']] });
//   tl.from(...)   // 在返回的 GSAP 时间轴上继续添加动画
//   finishScene(tl, { render(){...} })   // 可选 render 钩子：每次跳帧后调用（用于 WebGL）
// 旁白版：?narrated=1 时载入 narration.js，用其中的时长与字幕替换场景自带的设置
if (new URLSearchParams(location.search).has('narrated')) document.write('<script src="narration.js"><\/script>');

window.makeScene = function ({ no, name, duration, captions = [] }) {
  const key = location.pathname.split('/').pop().replace('.html', '');
  const nar = window.NARRATION && window.NARRATION[key];
  if (nar) { duration = nar.dur; captions = nar.caps; }
  const stage = document.querySelector('.stage');
  if (name) {
    const s = document.createElement('div');
    s.className = 'section';
    s.innerHTML = `<span class="no">${no || ''}</span><span class="name">${name}</span>`;
    stage.appendChild(s);
  }
  const bar = document.createElement('div');
  bar.className = 'caption-bar';
  stage.appendChild(bar);

  const tl = gsap.timeline({ paused: true });
  tl.fromTo(stage, { opacity: 0 }, { opacity: 1, duration: 0.6, ease: 'power1.out' }, 0);
  if (name) tl.from('.section', { x: -40, opacity: 0, duration: 0.7, ease: 'power3.out' }, 0.2);
  for (const [t0, t1, text] of captions) {
    const c = document.createElement('div');
    c.className = 'caption';
    c.textContent = text;
    bar.appendChild(c);
    tl.to(c, { opacity: 1, duration: 0.25 }, t0).to(c, { opacity: 0, duration: 0.25 }, t1 - 0.25);
  }
  tl.to(stage, { opacity: 0, duration: 0.6, ease: 'power2.in' }, duration - 0.6);
  tl.__duration = duration;
  return tl;
};

window.finishScene = function (tl, hooks = {}) {
  window.__duration = tl.__duration;
  window.__seek = (t) => { tl.seek(t, false); if (hooks.render) hooks.render(t); };
  window.__seek(0);
  const q = new URLSearchParams(location.search);
  if (!q.has('render')) {
    const t0 = performance.now();
    const loop = () => {
      const t = (performance.now() - t0) / 1000;
      window.__seek(Math.min(t, tl.__duration));
      if (t < tl.__duration) requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }
};
