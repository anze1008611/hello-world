// 阳明公园精细三维模型的网页查看器：加载 Blender 导出的 GLB（blender/yangming-park-detail.glb）。
// 由独立查看器（viewer.html）和交互式汇报页共用；用 esbuild 打包成 park3d.bundle.js（全局变量 Park3D）。
//
// const viewer = Park3D.createParkViewer(容器元素, { glb: 'xxx.glb' 或 data: URI, onSelect, onLoad });
// viewer.flyTo('overview' | 'steps' | 'plaza' | 'museum') / setExag(倍数) / setTrees(bool) / setLabels(bool) /
// resize() / pause() / resume() / dispose()；viewer.stats 为天梯数据
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

// 模型坐标：原点 = 王阳明雕像（本地坐标 725.5 E, 613.0 N），高程 252 m 处为 0（与 build_park.py 一致）
const OX = 725.5, OY = 613.0, Z0 = 252.0;
const P = (x, y, h) => new THREE.Vector3(x - OX, h - Z0, -(y - OY));

// 天梯：资料值与模型值
export const STATS = { stepCount: 666, stepsLength: 213, measuredLength: 214.4, stepsRise: 99.9, width: 12, slope: 25.0 };

const SRC_IMG = 'Esri World Imagery 影像量测';
const INFO = {
  阳明博物馆: { title: '和平县博物馆（阳明博物馆）', rows: [
    ['平面', '台基约 30 m × 85 m，南北向三座殿堂以连廊相连（' + SRC_IMG + '）'],
    ['面积', '占地约 1500 m²、建筑面积 2973 m²（网络资料，各来源不一）'],
    ['屋顶', '灰瓦四坡顶（影像可见）'],
    ['说明', '层数、檐高、门窗与柱网为示意'],
    ['展陈', '王阳明在和平平定九连山、设立县治等史迹']] },
  王阳明雕像: { title: '王阳明雕像', rows: [
    ['位置', '中心圆形广场花坛中央（OSM way 1348658936，影像核对）'],
    ['说明', '站姿青铜像、像高约 5 m、面向西，造型为示意']] },
  天梯: { title: '666 级“天梯”', rows: [
    ['级数', '666 级，花岗岩，寓意“六六大顺”'],
    ['尺寸', '水平投影 213 m、宽 12 m、级高 15 cm（网络资料）；影像量得 214 m'],
    ['高差', '约 100 m（666 × 15 cm），平均坡度约 25°'],
    ['模型', '6 跑 × 111 级，5 处平台（影像可见，与削坡马道一致），踏步进深约 30 cm'],
    ['说明', '两侧侧墙为示意']] },
  中心广场: { title: '中心圆形广场', rows: [['尺寸', '直径约 57 m，8 条放射铺装缝，中央为直径约 21 m 的花坛（' + SRC_IMG + '）']] },
  环形园路: { title: '环形园路', rows: [['尺寸', '椭圆形，约 134 m × 121 m，路宽约 3 m（' + SRC_IMG + '）']] },
  坡顶观景长廊: { title: '坡顶观景长廊', rows: [['尺寸', '削坡顶部铺装带，长约 150 m、宽 13–17 m（' + SRC_IMG + '）'], ['用途', '俯瞰县城，南端接天梯顶']] },
  地形_航拍: { title: '东山岭西坡（削坡治理区）', rows: [
    ['地貌', '切顶削坡后的阶地坡面，坡面上以植物种出“和平万岁”四个大字（影像可见）'],
    ['地形', 'Copernicus 30 m DEM，平台与削坡按天梯剖面重塑'],
    ['影像', 'Esri World Imagery（Esri, Maxar, Earthstar Geographics）']] },
  树木: { title: '树木', rows: [['说明', '按影像中的树冠位置自动布设，树种与树高为示意']] },
};
const infoFor = (name) => {
  if (name.startsWith('天梯')) return INFO.天梯;
  if (name.startsWith('树')) return INFO.树木;
  if (name.includes('园路') || name.includes('馆前') || name.includes('连接路')) return INFO.环形园路.title && { title: name, rows: [['说明', '园路与停车场，位置据影像量测']] };
  return INFO[name] || null;
};

const LABELS = [
  ['阳明博物馆', P(815, 613, 252 + 24)],
  ['王阳明雕像', P(725.5, 613, 252 + 11)],
  ['666 级“天梯”', P(493, 600, 202 + 10)],
  ['坡顶观景长廊', P(630, 640, 252 + 8)],
  ['“和平万岁”植物字', P(559, 677, 218 + 10)],
  ['和平县城', P(320, 560, 160 + 15)],
];
const VIEWS = {
  overview: [P(470, 380, 470), P(690, 620, 232)],
  steps:    [P(430, 515, 222), P(560, 600, 212)],
  plaza:    [P(660, 560, 285), P(760, 620, 256)],
  museum:   [P(752, 588, 266), P(815, 613, 262)],
};

