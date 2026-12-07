// 阳明公园三维模型：地形 + OSM 要素（天梯、博物馆、雕像、园路、公园边界）。
// 由独立模型页（index.html）和交互式汇报页共用；用 esbuild 打包成 park3d.bundle.js（全局变量 Park3D）。
//
// const viewer = Park3D.createParkViewer(容器元素, { data: window.PARK, textures: { map, sat }, onSelect });
// viewer.setTexture('map' | 'sat') / setExag(倍数) / flyTo('overview' | 'steps' | 'museum') /
// setLabels(bool) / exportGLB() → Promise<ArrayBuffer> / resize() / dispose()
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

// 尺寸未知、按示意设定的参数（在信息面板中注明“假设”）
const ASSUME = { buildingHeight: 12, stepWidth: 3, statueHeight: 6 };

export function createParkViewer(el, { data: D, textures, onSelect = () => {}, interactive = true }) {
  const W = (D.cols - 1) * D.step, H = (D.rows - 1) * D.step;
  const base = Math.floor(D.min) - 5;
  // 本地米制坐标（x 东、y 北，原点西南角）→ 场景坐标（x 东、z 南，原点居中）
  const toV = (x, y, h) => new THREE.Vector3(x - W / 2, h - base, -(y - H / 2));
  const hAt = (x, y) => {                            // 网格双线性插值
    const c = Math.min(Math.max(x / D.step, 0), D.cols - 1.001);
    const r = Math.min(Math.max((H - y) / D.step, 0), D.rows - 1.001);   // 网格行 0 在北
    const i = Math.floor(r), j = Math.floor(c), fr = r - i, fc = c - j, n = D.cols, h = D.heights;
    return h[i * n + j] * (1 - fc) * (1 - fr) + h[i * n + j + 1] * fc * (1 - fr) +
           h[(i + 1) * n + j] * (1 - fc) * fr + h[(i + 1) * n + j + 1] * fc * fr;
  };

  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  el.appendChild(renderer.domElement);
  Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%' });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#cfdbe6');
  scene.fog = new THREE.Fog('#cfdbe6', 1800, 4200);
  scene.add(new THREE.HemisphereLight('#ffffff', '#5a6650', 1.5));
  const sun = new THREE.DirectionalLight('#fff4e0', 2.0);
  sun.position.set(-600, 900, -300);
  scene.add(sun);

  const model = new THREE.Group();
  model.name = 'YangmingPark';
  scene.add(model);

  // ---- 地形 ----
  const loader = new THREE.TextureLoader();
  const tex = {};
  for (const k of ['map', 'sat']) {
    tex[k] = loader.load(textures[k]);
    tex[k].colorSpace = THREE.SRGBColorSpace;
    tex[k].anisotropy = 8;
  }
  const tg = new THREE.PlaneGeometry(W, H, D.cols - 1, D.rows - 1);
  tg.rotateX(-Math.PI / 2);
  const tp = tg.attributes.position;
  for (let i = 0; i < tp.count; i++) tp.setY(i, D.heights[i] - base);
  tg.computeVertexNormals();
  const terrainMat = new THREE.MeshStandardMaterial({ map: tex.map, roughness: 1 });
  const terrain = new THREE.Mesh(tg, terrainMat);
  terrain.name = 'Terrain';
  model.add(terrain);
  // 四周裙边，让模型看起来像一块完整的地形沙盘
  const skirt = [];
  const edge = (pts) => {
    const g = new THREE.BufferGeometry(), v = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const [a, b] = [pts[i], pts[i + 1]];
      v.push(a.x, a.y, a.z, b.x, b.y, b.z, b.x, 0, b.z, a.x, a.y, a.z, b.x, 0, b.z, a.x, 0, a.z);
    }
    g.setAttribute('position', new THREE.Float32BufferAttribute(v, 3));
    g.computeVertexNormals();
    skirt.push(g);
  };
  const vx = (r, c) => new THREE.Vector3(tp.getX(r * D.cols + c), tp.getY(r * D.cols + c), tp.getZ(r * D.cols + c));
  const lastR = D.rows - 1, lastC = D.cols - 1;
  edge([...Array(D.cols).keys()].map((c) => vx(0, c)).reverse());
  edge([...Array(D.cols).keys()].map((c) => vx(lastR, c)));
  edge([...Array(D.rows).keys()].map((r) => vx(r, 0)));
  edge([...Array(D.rows).keys()].map((r) => vx(r, lastC)).reverse());
  const skirtMesh = new THREE.Mesh(mergeGeometries(skirt), new THREE.MeshStandardMaterial({ color: '#7a6a55', roughness: 1, side: THREE.DoubleSide }));
  skirtMesh.name = 'TerrainSkirt';
  model.add(skirtMesh);

  const pickable = [];
  const feats = D.features;
  const named = (kind, name) => feats.find((f) => f.kind === kind && (!name || f.name.includes(name)));
  const centroid = (pts) => pts.reduce((a, p) => [a[0] + p[0] / pts.length, a[1] + p[1] / pts.length], [0, 0]);
  const length2d = (pts) => pts.slice(1).reduce((s, p, i) => s + Math.hypot(p[0] - pts[i][0], p[1] - pts[i][1]), 0);

  // ---- 沿地表的管线（园路、公园边界） ----
  const drape = (pts, lift, step = 4) => {
    const out = [];
    for (let i = 0; i < pts.length - 1; i++) {
      const [a, b] = [pts[i], pts[i + 1]];
      const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / step));
      for (let k = 0; k < n; k++) {
        const x = a[0] + (b[0] - a[0]) * k / n, y = a[1] + (b[1] - a[1]) * k / n;
        out.push(toV(x, y, hAt(x, y) + lift));
      }
    }
    const l = pts[pts.length - 1];
    out.push(toV(l[0], l[1], hAt(l[0], l[1]) + lift));
    return out;
  };
  const tube = (pts, r, color, lift) => {
    const curve = new THREE.CatmullRomCurve3(drape(pts, lift), false, 'catmullrom', 0);
    return new THREE.Mesh(new THREE.TubeGeometry(curve, Math.max(8, pts.length * 12), r, 6, false),
      new THREE.MeshStandardMaterial({ color, roughness: 0.8 }));
  };

  const park = named('park', '东山岭');
  const parkC = centroid(park.pts);
  const near = (f, d) => f.pts.some((p) => Math.hypot(p[0] - parkC[0], p[1] - parkC[1]) < d);
  const paths = feats.filter((f) => f.kind === 'footway' && near(f, 220));
  const pathGeo = mergeGeometries(paths.map((f) => tube(f.pts, 0.9, '#000', 0.5).geometry));
  const pathMesh = new THREE.Mesh(pathGeo, new THREE.MeshStandardMaterial({ color: '#f1e2b8', roughness: 0.9 }));
  pathMesh.name = 'Footways';
  pathMesh.userData.info = { title: '园路（步行道）', rows: [['数量', `${paths.length} 段（OSM highway=footway / pedestrian）`],
    ['总长', `约 ${Math.round(paths.reduce((s, f) => s + length2d(f.pts), 0))} m`], ['来源', 'OpenStreetMap']] };
  model.add(pathMesh); pickable.push(pathMesh);

  const border = tube([...park.pts, park.pts[0]], 0.7, '#d6a21e', 1.2);
  border.name = 'ParkBoundary';
  border.userData.info = { title: '东山岭公园（OSM 边界）', rows: [['面积', `约 ${Math.round(area(park.pts))} m²`], ['来源', 'OpenStreetMap leisure=park']] };
  model.add(border); pickable.push(border);

  // ---- 666 级天梯 ----
  const st = named('steps');
  const [s0, s1] = [st.pts[0], st.pts[st.pts.length - 1]];
  const z0 = Math.min(st.z[0], st.z[st.z.length - 1]), z1 = Math.max(st.z[0], st.z[st.z.length - 1]);
  const [lo, hi] = st.z[0] <= st.z[st.z.length - 1] ? [s0, s1] : [s1, s0];
  const N = st.step_count || 666, L = length2d(st.pts), rise = (z1 - z0) / N, run = L / N;
  const dir = new THREE.Vector2(hi[0] - lo[0], hi[1] - lo[1]).normalize();
  const yaw = Math.atan2(-dir.y, dir.x);              // 场景中绕 y 轴的角度（z 向南）
  const boxes = [];
  for (let i = 0; i < N; i++) {
    const x = lo[0] + dir.x * run * (i + 0.5), y = lo[1] + dir.y * run * (i + 0.5);
    const top = z0 + rise * (i + 1);
    const bottom = Math.min(hAt(x, y) - 1.5, top - 0.3);
    const g = new THREE.BoxGeometry(run * 1.02, top - bottom, ASSUME.stepWidth);
    g.rotateY(yaw);
    const c = toV(x, y, (top + bottom) / 2);
    g.translate(c.x, c.y, c.z);
    boxes.push(g);
  }
  const steps = new THREE.Mesh(mergeGeometries(boxes), new THREE.MeshStandardMaterial({ color: '#e2d6c2', roughness: 0.7 }));
  steps.name = 'Tianti666Steps';
  const slope = Math.atan((z1 - z0) / L) * 180 / Math.PI;
  steps.userData.info = { title: '666 级“天梯”', rows: [
    ['级数', `${N} 级（OSM step_count）`], ['水平长度', `约 ${Math.round(L)} m`],
    ['高差', `约 ${Math.round(z1 - z0)} m（${z0.toFixed(0)} → ${z1.toFixed(0)} m，DEM）`],
    ['平均坡度', `约 ${slope.toFixed(1)}°`], ['每级', `踏步高约 ${(rise * 100).toFixed(1)} cm，进深约 ${(run * 100).toFixed(0)} cm`],
    ['说明', `宽度按 ${ASSUME.stepWidth} m 示意；高程来自 30 m DEM，需实地量测核对`]] };
  model.add(steps); pickable.push(steps);

  // ---- 建筑（OSM 无高度，按示意高度拉伸） ----
  for (const b of feats.filter((f) => f.kind === 'building')) {
    const shape = new THREE.Shape(b.pts.map((p) => new THREE.Vector2(p[0] - W / 2, p[1] - H / 2)));
    const h = b.height || (b.levels ? b.levels * 3.5 : ASSUME.buildingHeight);
    const g = new THREE.ExtrudeGeometry(shape, { depth: h, bevelEnabled: false });
    g.rotateX(-Math.PI / 2);
    g.translate(0, Math.min(...b.z) - 1 - base, 0);
    const isMuseum = b.name.includes('博物馆');
    const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: isMuseum ? '#c9b48a' : '#b9b4ad', roughness: 0.8 }));
    m.name = isMuseum ? 'YangmingMuseum' : 'Building_' + b.id;
    m.userData.info = { title: b.name || '建筑', rows: [['占地', `约 ${Math.round(area(b.pts))} m²`],
      ['高度', b.height || b.levels ? `${h} m` : `未知，按 ${ASSUME.buildingHeight} m 示意`],
      ['地面高程', `约 ${Math.min(...b.z).toFixed(0)} m（DEM）`], ['来源', `OpenStreetMap way ${b.id}`]] };
    model.add(m); pickable.push(m);
  }

  // ---- 王阳明雕像（示意：底座 + 立柱） ----
  const art = named('artwork');
  const ac = centroid(art.pts), ah = hAt(ac[0], ac[1]);
  const statue = new THREE.Group();
  const ped = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 3, 1.6, 24), new THREE.MeshStandardMaterial({ color: '#9b9488' }));
  ped.position.y = 0.8;
  const fig = new THREE.Mesh(new THREE.CylinderGeometry(0.7, 1.0, ASSUME.statueHeight - 1.6, 16), new THREE.MeshStandardMaterial({ color: '#6b5a3c', metalness: 0.3, roughness: 0.5 }));
  fig.position.y = 1.6 + (ASSUME.statueHeight - 1.6) / 2;
  statue.add(ped, fig);
  statue.position.copy(toV(ac[0], ac[1], ah - 0.2));
  statue.name = 'WangYangmingStatue';
  const statueInfo = { title: '王阳明雕像', rows: [['位置', '公园中心圆形广场'], ['地面高程', `约 ${ah.toFixed(0)} m（DEM）`],
    ['说明', `造型为示意，高度按 ${ASSUME.statueHeight} m`], ['来源', `OpenStreetMap way ${art.id}`]] };
  ped.userData.info = fig.userData.info = statueInfo;
  model.add(statue); pickable.push(ped, fig);

  // ---- 标签 ----
  const peak = (() => {                                 // 东山岭高点：网格最高点
    let m = -1, k = 0;
    D.heights.forEach((v, i) => { if (v > m) { m = v; k = i; } });
    const r = Math.floor(k / D.cols), c = k % D.cols;
    return { x: c * D.step, y: H - r * D.step, h: m };
  })();
  const museum = named('building', '博物馆');
  const mc = centroid(museum.pts);
  const labelsDef = [
    ['阳明博物馆', mc, hAt(...mc) + 16],
    ['王阳明雕像', ac, ah + 9],
    ['666 级“天梯”', [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2], (z0 + z1) / 2 + 8],
    ['东山岭公园', [parkC[0] - 40, parkC[1] + 70], hAt(parkC[0], parkC[1]) + 30],
    // 标签数值用原始 DEM 最高值 316.8 m（与视频一致）；网格经平滑后最高约 311 m
    ['东山岭高点 316.8 m', [peak.x, peak.y], peak.h + 10],
    ['和平县城', [150, 700], hAt(150, 700) + 20],
  ];
  const labelLayer = document.createElement('div');
  Object.assign(labelLayer.style, { position: 'absolute', inset: '0', pointerEvents: 'none', overflow: 'hidden' });
  if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
  el.appendChild(labelLayer);
  const labels = labelsDef.map(([text, p, h]) => {
    const d = document.createElement('div');
    d.textContent = text;
    Object.assign(d.style, { position: 'absolute', transform: 'translate(-50%,-100%)', padding: '4px 10px',
      background: 'rgba(12,20,36,.82)', color: '#fff', borderRadius: '6px', fontSize: '15px', whiteSpace: 'nowrap',
      border: '1px solid rgba(255,255,255,.3)' });
    labelLayer.appendChild(d);
    return { d, local: toV(p[0], p[1], h) };
  });
  let showLabels = true;

  // ---- 相机与交互 ----
  const camera = new THREE.PerspectiveCamera(42, 1, 1, 10000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.maxPolarAngle = Math.PI * 0.48;
  controls.minDistance = 30; controls.maxDistance = 3500;
  controls.enabled = interactive;
  const views = {
    overview: () => ({ pos: toV(parkC[0] - 700, parkC[1] - 650, 700), tgt: toV(parkC[0] + 60, parkC[1], hAt(...parkC) - 30) }),
    steps: () => { const mx = (lo[0] + hi[0]) / 2, my = (lo[1] + hi[1]) / 2;   // 从天梯侧前方俯瞰
      return { pos: toV(mx - dir.x * 170 + dir.y * 190, my - dir.y * 170 - dir.x * 190, (z0 + z1) / 2 + 110), tgt: toV(mx, my, (z0 + z1) / 2) }; },
    museum: () => ({ pos: toV(mc[0] - 120, mc[1] - 160, hAt(...mc) + 90), tgt: toV(parkC[0], parkC[1], hAt(...parkC)) }),
  };
  let exag = 1, anim = null;
  const world = (v) => new THREE.Vector3(v.x, v.y * exag, v.z);
  function flyTo(name, instant = false) {
    const v = views[name]();
    const to = { pos: world(v.pos), tgt: world(v.tgt) };
    if (instant) { camera.position.copy(to.pos); controls.target.copy(to.tgt); controls.update(); return; }
    anim = { t0: performance.now(), from: { pos: camera.position.clone(), tgt: controls.target.clone() }, to };
  }
  flyTo('overview', true);

  let selected = null;
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  let downAt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!interactive || !downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    ptr.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObjects(pickable, false)[0];
    if (selected) selected.material.emissive?.setHex(0x000000);
    selected = hit ? hit.object : null;
    if (selected) selected.material.emissive?.setHex(0x553300);
    onSelect(selected ? selected.userData.info : null);
  });

  function resize() {
    const w = el.clientWidth || 800, h = el.clientHeight || 600;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  resize();
  const ro = new ResizeObserver(resize); ro.observe(el);

  let raf = 0, running = true;
  function frame() {
    if (!running) return;
    raf = requestAnimationFrame(frame);
    if (anim) {
      const k = Math.min(1, (performance.now() - anim.t0) / 1400), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
      camera.position.lerpVectors(anim.from.pos, anim.to.pos, e);
      controls.target.lerpVectors(anim.from.tgt, anim.to.tgt, e);
      if (k === 1) anim = null;
    }
    controls.update();
    renderer.render(scene, camera);
    const w = renderer.domElement.clientWidth, h = renderer.domElement.clientHeight;
    for (const l of labels) {
      const p = world(l.local).project(camera);
      const vis = showLabels && p.z < 1 && Math.abs(p.x) < 1.1 && Math.abs(p.y) < 1.1;
      l.d.style.display = vis ? 'block' : 'none';
      if (vis) { l.d.style.left = (p.x + 1) / 2 * w + 'px'; l.d.style.top = (1 - p.y) / 2 * h + 'px'; }
    }
  }
  frame();

  return {
    setTexture(k) { terrainMat.map = tex[k]; terrainMat.needsUpdate = true; },
    setExag(v) { exag = v; model.scale.y = v; },
    setLabels(v) { showLabels = v; },
    flyTo,
    camera, controls, renderer,
    exportGLB() {
      return new Promise((res, rej) => new GLTFExporter().parse(model, res, rej, { binary: true }));
    },
    resize,
    pause() { running = false; cancelAnimationFrame(raf); },
    resume() { if (!running) { running = true; frame(); } },
    dispose() { running = false; cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); el.innerHTML = ''; },
    stats: { stepsLength: L, stepsRise: z1 - z0, stepCount: N, slope },
  };
}

function area(pts) {
  let s = 0;
  for (let i = 0; i < pts.length; i++) { const [a, b] = [pts[i], pts[(i + 1) % pts.length]]; s += a[0] * b[1] - b[0] * a[1]; }
  return Math.abs(s) / 2;
}
