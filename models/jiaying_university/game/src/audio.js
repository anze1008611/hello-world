// 音效：全部用 WebAudio 实时合成（引擎、警笛、喇叭、碰撞、快门、提示音）。需在用户手势后 start()。
export function createAudio() {
  let ctx = null, master, engine, engGain, engFilter, siren, sirenGain, muted = false;
  const A = {
    start() {
      if (ctx) { if (ctx.state === 'suspended') ctx.resume(); return; }
      const AC = globalThis.AudioContext || globalThis.webkitAudioContext; if (!AC) return;
      ctx = new AC(); master = ctx.createGain(); master.gain.value = muted ? 0 : 0.5; master.connect(ctx.destination);
      engine = ctx.createOscillator(); engine.type = 'sawtooth'; engine.frequency.value = 40;
      engFilter = ctx.createBiquadFilter(); engFilter.type = 'lowpass'; engFilter.frequency.value = 400;
      engGain = ctx.createGain(); engGain.gain.value = 0;
      engine.connect(engFilter).connect(engGain).connect(master); engine.start();
      siren = ctx.createOscillator(); siren.type = 'square'; siren.frequency.value = 700;
      const sf = ctx.createBiquadFilter(); sf.type = 'lowpass'; sf.frequency.value = 1800;
      sirenGain = ctx.createGain(); sirenGain.gain.value = 0;
      siren.connect(sf).connect(sirenGain).connect(master); siren.start();
    },
    get muted() { return muted; },
    setMuted(m) { muted = m; if (master) master.gain.value = m ? 0 : 0.5; },
    // ratio：0–1 速度比例；on：是否在驾驶；electric：小电驴/观光车（更安静、更高频）
    engine(on, ratio, electric) {
      if (!ctx) return; const t = ctx.currentTime;
      engGain.gain.setTargetAtTime(on ? (electric ? 0.05 : 0.11) : 0, t, 0.1);
      engine.frequency.setTargetAtTime(electric ? 160 + ratio * 420 : 38 + ratio * 110, t, 0.08);
      engFilter.frequency.setTargetAtTime(electric ? 900 : 300 + ratio * 900, t, 0.1);
    },
    siren(level) {           // level：0 关；0–1 音量（按距离）
      if (!ctx) return; const t = ctx.currentTime;
      sirenGain.gain.setTargetAtTime(level * 0.09, t, 0.15);
      siren.frequency.setValueAtTime(Math.floor(t * 2.2) % 2 ? 620 : 860, t);
    },
    tone(freq, dur = 0.12, type = 'sine', vol = 0.25, when = 0) {
      if (!ctx) return; const t = ctx.currentTime + when, o = ctx.createOscillator(), g = ctx.createGain();
      o.type = type; o.frequency.value = freq; g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
      o.connect(g).connect(master); o.start(t); o.stop(t + dur + 0.02);
    },
    noise(dur = 0.25, vol = 0.4, freq = 900) {
      if (!ctx) return; const n = ctx.createBuffer(1, ctx.sampleRate * dur, ctx.sampleRate), d = n.getChannelData(0);
      for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 2;
      const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
      s.buffer = n; f.type = 'lowpass'; f.frequency.value = freq; g.gain.value = vol;
      s.connect(f).connect(g).connect(master); s.start();
    },
    horn() { A.tone(392, 0.35, 'square', 0.12); A.tone(494, 0.35, 'square', 0.1); },
    crash(k) { A.noise(0.3, Math.min(0.8, 0.2 + k * 0.05), 600); },
    shutter() { A.noise(0.06, 0.5, 4000); A.tone(1800, 0.04, 'square', 0.08, 0.07); },
    beep() { A.tone(880, 0.1); A.tone(1320, 0.14, 'sine', 0.2, 0.09); },
    success() { [523, 659, 784, 1047].forEach((f, i) => A.tone(f, 0.22, 'triangle', 0.22, i * 0.11)); },
    fail() { [392, 330, 262].forEach((f, i) => A.tone(f, 0.3, 'triangle', 0.22, i * 0.16)); },
    star() { A.tone(660, 0.12, 'square', 0.12); A.tone(520, 0.18, 'square', 0.12, 0.12); },
  };
  return A;
}
