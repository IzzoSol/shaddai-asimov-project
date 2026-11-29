import * as THREE from 'three';
import { loadRobot } from './models.js';

// Two original tools that run on open robot models:
//  - Reach checker: damped-least-squares inverse kinematics with a numerical Jacobian
//  - Gait lab: phase-offset gaits turned into foot paths, then solved leg by leg with the same IK
const $ = (id) => document.getElementById(id);
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

function makeView(canvas, { fov = 34 } = {}) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(fov, 1, 0.01, 50);
  scene.add(new THREE.HemisphereLight('#dffff4', '#06120e', 1.1));
  const k = new THREE.DirectionalLight('#ffffff', 2.2); k.position.set(2, 4, 3); scene.add(k);
  const r = new THREE.DirectionalLight('#6dffd0', 1.1); r.position.set(-3, 2, -3); scene.add(r);
  const grid = new THREE.GridHelper(4, 40, '#0f6b4c', '#093627'); scene.add(grid);
  const cam = { th: 0.7, ph: 1.2, r: 2, t: new THREE.Vector3(0, 0.4, 0) };
  let drag = null, dirty = true, visible = true, onFrame = null;
  const size = () => { const w = canvas.clientWidth, h = canvas.clientHeight; if (w && h) { renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); dirty = true; } };
  new ResizeObserver(size).observe(canvas); size();
  new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(canvas);
  canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (!drag) return; cam.th -= (e.clientX - drag[0]) * 0.008; cam.ph = clamp(cam.ph - (e.clientY - drag[1]) * 0.008, 0.25, 1.75); drag = [e.clientX, e.clientY]; dirty = true; });
  canvas.addEventListener('pointerup', () => (drag = null));
  canvas.addEventListener('wheel', (e) => { e.preventDefault(); cam.r = clamp(cam.r * (1 + Math.sign(e.deltaY) * 0.08), 0.3, 8); dirty = true; }, { passive: false });
  let last = performance.now();
  (function loop(t) {
    requestAnimationFrame(loop);
    const dt = Math.min(0.05, (t - last) / 1000); last = t;
    if (!visible) return;
    if (onFrame && onFrame(dt)) dirty = true;
    if (!dirty) return; dirty = false;
    const s = Math.sin(cam.ph);
    camera.position.set(cam.t.x + cam.r * s * Math.sin(cam.th), cam.t.y + cam.r * Math.cos(cam.ph), cam.t.z + cam.r * s * Math.cos(cam.th));
    camera.lookAt(cam.t); renderer.render(scene, camera);
  })(last);
  return { scene, cam, grid, dirty: () => (dirty = true), frame: (fn) => (onFrame = fn) };
}

// ── hinge helpers ──
const setHinge = (j, v) => { j.obj.quaternion.copy(j.rq); j.obj.rotateOnAxis(new THREE.Vector3(...j.axis), v); };
const limits = (j) => (j.range && j.range.length === 2 && j.range[1] > j.range[0] ? j.range : [-Math.PI, Math.PI]);

// Damped least squares, position only. joints: [{j, q}] updated in place. tipAt() returns a world Vector3.
function solveIK(root, chain, tipAt, target, iters = 40) {
  const n = chain.length, eps = 1e-4, lam2 = 0.05 * 0.05;
  const here = () => { chain.forEach((c) => setHinge(c.j, c.q)); root.updateWorldMatrix(true, true); return tipAt(); };
  let p = here(), err = target.clone().sub(p);
  for (let it = 0; it < iters && err.length() > 0.0005; it++) {
    const J = [[], [], []];
    chain.forEach((c) => {
      const q0 = c.q; c.q = q0 + eps; const p1 = here(); c.q = q0;
      const d = p1.sub(p).multiplyScalar(1 / eps); J[0].push(d.x); J[1].push(d.y); J[2].push(d.z);
    });
    p = here();
    // A = J Jt + lam2 I (3x3), solve A y = e, dq = Jt y
    const A = [0, 1, 2].map((a) => [0, 1, 2].map((b) => J[a].reduce((s, v, i) => s + v * J[b][i], 0) + (a === b ? lam2 : 0)));
    const e = [err.x, err.y, err.z], y = solve3(A, e);
    chain.forEach((c, i) => { const [lo, hi] = limits(c.j); c.q = clamp(c.q + J[0][i] * y[0] + J[1][i] * y[1] + J[2][i] * y[2], lo, hi); });
    p = here(); err = target.clone().sub(p);
  }
  return err.length();
}
function solve3(A, b) {
  const [a, bb, c] = A[0], [d, e, f] = A[1], [g, h, i] = A[2];
  const det = a * (e * i - f * h) - bb * (d * i - f * g) + c * (d * h - e * g) || 1e-9;
  const inv = [[e * i - f * h, c * h - bb * i, bb * f - c * e], [f * g - d * i, a * i - c * g, c * d - a * f], [d * h - e * g, bb * g - a * h, a * e - bb * d]];
  return inv.map((r) => (r[0] * b[0] + r[1] * b[1] + r[2] * b[2]) / det);
}

