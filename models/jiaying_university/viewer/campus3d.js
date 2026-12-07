// 嘉应学院江北主校区三维模型的网页查看器：加载 Blender 导出的 GLB（../blender/jiaying-campus.glb）。
// 视角、标签、校界都从 GLB 场景属性（extras → userData）读取，与 build_campus.py 保持一致。
// 用 esbuild 打包成 campus3d.bundle.js（全局变量 Campus3D）。
//
// const v = Campus3D.createCampusViewer(容器, { glb, onSelect(info|null), onLoad({views, buildings}) });
// v.flyTo(视角键) / v.focus(楼名) / v.setTrees(bool) / v.setContext(bool) / v.setLabels(bool)
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const B = (x, y, z) => new THREE.Vector3(x, z, -y);          // Blender（Z 上）→ three.js（Y 上）

const looks = (u) => !u['外观来源'] ? '—' : String(u['外观依据'] || '').startsWith(u['外观来源']) ? u['外观依据'] : u['外观来源'] + '：' + u['外观依据'];
const KIND = [            // 非建筑对象的说明（按对象名前缀）
  ['地形', '地面（航拍底图）', [['地形', 'Copernicus GLO-30 DEM，去除建筑与树冠后平滑；运动场与水面处整平'], ['影像', 'Esri World Imagery（Esri, Maxar, Earthstar Geographics）']]],
  ['道路_车行道', '车行道路', [['来源', 'OpenStreetMap highway；宽度按道路等级设定']]],
  ['道路_人行道', '人行道 / 步道 / 台阶', [['来源', 'OpenStreetMap highway']]],
  ['运动场', '运动场地', [['来源', 'OpenStreetMap leisure=pitch / track；面层颜色按运动类型示意']]],
  ['水面', '水体', [['来源', 'OpenStreetMap natural=water']]],
  ['树', '树木', [['说明', '按航拍影像中的树冠位置自动布设，树种、树高为示意']]],
];