export function createParkViewer(el, { glb, onSelect = () => {}, onLoad = () => {}, interactive = true }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  el.appendChild(renderer.domElement);
  Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%' });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#c9d6e3');
  scene.fog = new THREE.Fog('#c9d6e3', 900, 2600);
  scene.add(new THREE.HemisphereLight('#f4f7ff', '#6b6150', 1.6));
  const sun = new THREE.DirectionalLight('#fff1dc', 2.6);
  sun.position.set(-300, 500, 250); scene.add(sun);

  const root = new THREE.Group(); scene.add(root);
  let model = null, trees = [];
  const pickable = [];

  const camera = new THREE.PerspectiveCamera(40, 1, 0.5, 8000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.maxPolarAngle = Math.PI * 0.49;
  controls.minDistance = 8; controls.maxDistance = 2500; controls.enabled = interactive;

  // ---- 加载 ----
  const status = document.createElement('div');
  Object.assign(status.style, { position: 'absolute', left: '50%', top: '50%', transform: 'translate(-50%,-50%)', color: '#223',
    font: '16px system-ui, sans-serif', background: 'rgba(255,255,255,.8)', padding: '8px 14px', borderRadius: '8px', pointerEvents: 'none' });
  status.textContent = '三维模型加载中…';
  if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
  el.appendChild(status);
  new GLTFLoader().load(glb, (gltf) => {
    model = gltf.scene; root.add(model);
    model.traverse((o) => {
      if (!o.isMesh) return;
      if (o.material.map) o.material.map.anisotropy = 8;
      if (o.name.startsWith('树') || o.parent?.name.startsWith('树')) trees.push(o);
      pickable.push(o);
    });
    status.remove(); onLoad();
  }, (e) => { if (e.total) status.textContent = `三维模型加载中… ${Math.round(e.loaded / e.total * 100)}%`; },
  (err) => { status.textContent = '模型加载失败：' + err.message; });

  // ---- 标签 ----
  const labelLayer = document.createElement('div');
  Object.assign(labelLayer.style, { position: 'absolute', inset: '0', pointerEvents: 'none', overflow: 'hidden' });
  el.appendChild(labelLayer);
  const labels = LABELS.map(([text, pos]) => {
    const d = document.createElement('div'); d.textContent = text;
    Object.assign(d.style, { position: 'absolute', transform: 'translate(-50%,-100%)', padding: '4px 10px',
      background: 'rgba(12,20,36,.82)', color: '#fff', borderRadius: '6px', fontSize: '15px', whiteSpace: 'nowrap',
      border: '1px solid rgba(255,255,255,.3)' });
    labelLayer.appendChild(d); return { d, pos };
  });
  let showLabels = true, exag = 1;

  // ---- 视角 ----
  let anim = null;
  const world = (v) => new THREE.Vector3(v.x, v.y * exag, v.z);
  function flyTo(name, instant = false) {
    const [pos, tgt] = VIEWS[name] || VIEWS.overview;
    const to = { pos: world(pos), tgt: world(tgt) };
    if (instant) { camera.position.copy(to.pos); controls.target.copy(to.tgt); controls.update(); return; }
    anim = { t0: performance.now(), from: { pos: camera.position.clone(), tgt: controls.target.clone() }, to };
  }
  flyTo('overview', true);

  // ---- 点选 ----
  let selected = null;
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  let downAt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!interactive || !downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    ptr.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObjects(pickable.filter((o) => o.visible), false)[0];
    if (selected) { selected.material = selected.userData.mat0; selected = null; }
    let info = null;
    if (hit) {
      // 名称可能在网格或其父节点上（GLB 中多材质网格会拆成多个子网格）
      let o = hit.object, name = o.name;
      while (o && !infoFor(name) && o.parent) { o = o.parent; name = o.name; }
      info = infoFor(name);
      if (info && !name.startsWith('地形') && !name.startsWith('树')) {
        const target = hit.object;
        target.userData.mat0 = target.material;
        const m = (Array.isArray(target.material) ? target.material[0] : target.material).clone();
        m.emissive = new THREE.Color('#5a3a00'); target.material = m; selected = target;
      }
    }
    onSelect(info);
  });

  function resize() {
    const w = el.clientWidth || 800, h = el.clientHeight || 600;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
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
      const p = world(l.pos).project(camera);
      const vis = showLabels && model && p.z < 1 && Math.abs(p.x) < 1.05 && Math.abs(p.y) < 1.05;
      l.d.style.display = vis ? 'block' : 'none';
      if (vis) { l.d.style.left = (p.x + 1) / 2 * w + 'px'; l.d.style.top = (1 - p.y) / 2 * h + 'px'; }
    }
  }
  frame();

  return {
    flyTo,
    setExag(v) { exag = v; root.scale.y = v; },
    setTrees(v) { trees.forEach((t) => { t.visible = v; }); },
    setLabels(v) { showLabels = v; },
    setTexture() {},                                 // 兼容旧接口
    camera, controls, renderer, stats: STATS,
    get loaded() { return !!model; },
    resize,
    pause() { running = false; cancelAnimationFrame(raf); },
    resume() { if (!running) { running = true; frame(); } },
    dispose() { running = false; cancelAnimationFrame(raf); ro.disconnect(); renderer.dispose(); el.innerHTML = ''; },
  };
}
