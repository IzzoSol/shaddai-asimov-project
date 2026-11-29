import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import rig from './data/asimov1-rig.json';
import { loadRobot } from './models.js';

// Teardown viewer. One engine, two sources of parts:
//  - Asimov-1: the real part meshes, one lazy GLB per link (public/asimov1-meshes, CERN-OHL-S-2.0)
//  - open Menagerie robots: the meshes of the vendored GLBs, grouped by the joint that carries them.
// Every part is flattened into one group with its assembled world matrix, so exploding is a translation.
const BASE = import.meta.env.BASE_URL;
const gltf = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const linkCache = new Map();
const loadLink = (name) => {
  if (!linkCache.has(name)) linkCache.set(name, gltf.loadAsync(`${BASE}asimov1-meshes/${name}.glb`));
  return linkCache.get(name);
};

const ASM = [
  { id: 'head', label: 'Head', text: 'Turns and nods on a two-joint neck and carries the camera and microphones.' },
  { id: 'torso', label: 'Torso', text: 'Twists at the waist. Holds the battery bay, speaker and motion sensor.' },
  { id: 'pelvis', label: 'Pelvis', text: 'The base of the robot. Both legs and the waist attach here.' },
  { id: 'left_arm', label: 'Left arm', text: 'Five joints: three at the shoulder, one at the elbow, one at the wrist. No hand.' },
  { id: 'right_arm', label: 'Right arm', text: 'Five joints: three at the shoulder, one at the elbow, one at the wrist. No hand.' },
  { id: 'left_leg', label: 'Left leg', text: 'Six joints from hip to ankle for walking and balance.' },
  { id: 'right_leg', label: 'Right leg', text: 'Six joints from hip to ankle for walking and balance.' },
];

// How each open robot's joints group into assemblies
const cap = (s) => s.replace(/_joint$/, '').replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
const legName = { fl: 'Front left leg', fr: 'Front right leg', rl: 'Rear left leg', rr: 'Rear right leg', hl: 'Rear left leg', hr: 'Rear right leg' };
export const ROBOTS = {
  asimov1: { label: 'Asimov-1', credit: 'Asimov 1 by Menlo Research, CERN-OHL-S-2.0. Meshes simplified and recoloured. The meshes live in their own licensed folder.', copyleft: true },
  g1: { label: 'Unitree G1', file: 'unitree_g1.glb', credit: 'Unitree G1 from MuJoCo Menagerie, BSD-3-Clause. Third-party model.',
    group: (j) => (/hip|knee|ankle/.test(j) ? (j.startsWith('left') ? 'Left leg' : 'Right leg') : /shoulder|elbow|wrist/.test(j) ? (j.startsWith('left') ? 'Left arm' : 'Right arm') : /waist/.test(j) ? 'Torso' : cap(j)), base: 'Pelvis' },
  go2: { label: 'Unitree Go2', file: 'unitree_go2.glb', credit: 'Unitree Go2 from MuJoCo Menagerie, BSD-3-Clause. Third-party model.',
    group: (j) => legName[j.slice(0, 2).toLowerCase()] || cap(j), base: 'Body' },
  panda: { label: 'Franka Panda', file: 'franka_panda.glb', credit: 'Franka Emika Panda from MuJoCo Menagerie, Apache-2.0. Third-party model.',
    group: (j) => { const n = +(j.match(/(\d)$/) || [])[1]; return n <= 2 ? 'Shoulder' : n <= 4 ? 'Upper arm' : n <= 6 ? 'Forearm' : 'Wrist and hand'; }, base: 'Base' },
  ur5e: { label: 'UR5e', file: 'ur5e.glb', credit: 'Universal Robots UR5e from MuJoCo Menagerie, BSD-3-Clause. Third-party model.', group: cap, base: 'Base' },
  kinova: { label: 'Kinova Gen3', file: 'kinova_gen3.glb', credit: 'Kinova Gen3 from MuJoCo Menagerie, BSD-3-Clause. Third-party model.', group: cap, base: 'Base' },
  spot: { label: 'Spot', file: 'spot.glb', credit: 'Spot from MuJoCo Menagerie, BSD-3-Clause. Third-party model.',
    group: (j) => legName[j.slice(0, 2).toLowerCase()] || cap(j), base: 'Body' },
};

