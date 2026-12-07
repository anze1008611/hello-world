// 渲染层：渲染器、灯光、校园 GLB（按材质合并以减少 draw call）、游戏资产模板与实体外观。
// 坐标换算：游戏 (x 东, y 北, z 上) → three (x, z, -y)；朝向 heading → rotation.y。
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export const toV3 = (x, y, z, out = new THREE.Vector3()) => out.set(x, z, -y);

export function createRenderer(container, mobile) {
  const renderer = new THREE.WebGLRenderer({ antialias: !mobile, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, mobile ? 1.5 : 2));
  renderer.setSize(container.clientWidth, container.clientHeight);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = !mobile; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  container.appendChild(renderer.domElement);
  return renderer;
}

export function createWorldScene(mobile) {
  const scene = new THREE.Scene();
  const sky = new THREE.Color('#a9cdf0');
  scene.background = sky;
  scene.fog = new THREE.Fog(sky, mobile ? 220 : 320, mobile ? 520 : 900);
  scene.add(new THREE.HemisphereLight('#dfefff', '#6b705c', 1.25));
  const sun = new THREE.DirectionalLight('#fff3dc', 2.4);
  sun.castShadow = !mobile;
  sun.shadow.mapSize.set(2048, 2048);
  const S = 70; Object.assign(sun.shadow.camera, { left: -S, right: S, top: S, bottom: -S, near: 1, far: 400 });
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.04;
  scene.add(sun, sun.target);
  const sunDir = new THREE.Vector3(-0.45, 0.8, 0.4).normalize();
  // 阴影相机跟着玩家走
  const follow = (p) => { sun.position.copy(p).addScaledVector(sunDir, 200); sun.target.position.copy(p); };
  return { scene, sun, follow };
}

function loadGLB(uri) {
  return new Promise((res, rej) => new GLTFLoader().load(uri, res, undefined, rej));
}

// 校园：合并静态网格；树木实例保留，并返回树干位置（碰撞用，游戏坐标）
export async function loadCampus(uri, scene, treeFrac = 1) {
  const gltf = await loadGLB(uri);
  gltf.scene.updateMatrixWorld(true);
  const groups = new Map(), trees = [], instanced = [];
  gltf.scene.traverse((o) => {
    if (o.isInstancedMesh) { instanced.push(o); return; }
    if (!o.isMesh) return;
    const g = o.geometry.clone().applyMatrix4(o.matrixWorld);
    const key = o.material.uuid + '|' + Object.keys(g.attributes).sort().join(',') + '|' + !!g.index;
    if (!groups.has(key)) groups.set(key, { mat: o.material, geos: [] });
    groups.get(key).geos.push(g);
  });
  const root = new THREE.Group(); root.name = 'campus';
  for (const { mat, geos } of groups.values()) {
    const m = new THREE.Mesh(geos.length > 1 ? mergeGeometries(geos, false) : geos[0], mat);
    const n = mat.name || '';
    m.receiveShadow = true;
    m.castShadow = /立面|女儿墙|尖顶|地标|屋顶|挑板/.test(n);
    if (mat.map) mat.map.anisotropy = 4;
    root.add(m);
  }
  const seen = new Set(), M = new THREE.Matrix4(), P = new THREE.Vector3();
  for (const im of instanced) {
    if (treeFrac < 1) {
      // 打乱实例顺序后只画前一部分，树木均匀变稀（手机端减负）；碰撞体只取画出来的树
      const a = im.instanceMatrix.array;
      for (let i = im.count - 1; i > 0; i--) {
        const j = Math.floor(Math.random() * (i + 1));
        for (let k = 0; k < 16; k++) { const t = a[i * 16 + k]; a[i * 16 + k] = a[j * 16 + k]; a[j * 16 + k] = t; }
      }
      im.count = Math.ceil(im.count * treeFrac); im.instanceMatrix.needsUpdate = true;
    }
    const t = im.clone(); t.matrix.copy(im.matrixWorld); t.matrixAutoUpdate = false;
    t.castShadow = true; t.receiveShadow = false; t.frustumCulled = false;
    root.add(t);
    for (let i = 0; i < im.count; i++) {
      im.getMatrixAt(i, M); P.setFromMatrixPosition(M).applyMatrix4(im.matrixWorld);
      const k = Math.round(P.x * 2) + ',' + Math.round(P.z * 2);
      if (!seen.has(k)) { seen.add(k); trees.push([P.x, -P.z, 0.45]); }
    }
  }
  scene.add(root);
  return { root, trees };
}

const PAINTS = ['#d23c3c', '#2f6fd6', '#f2f2f2', '#2b2b2e', '#e0a321', '#7a8794', '#3a9a5e', '#a33fb0'];
const SHIRTS = ['#3d7bd9', '#e2573b', '#f0c419', '#5cb85c', '#ffffff', '#8e44ad', '#ef7aa6', '#2c3e50', '#16a085'];

// 资产模板“烘焙”：每个模板的静态零件合并成一个带顶点色的网格；车轮、四肢、警灯单独保留（要动），
// 这样一辆车约 5 次 draw call、一个人约 5 次。车漆 / 上衣颜色记录顶点范围，实例化时改色。
const PART = /_wheel_(f|r)|^scooter_wheel|^chr_(arm|leg)_[lr]$|^patrol_light_(red|blue)$/;
const PAINT = /^(car_paint|chr_shirt)$/;
const BAKED_MAT = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.55, metalness: 0.1 });