/* ───────── reach checker ───────── */
const ARMS = [
  { id: 'franka_panda.glb', label: 'Franka Panda', note: '7 joints' },
  { id: 'ur5e.glb', label: 'Universal Robots UR5e', note: '6 joints' },
  { id: 'kinova_gen3.glb', label: 'Kinova Gen3', note: '7 joints' },
  { id: 'xarm7.glb', label: 'UFactory xArm7', note: '7 joints' },
  { id: 'kuka_iiwa14.glb', label: 'KUKA iiwa 14', note: '7 joints' },
];

async function initReach() {
  const view = makeView($('rc-canvas'));
  const sel = $('rc-robot'); sel.innerHTML = ARMS.map((a) => `<option value="${a.id}">${a.label}</option>`).join('');
  let bot, chain, tip, target = new THREE.Vector3(), marker, cloud, ranges, token = 0, tipOffset;
  marker = new THREE.Mesh(new THREE.SphereGeometry(0.018, 24, 16), new THREE.MeshStandardMaterial({ color: '#00e5a0', emissive: '#00e5a0', emissiveIntensity: 0.6 }));
  view.scene.add(marker);
  const tipAt = () => tip.getWorldPosition(new THREE.Vector3());

  const bars = () => {
    $('rc-joints').innerHTML = chain.map((c) => {
      const [lo, hi] = limits(c.j), f = (c.q - lo) / (hi - lo), near = f < 0.04 || f > 0.96;
      return `<div class="rc-j${near ? ' near' : ''}"><span>${c.j.name.replace(/_joint$/, '').replace(/_/g, ' ')}</span><i><u style="left:${clamp(f, 0, 1) * 100}%"></u></i><b>${Math.round((c.q * 180) / Math.PI)}°</b></div>`;
    }).join('');
  };
  const solve = () => {
    const miss = solveIK(bot.root, chain, tipAt, target, 60);
    const ok = miss < 0.005; marker.material.color.set(ok ? '#00e5a0' : '#ffb454'); marker.material.emissive.set(ok ? '#00e5a0' : '#ffb454');
    const near = chain.filter((c) => { const [lo, hi] = limits(c.j), f = (c.q - lo) / (hi - lo); return f < 0.04 || f > 0.96; }).length;
    $('rc-status').innerHTML = `<b class="${ok ? 'ok' : 'warn'}">${ok ? 'Reachable' : `Out of reach by ${(miss * 100).toFixed(1)} cm`}</b><span>${near ? `${near} joint${near > 1 ? 's' : ''} at a limit` : 'All joints have room'}</span>`;
    marker.position.copy(target); bars(); view.dirty();
  };
  const sliders = () => ['x', 'y', 'z'].forEach((a) => {
    const el = $('rc-' + a), [lo, hi] = ranges[a];
    el.min = Math.round(lo * 1000); el.max = Math.round(hi * 1000); el.step = 5; el.value = Math.round(target[a] * 1000);
    $('rc-' + a + '-out').textContent = `${Math.round(target[a] * 100)} cm`;
  });

  async function pick(id) {
    const my = ++token; $('rc-load').hidden = false;
    if (bot) view.scene.remove(bot.root);
    if (cloud) { view.scene.remove(cloud); cloud = null; }
    const b = await loadRobot(id); if (my !== token) return;
    bot = b; view.scene.add(bot.root);
    const hinges = bot.joints.filter((j) => j.type === 'hinge' && !/grip|jaw|finger|driver|coupler|spring|follower/i.test(j.name)).slice(0, 7);
    chain = hinges.map((j, i) => ({ j, q: bot.home[j.qposadr] ?? 0 }));
    const last = chain[chain.length - 1].j;
    tip = new THREE.Object3D(); tip.position.set(...last.axis).multiplyScalar(0.1); last.obj.add(tip);
    chain.forEach((c) => setHinge(c.j, c.q)); bot.root.updateWorldMatrix(true, true);
    // measure the workspace by sampling random poses
    const pts = [], box = new THREE.Box3(), saved = chain.map((c) => c.q);
    for (let i = 0; i < 900; i++) { chain.forEach((c) => { const [lo, hi] = limits(c.j); setHinge(c.j, lo + Math.random() * (hi - lo)); }); bot.root.updateWorldMatrix(true, true); const p = tipAt(); pts.push(p); box.expandByPoint(p); }
    chain.forEach((c, i) => { c.q = saved[i]; setHinge(c.j, c.q); }); bot.root.updateWorldMatrix(true, true);
    const geo = new THREE.BufferGeometry().setFromPoints(pts);
    cloud = new THREE.Points(geo, new THREE.PointsMaterial({ color: '#00e5a0', size: 0.012, transparent: true, opacity: 0.55 })); cloud.visible = false; view.scene.add(cloud);
    ranges = { x: [box.min.x, box.max.x], y: [Math.max(0, box.min.y), box.max.y], z: [box.min.z, box.max.z] };
    target.copy(tipAt());
    const sz = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3());
    view.cam.t.set(c.x, Math.max(0.3, c.y * 0.8), c.z); view.cam.r = Math.max(sz.x, sz.y, sz.z) * 1.9 + 0.5; view.grid.scale.setScalar(Math.max(0.4, view.cam.r / 3));
    $('rc-model').textContent = `${hinges.length} joints. The tool point is 10 cm beyond the last joint. Workspace measured by sampling 900 random poses: about ${(sz.x * 100).toFixed(0)} × ${(sz.z * 100).toFixed(0)} × ${(sz.y * 100).toFixed(0)} cm.`;
    $('rc-load').hidden = true; sliders(); solve();
  }
  ['x', 'y', 'z'].forEach((a) => $('rc-' + a).addEventListener('input', (e) => { target[a] = e.target.value / 1000; $('rc-' + a + '-out').textContent = `${Math.round(target[a] * 100)} cm`; solve(); }));
  sel.addEventListener('change', () => pick(sel.value));
  $('rc-sample').addEventListener('click', () => { if (cloud) { cloud.visible = !cloud.visible; $('rc-sample').textContent = cloud.visible ? 'Hide reach' : 'Sample reach'; view.dirty(); } });
  $('rc-reset').addEventListener('click', () => { chain.forEach((c) => { c.q = bot.home[c.j.qposadr] ?? 0; setHinge(c.j, c.q); }); bot.root.updateWorldMatrix(true, true); target.copy(tipAt()); sliders(); solve(); });
  await pick(ARMS[0].id);
}