const FIN = { o: '#ff8226', b: '#262b2e', s: '#aab4be' };

export function createTeardown(canvas, hooks = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.0;
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.01, 50);
  scene.add(new THREE.HemisphereLight('#dffff4', '#06120e', 1.0));
  const key = new THREE.DirectionalLight('#ffffff', 2.2); key.position.set(2, 4, 3); scene.add(key);
  const rim = new THREE.DirectionalLight('#6dffd0', 1.2); rim.position.set(-3, 2, -3); scene.add(rim);
  const floor = new THREE.GridHelper(6, 24, '#0f6b4c', '#093627'); scene.add(floor);
  const flat = new THREE.Group(); scene.add(flat);

  let items = [], asms = new Map(), bodyC = new THREE.Vector3(), spec = null, focus = null, sel = null, hover = null, token = 0;
  let level = 0, auto = false, autoT = 0, size = 1, dirty = true;
  const cam = { th: 0.6, ph: 1.2, r: 3, tx: 0, ty: 0, tz: 0 };
  const rest = { ...cam };
  const mats = {};
  const mat = (c) => (mats[c] ||= new THREE.MeshStandardMaterial({ color: c, roughness: 0.5, metalness: 0.25 }));
  const hi = new THREE.MeshStandardMaterial({ color: '#7dffd4', emissive: '#18d9a0', emissiveIntensity: 0.9, roughness: 0.4 });
  const dim = new THREE.MeshStandardMaterial({ color: '#1b2a26', transparent: true, opacity: 0.1, depthWrite: false });

  function clear() {
    token++;
    items.forEach((it) => flat.remove(it.mesh));
    items = []; asms = new Map(); focus = null; sel = null; hover = null;
  }
  function registerAsm(id, label, text, info) {
    if (!asms.has(id)) asms.set(id, { id, label, text, parts: 0, tris: 0, joints: [], mass: 0, ...info });
    return asms.get(id);
  }
  function addItem(mesh, asm, wm, extra) {
    mesh.matrixAutoUpdate = false;
    mesh.geometry.computeBoundingBox();
    const box = mesh.geometry.boundingBox.clone().applyMatrix4(wm);
    const it = { mesh, asm, base: wm.clone(), box, c: box.getCenter(new THREE.Vector3()), mat: mesh.material, ...extra };
    mesh.matrix.copy(wm); mesh.matrixWorld.copy(wm); mesh.userData.item = it;
    flat.add(mesh); items.push(it);
    const a = asms.get(asm); a.parts++; a.tris += (mesh.geometry.index ? mesh.geometry.index.count : mesh.geometry.attributes.position.count) / 3;
    return it;
  }
  function frame() {
    const box = new THREE.Box3(); items.forEach((it) => box.union(it.box));
    const c = box.getCenter(new THREE.Vector3()), sz = box.getSize(new THREE.Vector3());
    size = Math.max(sz.x, sz.y, sz.z) || 1;
    bodyC.copy(c);
    asms.forEach((a) => { const b = new THREE.Box3(); items.filter((i) => i.asm === a.id).forEach((i) => b.expandByPoint(i.c)); a.c = b.isEmpty() ? c.clone() : b.getCenter(new THREE.Vector3()); });
    items.forEach((it) => { it.dir = it.c.clone().sub(asms.get(it.asm).c); });
    asms.forEach((a) => { a.dir = a.c.clone().sub(bodyC); });
    floor.position.y = box.min.y - 0.002; floor.scale.setScalar(size / 3);
    Object.assign(cam, { th: 0.6, ph: 1.25, r: size * 2.1, tx: c.x, ty: c.y, tz: c.z });
    Object.assign(rest, cam);
  }
  function applyExplode() {
    const sA = Math.min(level * 2, 1), sP = Math.max(level * 2 - 1, 0);
    const v = new THREE.Vector3(), m = new THREE.Matrix4();
    for (const it of items) {
      const a = asms.get(it.asm);
      const [fa, fp] = spec.id === 'asimov1' ? [1.1, 1.7] : [0.6, 0.9];
      v.copy(a.dir).multiplyScalar(sA * fa).addScaledVector(it.dir, sP * fp);
      m.makeTranslation(v.x, v.y, v.z); it.mesh.matrix.multiplyMatrices(m, it.base); it.mesh.matrixWorldNeedsUpdate = true;
    }
    dirty = true;
  }
  function paint() {
    for (const it of items) {
      const faded = focus && it.asm !== focus;
      it.mesh.material = it === sel || it === hover ? (faded ? it.mat : hi) : faded ? dim : it.mat;
    }
    dirty = true;
  }
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true;
  }
  new ResizeObserver(resize).observe(canvas); resize();

  async function load(id) {
    clear(); const my = token; spec = { id, ...ROBOTS[id] };
    hooks.progress?.(0);
    if (id === 'asimov1') {
      ASM.forEach((a) => registerAsm(a.id, a.label, a.text));
      const Z2Y = new THREE.Matrix4().makeRotationX(-Math.PI / 2);
      const W = [];
      rig.links.forEach((l, i) => {
        const T = new THREE.Matrix4().makeTranslation(...l.xyz).multiply(rpyM(l.rpy));
        W[i] = (l.parent >= 0 ? W[l.parent].clone() : new THREE.Matrix4()).multiply(T);
        const a = asms.get(l.asm); a.mass += l.mass; if (l.axis) a.joints.push({ name: l.label, lo: l.lo, hi: l.hi, deg: true });
      });
      let done = 0;
      await Promise.all(rig.links.map(async (l, i) => {
        let g = null;
        try { g = await loadLink(l.n); } catch { /* handled below as mesh unavailable */ }
        if (my !== token) return;
        done++; hooks.progress?.(done / rig.links.length);
        if (!g) return;
        const holder = new THREE.Group(); holder.matrixAutoUpdate = false; holder.matrix.copy(W[i]);
        const scn = g.scene.clone(true); holder.add(scn); holder.updateMatrixWorld(true);
        const known = new Map(l.parts.map((p) => [p[0], p]));
        const found = [];
        scn.traverse((o) => { if (o.isMesh) { let n = o; while (n && !/^p\d+$/.test(n.name)) n = n.parent; if (n) found.push([o, +n.name.slice(1)]); } });
        const wms = found.map(([m]) => { m.updateWorldMatrix(true, false); return m.matrixWorld.clone(); });
        found.forEach(([m, pid], k) => {
          const p = known.get(pid); if (!p) return;
          m.material = mat(FIN[p[8]] || FIN.b);
          addItem(m, l.asm, Z2Y.clone().multiply(wms[k]), { id: pid, link: l.label, size: [p[4], p[5], p[6]], hw: !!p[7], finish: p[8] });
        });
      }));
      if (my !== token) return;
      const have = new Set(items.map((i) => i.id));
      spec.missing = rig.links.flatMap((l) => l.parts.filter((p) => !have.has(p[0])).map((p) => ({ id: p[0], link: l.label })));
    } else {
      const bot = await loadRobot(spec.file);
      if (my !== token) return;
      bot.root.updateWorldMatrix(true, true);
      const gid = (o) => { for (let n = o; n; n = n.parent) { const js = (n.userData?.mujoco_joints || []).filter((j) => j.type === 'hinge' || j.type === 'slide'); if (js.length) return js[0].name; } return null; };
      const meshes = []; bot.root.traverse((o) => { if (o.isMesh) meshes.push(o); });
      registerAsm(spec.base, spec.base, 'The fixed base the rest of the robot hangs from.', {});
      bot.joints.forEach((j) => { const k = spec.group(j.name); registerAsm(k, k, '', {}).joints.push({ name: j.name, lo: j.range?.[0], hi: j.range?.[1], deg: j.type === 'hinge' }); });
      for (const m of meshes) {
        const jn = gid(m); const k = jn ? spec.group(jn) : spec.base;
        registerAsm(k, k, '', {});
        m.updateWorldMatrix(true, false); const wm = m.matrixWorld.clone();
        addItem(m, k, wm, { id: null, link: k });
      }
      asms.forEach((a) => { if (!a.text) a.text = `${a.joints.length} joint${a.joints.length === 1 ? '' : 's'} move this part of the robot.`; });
    }
    frame(); level = 0; applyExplode(); paint(); hooks.ready?.({ spec, asms: [...asms.values()], parts: items.length });
  }
  function rpyM(r) { const e = new THREE.Euler(r[0], r[1], r[2], 'ZYX'); return new THREE.Matrix4().makeRotationFromEuler(e); }

  // pointer: orbit, zoom, hover, pick
  const ray = new THREE.Raycaster(), mp = new THREE.Vector2();
  let drag = null, moved = 0;
  const pick = (e) => {
    const r = canvas.getBoundingClientRect(); mp.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(mp, camera);
    const hits = ray.intersectObjects(items.filter((i) => !focus || i.asm === focus).map((i) => i.mesh), false);
    return hits[0]?.object.userData.item || null;
  };
  canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; moved = 0; auto = false; hooks.autoOff?.(); canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => {
    if (drag) { cam.th -= (e.clientX - drag[0]) * 0.008; cam.ph = Math.min(2.6, Math.max(0.2, cam.ph - (e.clientY - drag[1]) * 0.008)); moved += Math.abs(e.movementX) + Math.abs(e.movementY); drag = [e.clientX, e.clientY]; dirty = true; return; }
    const it = pick(e); if (it !== hover) { hover = it; paint(); hooks.hover?.(it, spec); }
  });
  canvas.addEventListener('pointerup', (e) => { if (moved < 5) { sel = pick(e); paint(); hooks.select?.(sel, spec); } drag = null; });
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); cam.r = Math.min(size * 6, Math.max(size * 0.8, cam.r * (1 + Math.sign(e.deltaY) * 0.08))); dirty = true; }, { passive: false });
  canvas.addEventListener('dblclick', () => { Object.assign(cam, rest); dirty = true; });

  let visible = true; new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(canvas);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let last = performance.now(), raf = 0, dead = false;
  (function loop(t) {
    if (dead) return;
    raf = requestAnimationFrame(loop);
    const dt = Math.min(0.05, (t - last) / 1000); last = t;
    if (!visible || !items.length) return;
    if (auto && !reduce) { autoT += dt; level = 0.5 - 0.5 * Math.cos(autoT * 0.9); hooks.level?.(level); applyExplode(); cam.th += dt * 0.25; dirty = true; }
    if (!dirty) return; dirty = false;
    const sp = Math.sin(cam.ph), cr = cam.r * (1 + 0.45 * level);
    camera.position.set(cam.tx + cr * sp * Math.sin(cam.th), cam.ty + cr * Math.cos(cam.ph), cam.tz + cr * sp * Math.cos(cam.th));
    camera.lookAt(cam.tx, cam.ty, cam.tz);
    renderer.render(scene, camera);
  })(performance.now());

  return {
    load, asmList: () => [...asms.values()],
    setLevel(v) { level = v; applyExplode(); }, getLevel: () => level,
    setFocus(id) { focus = id; sel = null; paint(); },
    play(on) { auto = on; if (on) autoT = Math.acos(Math.min(1, Math.max(-1, 1 - 2 * level))) / 0.9; },
    reset() { Object.assign(cam, rest); level = 0; auto = false; focus = null; sel = null; applyExplode(); paint(); },
    dispose() { dead = true; cancelAnimationFrame(raf); clear(); renderer.dispose(); },
    resize,
  };
}