function bakeTemplate(tpl) {
  tpl.updateMatrixWorld(true);
  const inv = new THREE.Matrix4().copy(tpl.matrixWorld).invert();
  const buckets = new Map();           // 零件对象（或 tpl 本身 = 车身）→ [mesh]
  tpl.traverse((o) => {
    if (!o.isMesh) return;
    let p = o; while (p !== tpl && !PART.test(p.name)) p = p.parent;
    if (!buckets.has(p)) buckets.set(p, []);
    buckets.get(p).push(o);
  });
  const out = new THREE.Group(); out.name = tpl.name;
  for (const [part, meshes] of buckets) {
    const partInv = part === tpl ? inv : new THREE.Matrix4().copy(part.matrixWorld).invert();
    const emissive = /^patrol_light/.test(part.name);
    const geos = [], paint = []; let n = 0;
    for (const m of meshes) {
      let g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry.clone();
      for (const k of Object.keys(g.attributes)) if (k !== 'position' && k !== 'normal') g.deleteAttribute(k);
      g.applyMatrix4(new THREE.Matrix4().multiplyMatrices(partInv, m.matrixWorld));
      const cnt = g.attributes.position.count, col = new Float32Array(cnt * 3), c = m.material.color;
      for (let i = 0; i < cnt; i++) { col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b; }
      g.setAttribute('color', new THREE.BufferAttribute(col, 3));
      if (PAINT.test(m.material.name)) paint.push([n, cnt]);
      n += cnt; geos.push(g);
    }
    const geo = mergeGeometries(geos, false); geo.userData.paint = paint;
    const mesh = new THREE.Mesh(geo, emissive ? meshes[0].material : BAKED_MAT);
    mesh.name = part === tpl ? tpl.name + '_body' : part.name;
    if (part !== tpl) new THREE.Matrix4().multiplyMatrices(inv, part.matrixWorld).decompose(mesh.position, mesh.quaternion, mesh.scale);
    out.add(mesh);
  }
  return out;
}

function recolor(mesh, hex) {
  const paint = mesh.geometry.userData.paint; if (!paint || !paint.length) return;
  const g = mesh.geometry.clone(); g.userData = mesh.geometry.userData;
  const c = new THREE.Color(hex).convertSRGBToLinear(), a = g.attributes.color;
  for (const [s, cnt] of paint) for (let i = s; i < s + cnt; i++) a.setXYZ(i, c.r, c.g, c.b);
  mesh.geometry = g;
}

export async function loadAssets(uri) {
  const gltf = await loadGLB(uri);
  const T = {};
  for (const c of [...gltf.scene.children]) { c.position.set(0, 0, 0); T[c.name] = bakeTemplate(c); }
  const rnd = (a) => a[Math.floor(Math.random() * a.length)];

  function vehicle(type, color) {
    const g = T['veh_' + type].clone(true);
    const wheels = [], lights = {};
    for (const o of g.children) {
      o.castShadow = true; o.receiveShadow = true;
      if (/wheel/.test(o.name)) { o.rotation.order = 'YZX'; wheels.push({ obj: o, front: /_wheel_f/.test(o.name) }); }
      else if (o.name === 'patrol_light_red' || o.name === 'patrol_light_blue') { o.material = o.material.clone(); lights[o.name.slice(13)] = o; }
      else if (type === 'car') recolor(o, color || rnd(PAINTS));
    }
    const root = new THREE.Group(); root.add(g); g.rotation.order = 'YZX';
    return { root, body: g, wheels, lights };
  }

  function character(shirt) {
    const g = T['chr_student'].clone(true);
    const parts = {}, col = shirt || rnd(SHIRTS);
    for (const o of g.children) {
      o.castShadow = true;
      if (/^chr_(arm|leg)_[lr]$/.test(o.name)) parts[o.name.slice(4)] = o;
      recolor(o, col);
    }
    const root = new THREE.Group(); root.add(g);
    return { root, body: g, parts };
  }
  return { vehicle, character };
}

// 角色姿态：walk 相位动画；seated = 坐姿
export function poseCharacter(c, phase, speed, seated = false) {
  const p = c.parts;
  if (seated) {
    p.leg_l.rotation.z = p.leg_r.rotation.z = Math.PI / 2.1;
    p.arm_l.rotation.z = p.arm_r.rotation.z = 1.0;
    return;
  }
  const a = Math.min(1, speed / 3) * 0.7 + Math.min(1, speed / 6) * 0.3;
  const s = Math.sin(phase) * a;
  p.leg_l.rotation.z = s * 0.8; p.leg_r.rotation.z = -s * 0.8;
  p.arm_l.rotation.z = -s * 0.7; p.arm_r.rotation.z = s * 0.7;
  c.body.position.y = Math.abs(Math.cos(phase)) * 0.05 * a;
}

// 任务目标光柱 + 地面光圈
export function createBeacon(color = '#ffd21f') {
  const g = new THREE.Group();
  const mat = new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.32, depthWrite: false, side: THREE.DoubleSide, fog: false });
  const col = new THREE.Mesh(new THREE.CylinderGeometry(2.2, 2.2, 60, 24, 1, true), mat); col.position.y = 30;
  const ring = new THREE.Mesh(new THREE.RingGeometry(3.2, 4.2, 40), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.8, depthWrite: false, fog: false }));
  ring.rotation.x = -Math.PI / 2; ring.position.y = 0.3;
  g.add(col, ring); g.userData = { col, ring };
  return g;
}