/* ───────── gait lab ───────── */
const LEGS = ['FL', 'FR', 'RL', 'RR'];
const GAITS = {
  walk: { label: 'Walk · one foot at a time', duty: 0.75, off: { FL: 0, RR: 0.25, FR: 0.5, RL: 0.75 } },
  trot: { label: 'Trot · diagonal pairs', duty: 0.5, off: { FL: 0, RR: 0, FR: 0.5, RL: 0.5 } },
  pace: { label: 'Pace · same-side pairs', duty: 0.5, off: { FL: 0, RL: 0, FR: 0.5, RR: 0.5 } },
  bound: { label: 'Bound · front pair, then back pair', duty: 0.4, off: { FL: 0, FR: 0, RL: 0.5, RR: 0.5 } },
};

async function initGait() {
  const view = makeView($('gl-canvas'));
  const bot = await loadRobot('unitree_go2.glb'); view.scene.add(bot.root);
  bot.root.updateWorldMatrix(true, true);
  const box = new THREE.Box3().setFromObject(bot.root), sz = box.getSize(new THREE.Vector3());
  view.cam.t.set(0, sz.y * 0.45, 0); view.cam.r = sz.x * 3.3; view.cam.th = 1.2; view.grid.scale.setScalar(0.6);
  // per leg: thigh + calf joints, the foot point (farthest vertex of the calf subtree), and the standing foot position
  const legs = LEGS.map((L) => {
    const thigh = bot.byName(`${L}_thigh_joint`), calf = bot.byName(`${L}_calf_joint`);
    const inv = new THREE.Matrix4().copy(calf.obj.matrixWorld).invert(); let far = 0; const f = new THREE.Vector3(), v = new THREE.Vector3();
    calf.obj.traverse((o) => { if (!o.isMesh) return; const pos = o.geometry.attributes.position; for (let i = 0; i < pos.count; i += 2) { v.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld).applyMatrix4(inv); if (v.length() > far) { far = v.length(); f.copy(v); } } });
    const foot = new THREE.Object3D(); foot.position.copy(f); calf.obj.add(foot);
    bot.root.updateWorldMatrix(true, true);
    return { L, chain: [{ j: thigh, q: bot.home[thigh.qposadr] ?? 0 }, { j: calf, q: bot.home[calf.qposadr] ?? 0 }], foot, f0: foot.getWorldPosition(new THREE.Vector3()), on: true };
  });
  $('gl-load').hidden = true;
  const sel = $('gl-gait'); sel.innerHTML = Object.entries(GAITS).map(([k, g]) => `<option value="${k}">${g.label}</option>`).join(''); sel.value = 'trot';
  const read = () => ({ stride: $('gl-stride').value / 100, step: $('gl-step').value / 100, hz: $('gl-freq').value / 10 });
  const outs = () => { const p = read(); $('gl-stride-out').textContent = `${Math.round(p.stride * 100)} cm`; $('gl-step-out').textContent = `${Math.round(p.step * 100)} cm`; $('gl-freq-out').textContent = `${p.hz.toFixed(1)} per second`; };
  const chart = $('gl-chart'), cg = chart.getContext('2d');
  let phase = 0, gait = GAITS.trot, accum = 0;
  const drawChart = () => {
    const W = chart.width, H = chart.height, rowH = (H - 22) / 4;
    cg.clearRect(0, 0, W, H); cg.font = '12px "Share Tech Mono", monospace';
    LEGS.forEach((L, i) => {
      const y = 10 + i * rowH; cg.fillStyle = '#9fb6ad'; cg.fillText(L, 4, y + rowH * 0.62);
      for (let c = 0; c < 2; c++) {
        const o = gait.off[L], x0 = 36 + ((W - 44) / 2) * c, w = (W - 44) / 2;
        // stance covers [o, o+duty) of the cycle, wrapping
        const s = o, e = o + gait.duty;
        const seg = (a, b) => { cg.fillStyle = '#00e5a0'; cg.fillRect(x0 + a * w, y + 4, (b - a) * w - 1, rowH - 10); };
        if (e <= 1) seg(s, e); else { seg(s, 1); seg(0, e - 1); }
      }
    });
    const x = 36 + ((phase % 1) * (W - 44)) / 2; cg.strokeStyle = '#ffb454'; cg.lineWidth = 2; cg.beginPath(); cg.moveTo(x, 4); cg.lineTo(x, H - 18); cg.stroke();
    cg.fillStyle = '#6f8a80'; cg.fillText('one cycle', 36, H - 4); cg.fillText('next cycle', 36 + (W - 44) / 2, H - 4);
  };
  const stats = () => {
    const p = read(), down = legs.filter((l) => l.on).length;
    $('gl-stats').innerHTML = `<b>${(p.stride * p.hz).toFixed(2)} m/s</b><span>body speed = stride × cycles per second</span><span>${Math.round(gait.duty * 100)}% of each cycle on the ground · ${down} ${down === 1 ? 'foot' : 'feet'} down now</span>`;
  };
  const step = (dt) => {
    const p = read(); phase += dt * p.hz; accum += dt * p.hz * p.stride; view.grid.position.x = -(accum % 0.2);
    legs.forEach((l) => {
      const u = (((phase - gait.off[l.L]) % 1) + 1) % 1, tgt = l.f0.clone();
      if (u < gait.duty) { tgt.x += p.stride * (0.5 - u / gait.duty); l.on = true; }
      else { const v = (u - gait.duty) / (1 - gait.duty); tgt.x += -p.stride / 2 + p.stride * (v - Math.sin(2 * Math.PI * v) / (2 * Math.PI)); tgt.y += p.step * Math.sin(Math.PI * v); l.on = false; }
      solveIK(bot.root, l.chain, () => l.foot.getWorldPosition(new THREE.Vector3()), tgt, 6);
    });
    bot.root.updateWorldMatrix(true, true);
    drawChart(); if (Math.floor(phase * 8) !== Math.floor((phase - dt * p.hz) * 8)) stats();
    return true;
  };
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  view.frame((dt) => (reduce ? false : step(dt)));
  sel.addEventListener('change', () => { gait = GAITS[sel.value]; drawChart(); stats(); });
  ['stride', 'step', 'freq'].forEach((k) => $('gl-' + k).addEventListener('input', () => { outs(); if (reduce) { step(0.0); view.dirty(); } stats(); }));
  outs(); step(0); stats(); view.dirty();
}

let started = false;
export function initWorkbench() {
  if (started) return; started = true;
  const lazy = (id, fn) => {
    const el = $(id);
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); fn().catch((err) => { console.warn(err); const l = el.parentElement.querySelector('.td-load'); if (l) { l.hidden = false; l.textContent = 'This tool needs WebGL.'; } }); } }, { rootMargin: '300px' });
    io.observe(el);
  };
  lazy('rc-canvas', initReach); lazy('gl-canvas', initGait);
}