export function createCampusViewer(el, { glb, onSelect = () => {}, onLoad = () => {} }) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  el.appendChild(renderer.domElement);
  Object.assign(renderer.domElement.style, { display: 'block', width: '100%', height: '100%' });

  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#cbd8e6');
  scene.fog = new THREE.Fog('#cbd8e6', 1400, 4200);
  scene.add(new THREE.HemisphereLight('#f4f7ff', '#6b6150', 1.7));
  const sun = new THREE.DirectionalLight('#fff1dc', 2.4);
  sun.position.set(-400, 700, 500); scene.add(sun);

  const camera = new THREE.PerspectiveCamera(40, 1, 1, 12000);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true; controls.maxPolarAngle = Math.PI * 0.48;
  controls.minDistance = 15; controls.maxDistance = 3500;

  let model = null, views = {}, labelsData = [], terrain = null;
  const pickable = [], trees = [], context = [], buildings = new Map();

  // ---- 加载 ----
  if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
  const status = document.createElement('div');
  Object.assign(status.style, { position: 'absolute', left: '50%', top: '50%', transform: 'translate(-50%,-50%)', color: '#223',
    font: '16px system-ui, sans-serif', background: 'rgba(255,255,255,.85)', padding: '8px 14px', borderRadius: '8px', pointerEvents: 'none' });
  status.textContent = '三维模型加载中…'; el.appendChild(status);

  const labelLayer = document.createElement('div');
  Object.assign(labelLayer.style, { position: 'absolute', inset: '0', pointerEvents: 'none', overflow: 'hidden' });
  el.appendChild(labelLayer);
  let labels = [], showLabels = true;

  new GLTFLoader().load(glb, (gltf) => {
    model = gltf.scene; scene.add(model);
    const ud = model.userData;
    views = JSON.parse(ud.views || '{}'); labelsData = JSON.parse(ud.labels || '[]');
    model.traverse((o) => {
      if (o.isMesh && o.material.map) o.material.map.anisotropy = 8;
      if (o.userData && o.userData['名称'] !== undefined) {           // 楼宇节点（带 extras）
        const name = o.userData['名称'] || o.name.replace(/^建筑_/, '');
        if (o.userData['名称']) buildings.set(o.userData['名称'], o);
        if (!o.userData['校内']) context.push(o);
        o.userData.label = name;
      }
      if (!o.isMesh) return;
      if (o.name.startsWith('地形_航拍')) terrain = o;
      if (o.name.startsWith('树') || o.parent?.name.startsWith('树')) trees.push(o);
      pickable.push(o);
    });
    // 校界：沿地面画线（向下投射到地形）
    if (ud.campus_outline && terrain) {
      const ray = new THREE.Raycaster(); const down = new THREE.Vector3(0, -1, 0);
      const pts = JSON.parse(ud.campus_outline).map(([x, y]) => {
        ray.set(new THREE.Vector3(x, 1000, -y), down);
        const h = ray.intersectObject(terrain, false)[0];
        return new THREE.Vector3(x, (h ? h.point.y : 20) + 1.5, -y);
      });
      const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(pts),
        new THREE.LineBasicMaterial({ color: '#ffd43b', depthTest: true }));
      line.name = '校界'; scene.add(line);
    }
    labels = labelsData.map(([text, x, y, top]) => {   // 已按占地面积降序：大楼优先显示
      const d = document.createElement('div'); d.textContent = text;
      Object.assign(d.style, { position: 'absolute', transform: 'translate(-50%,-100%)', padding: '2px 8px',
        background: 'rgba(12,20,36,.8)', color: '#fff', borderRadius: '5px', fontSize: '13px', whiteSpace: 'nowrap',
        border: '1px solid rgba(255,255,255,.25)' });
      labelLayer.appendChild(d); return { d, pos: B(x, y, top + 4) };
    });
    flyTo('overview', true);
    status.remove();
    onLoad({ views, buildings: [...buildings.keys()].sort((a, b) => a.localeCompare(b, 'zh')) });
  }, (e) => { if (e.total) status.textContent = `三维模型加载中… ${Math.round(e.loaded / e.total * 100)}%`; },
  (err) => { status.textContent = '模型加载失败：' + err.message; });

  // ---- 视角 ----
  let anim = null;
  function go(pos, tgt, instant) {
    if (instant) { camera.position.copy(pos); controls.target.copy(tgt); controls.update(); return; }
    anim = { t0: performance.now(), from: { pos: camera.position.clone(), tgt: controls.target.clone() }, to: { pos, tgt } };
  }
  function flyTo(key, instant = false) {
    const v = views[key] || views.overview; if (!v) return;
    go(B(...v.pos), B(...v.target), instant);
  }

  // ---- 点选与高亮 ----
  let selected = [];
  function highlight(node) {
    selected.forEach((m) => { m.material = m.userData.mat0; }); selected = [];
    if (!node) return;
    node.traverse((m) => {
      if (!m.isMesh) return;
      m.userData.mat0 = m.material; const c = m.material.clone();
      c.emissive = new THREE.Color('#7a4a00'); m.material = c; selected.push(m);
    });
  }
  function infoOf(o) {
    let n = o;
    while (n && n.userData['名称'] === undefined && n.parent) n = n.parent;
    if (n && n.userData['名称'] !== undefined) {
      const u = n.userData;
      const rows = [
        ['层数', u['层数'] ? u['层数'] + ' 层' : '—'],
        ['高度', u['高度'] + ' m（' + u['高度来源'] + '）'],
        ['依据', u['依据']],
        ['外观', looks(u)],
        ['类型', 'OSM building=' + u['OSM类型']],
        ['占地', Math.round(u['占地']) + ' m²'],
        ['位置', u['校内'] ? '嘉应学院江北校区内' : '校园周边'],
        ['OSM', u['OSM']],
      ];
      return { node: n, info: { title: u.label, rows } };
    }
    for (let p = o; p; p = p.parent) if (p.name && p.name.startsWith('地标_')) {
      const u = p.userData;
      return { node: p, info: { title: p.name.slice(3).replace(/_/g, ' '), rows: [['类型', '地标精细模型（脚本参数化建模，照片仅作参考）'], ['外观', u['外观来源'] ? looks(u) : '按照片与航拍推断']] } };
    }
    for (const [pre, title, rows] of KIND) {
      for (let p = o; p; p = p.parent) if (p.name && p.name.startsWith(pre)) return { node: null, info: { title, rows } };
    }
    return { node: null, info: null };
  }
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2();
  let downAt = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { downAt = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!downAt || Math.hypot(e.clientX - downAt[0], e.clientY - downAt[1]) > 5) return;
    const r = renderer.domElement.getBoundingClientRect();
    ptr.set((e.clientX - r.left) / r.width * 2 - 1, -(e.clientY - r.top) / r.height * 2 + 1);
    ray.setFromCamera(ptr, camera);
    const hit = ray.intersectObjects(pickable.filter((o) => o.visible && visibleUp(o)), false)[0];
    const { node, info } = hit ? infoOf(hit.object) : { node: null, info: null };
    highlight(node); onSelect(info);
  });
  const visibleUp = (o) => { for (let p = o; p; p = p.parent) if (!p.visible) return false; return true; };

  function focus(name) {
    const n = buildings.get(name); if (!n) return;
    const box = new THREE.Box3().setFromObject(n), c = box.getCenter(new THREE.Vector3());
    const s = Math.max(60, box.getSize(new THREE.Vector3()).length() * 1.6);
    go(c.clone().add(new THREE.Vector3(s * 0.55, s * 0.6, s * 0.75)), c, false);
    highlight(n); onSelect(infoOf(n).info);
  }

  // ---- 渲染循环 ----
  function resize() {
    const w = el.clientWidth || 800, h = el.clientHeight || 600;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  resize();
  const ro = new ResizeObserver(resize); ro.observe(el);
  const tmp = new THREE.Vector3();
  function frame() {
    requestAnimationFrame(frame);
    if (anim) {
      const k = Math.min(1, (performance.now() - anim.t0) / 1500), e = k < .5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;
      camera.position.lerpVectors(anim.from.pos, anim.to.pos, e);
      controls.target.lerpVectors(anim.from.tgt, anim.to.tgt, e);
      if (k === 1) anim = null;
    }
    controls.update();
    renderer.render(scene, camera);
    const w = renderer.domElement.clientWidth, h = renderer.domElement.clientHeight;
    const far = Math.max(700, camera.position.distanceTo(controls.target) * 1.25);
    const placed = [];                 // 屏幕上已占用的矩形：互相遮挡的标签只显示优先级高的
    for (const l of labels) {
      const dist = camera.position.distanceTo(l.pos);
      const p = tmp.copy(l.pos).project(camera);
      let vis = showLabels && p.z < 1 && Math.abs(p.x) < 1.02 && Math.abs(p.y) < 1.02 && dist < far;
      if (vis) {
        if (!l.w) { l.d.style.display = 'block'; l.w = l.d.offsetWidth; l.h = l.d.offsetHeight; }
        const sx = (p.x + 1) / 2 * w, sy = (1 - p.y) / 2 * h;
        const r = [sx - l.w / 2 - 3, sy - l.h - 3, sx + l.w / 2 + 3, sy + 3];
        vis = !placed.some((q) => r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]);
        if (vis) { placed.push(r); l.d.style.left = sx + 'px'; l.d.style.top = sy + 'px'; l.d.style.opacity = dist > far * 0.7 ? 0.7 : 1; }
      }
      l.d.style.display = vis ? 'block' : 'none';
    }
  }
  frame();

  return {
    flyTo, focus,
    setTrees(v) { trees.forEach((t) => { t.visible = v; }); },
    setContext(v) { context.forEach((t) => { t.visible = v; }); },
    setLabels(v) { showLabels = v; },
    camera, controls, renderer,
    get loaded() { return !!model; },
  };
}
