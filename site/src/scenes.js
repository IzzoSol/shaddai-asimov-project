import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { loadRobot } from './models.js';
import { modules } from './data/modules.js';

// One entry per page header. build(ctx) adds real models and props and returns
// { update(t, dt) } for per-frame motion. Configuration only; the engine is stage.js.
const TAU = Math.PI * 2;

function spawn(ctx, it) {
  const p = ctx.item(it).then((rec) => {
    const { bot, holder } = rec;
    const ph = it.phase ?? 0;
    ctx.updaters.push((t) => {
      switch (it.mo) {
        case 'wave': ctx.motions.wave(bot, t); break;
        case 'human': ctx.motions.human(bot, t, ph); break;
        case 'arm': ctx.motions.arm(bot, t, ph, it.amp, it.speed); break;
        case 'trot': {
          if (it.path) {
            const { cx, cz, rx, rz, w } = it.path;
            const a = ph + t * w;
            const x = cx + Math.cos(a) * rx, z = cz + Math.sin(a) * rz;
            holder.position.set(x, ctx.heightAt(x, z) + (it.y || 0), z);
            holder.rotation.y = Math.atan2(-Math.sin(a) * rx * Math.sign(w), Math.cos(a) * rz * Math.sign(w));
          }
          ctx.motions.trot(bot, t, it.gait || 7, it.amp);
          break;
        }
        case 'turn': holder.rotation.y = (it.yaw || 0) + Math.sin(t * 0.3 + ph) * 0.5; break;
        case 'custom': it.fn(bot, t, rec); break;
        default: break;
      }
    });
    return rec;
  });
  ctx.pending.push(p);
  return p;
}

async function cloudTwin(ctx, { m, h, x = 0, z = 0, y = 0, yaw = 0, count = 24000, a = '#00e5a0', b = '#eafff6', size, alpha }) {
  const bot = await loadRobot(m);
  bot.fit(h);
  const cl = ctx.cloud(bot, count, a, b, { size, alpha });
  const pivot = new THREE.Group();
  pivot.rotation.y = Math.PI / 2;
  pivot.add(cl.points);
  const holder = new THREE.Group();
  holder.add(pivot);
  holder.position.set(x, y, z);
  holder.rotation.y = yaw;
  ctx.scene.add(holder);
  ctx.updaters.push((t) => cl.scan(t));
  return { holder, cl };
}

function stations(ctx, list, { cones = true, r = 1.25 } = {}) {
  for (const it of list) {
    ctx.pedestal(it.x, it.z, it.pr || r);
    if (cones) ctx.cone(it.x, it.z, 9, 1.5, ctx.accent, 0.075);
    spawn(ctx, { y: 0.22, ...it });
  }
}

// ── forest: instanced low-poly pines on the terrain ──
function pines(ctx, { count = 460, clear = 8.5 }) {
  const jit = (g, a) => { const p = g.attributes.position; for (let i = 0; i < p.count; i++) { p.setX(i, p.getX(i) + (ctx.rng() - 0.5) * a); p.setZ(i, p.getZ(i) + (ctx.rng() - 0.5) * a); } return g; };
  const paint = (g, c1, c2) => {
    const p = g.attributes.position, col = new Float32Array(p.count * 3), a = new THREE.Color(c1), b = new THREE.Color(c2), c = new THREE.Color();
    let lo = 1e9, hi = -1e9; for (let i = 0; i < p.count; i++) { lo = Math.min(lo, p.getY(i)); hi = Math.max(hi, p.getY(i)); }
    for (let i = 0; i < p.count; i++) { c.copy(a).lerp(b, (p.getY(i) - lo) / (hi - lo + 1e-6)); col.set([c.r, c.g, c.b], i * 3); }
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    return g;
  };
  const trunk = paint(new THREE.CylinderGeometry(0.1, 0.2, 1.3, 6).translate(0, 0.65, 0), '#1a0f0a', '#2b1a12');
  const tiers = [[1.15, 1.7, 1.5], [0.9, 1.5, 2.4], [0.62, 1.3, 3.2]].map(([r, h, y]) => paint(jit(new THREE.ConeGeometry(r, h, 7, 1).translate(0, y, 0), 0.18), '#06241a', '#127a4e'));
  const geo = mergeGeometries([trunk, ...tiers].map((g) => g.index ? g : g));
  const mat = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, flatShading: true });
  const mesh = new THREE.InstancedMesh(geo, mat, count);
  const o = new THREE.Object3D(), col = new THREE.Color();
  let n = 0;
  for (let tries = 0; tries < count * 4 && n < count; tries++) {
    const a = ctx.rng() * TAU, r = clear + Math.pow(ctx.rng(), 0.6) * 34;
    const x = Math.cos(a) * r, z = Math.sin(a) * r - 2;
    if (z > 1 && Math.abs(x) < 26) continue;
    const s = 0.5 + ctx.rng() * 0.9;
    o.position.set(x, ctx.heightAt(x, z) - 0.1, z);
    o.rotation.set(0, ctx.rng() * TAU, 0);
    o.scale.set(s, s * (0.9 + ctx.rng() * 0.6), s);
    o.updateMatrix();
    mesh.setMatrixAt(n, o.matrix);
    col.setHSL(0.4 + ctx.rng() * 0.06, 0.5, 0.32 + ctx.rng() * 0.3);
    mesh.setColorAt(n, col);
    n++;
  }
  mesh.count = n;
  ctx.scene.add(mesh);
  ctx.track(geo); ctx.track(mat);
}

function boulders(ctx, count = 90, clear = 11) {
  const geo = new THREE.IcosahedronGeometry(1, 1);
  const p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) { const k = 0.75 + ctx.rng() * 0.5; p.setXYZ(i, p.getX(i) * k, p.getY(i) * k * 0.7, p.getZ(i) * k); }
  geo.computeVertexNormals();
  const mat = new THREE.MeshStandardMaterial({ color: '#0e2a24', roughness: 0.95, flatShading: true });
  const mesh = new THREE.InstancedMesh(geo, mat, count);
  const o = new THREE.Object3D();
  let n = 0;
  for (let tries = 0; tries < count * 4 && n < count; tries++) {
    const a = ctx.rng() * TAU, r = clear + ctx.rng() * 28;
    const x = Math.cos(a) * r, z = Math.sin(a) * r - 2;
    if (z > 6 && Math.abs(x) < 14) continue;
    const s = 0.3 + Math.pow(ctx.rng(), 2.2) * 2.1;
    o.position.set(x, ctx.heightAt(x, z) + s * 0.1, z);
    o.rotation.set(ctx.rng() * 3, ctx.rng() * 3, ctx.rng() * 3);
    o.scale.setScalar(s);
    o.updateMatrix();
    mesh.setMatrixAt(n++, o.matrix);
  }
  mesh.count = n;
  ctx.scene.add(mesh);
  ctx.track(geo); ctx.track(mat);
}

// ── CAD: pull a model apart along the line from its centre to each part ──
function explodable(ctx, rec, accent) {
  const { bot } = rec;
  const root = bot.root;
  root.updateWorldMatrix(true, true);
  const box = new THREE.Box3().setFromObject(root);
  const centre = box.getCenter(new THREE.Vector3());
  const parts = [];
  const edgeMat = new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.9 });
  root.traverse((m) => {
    if (!m.isMesh) return;
    m.material = m.material.clone();
    m.material.transparent = true; m.material.opacity = 0.82; m.material.metalness = 0.55; m.material.roughness = 0.4;
    const edges = new THREE.LineSegments(new THREE.EdgesGeometry(m.geometry, 28), edgeMat);
    m.add(edges);
    const wc = new THREE.Box3().setFromObject(m).getCenter(new THREE.Vector3());
    const dir = wc.clone().sub(centre);
    const wp = m.getWorldPosition(new THREE.Vector3());
    const l0 = m.parent.worldToLocal(wp.clone());
    const l1 = m.parent.worldToLocal(wp.clone().add(dir.multiplyScalar(0.55)));
    parts.push({ m, base: m.position.clone(), off: l1.sub(l0) });
  });
  ctx.track(edgeMat);
  return (k) => parts.forEach((p) => p.m.position.copy(p.base).addScaledVector(p.off, k));
}

export const SCENES = {
  // ───────── Humanoids: a lineup on lit plinths ─────────
  humanoids: {
    accent: '#00e5a0', cam: { r: 14.5, y: 3.2, ty: 1.9, swing: 0.22 },
    build(ctx) {
      stations(ctx, [
        { m: 'berkeley_humanoid.glb', h: 2.7, x: -6.4, z: -1.6, mo: 'human', phase: 0.5 },
        { m: 'unitree_h1.glb', h: 3.5, x: -3.2, z: -0.6, mo: 'human', phase: 1.4 },
        { m: 'unitree_g1.glb', h: 2.8, x: 0, z: 0.4, mo: 'wave' },
        { m: 'booster_t1.glb', h: 2.6, x: 3.1, z: -0.6, mo: 'human', phase: 2.2 },
        { m: 'pal_talos.glb', h: 3.7, x: 6.4, z: -1.6, mo: 'human', phase: 3 },
      ]);
    },
  },

  // ───────── Quadrupeds: a rough yard, five walkers on their own loops ─────────
  quadrupeds: {
    accent: '#5dffb4', cam: { r: 13, y: 3.2, ty: 1.0, swing: 0.25 }, fog: 0.024,
    terrain: { amp: 3.4, flat: 12, low: '#04120d', high: '#123b2d' },
    build(ctx) {
      boulders(ctx, 120, 14);
      const walkers = [
        ['unitree_go2.glb', 1.5, -7.5], ['anymal_c.glb', 2.6, -3.8], ['spot.glb', 2.7, 0], ['unitree_go1.glb', 1.45, 3.8], ['unitree_go1.glb', 1.3, 7.5],
      ];
      walkers.forEach(([m, h, cx], i) => spawn(ctx, {
        m, h, mo: 'trot', phase: i * 1.3, gait: 6 + (i % 3), amp: m === 'spot.glb' ? 0.28 : 0.32,
        x: cx, z: -1.5, path: { cx, cz: -2.2 + (i % 2) * 1.2, rx: 1.2, rz: 1.5, w: i % 2 ? -0.5 : 0.5 },
      }));
    },
  },

  // ───────── Arms: a row of six on plinths ─────────
  arms: {
    accent: '#00e5a0', cam: { r: 16, y: 3.6, ty: 1.8, swing: 0.22 },
    build(ctx) {
      stations(ctx, [
        { m: 'franka_panda.glb', h: 3.3, x: -8, z: -0.4, mo: 'arm', phase: 0 },
        { m: 'ur5e.glb', h: 3.0, x: -4.8, z: -0.8, mo: 'arm', phase: 1.1 },
        { m: 'xarm7.glb', h: 3.1, x: -1.6, z: -0.2, mo: 'arm', phase: 2.2 },
        { m: 'kinova_gen3.glb', h: 3.3, x: 1.6, z: -0.8, mo: 'arm', phase: 3.3 },
        { m: 'kuka_iiwa14.glb', h: 3.5, x: 4.8, z: -0.2, mo: 'arm', phase: 4.4 },
        { m: 'unitree_z1.glb', h: 2.2, x: 8, z: -0.8, mo: 'arm', phase: 5.5 },
      ], { r: 1.05 });
    },
  },

  // ───────── Simulation: a collision-hull view next to the visual model, plus a drone ─────────
  sim: {
    accent: '#5ad7ff', gridScale: 0.8, cam: { r: 13, y: 3.2, ty: 1.7, swing: 0.3 }, reflect: true,
    build(ctx) {
      const wire = new THREE.MeshBasicMaterial({ color: '#5ad7ff', wireframe: true, transparent: true, opacity: 0.5 });
      const fill = new THREE.MeshBasicMaterial({ color: '#06202a', transparent: true, opacity: 0.7, polygonOffset: true, polygonOffsetFactor: 1 });
      ctx.track(wire); ctx.track(fill);
      spawn(ctx, { m: 'unitree_g1.glb', h: 3.4, x: -3.2, z: -0.6, y: 0.22, mo: 'wave' });
      ctx.pedestal(-3.2, -0.6, 1.3); ctx.pedestal(0.4, -0.6, 1.3);
      // the same model drawn as its triangle mesh, the view a physics engine works from
      ctx.pending.push(ctx.item({ m: 'unitree_g1.glb', h: 3.4, x: 0.4, z: -0.6, y: 0.22, yaw: 0 }).then((rec) => {
        const ms = []; rec.bot.root.traverse((o) => { if (o.isMesh) ms.push(o); });
        ms.forEach((o) => { o.material = wire; o.add(new THREE.Mesh(o.geometry, fill)); });
        ctx.updaters.push((t) => ctx.motions.wave(rec.bot, t));
      }));
      spawn(ctx, { m: 'agility_cassie.glb', h: 3.0, x: -6.8, z: -1.6, mo: 'turn', yaw: 0.3 });
      spawn(ctx, { m: 'unitree_go1.glb', h: 1.1, x: 6.2, z: 1.5, mo: 'trot', phase: 0, path: { cx: 6.2, cz: 0.6, rx: 1.4, rz: 1.1, w: 0.6 } });
      // a drone flying a figure-eight, with its own flight trail
      const trailN = 140, trail = new Float32Array(trailN * 3);
      const tg = new THREE.BufferGeometry(); tg.setAttribute('position', new THREE.BufferAttribute(trail, 3));
      const tm = new THREE.LineBasicMaterial({ color: '#8ee7ff', transparent: true, opacity: 0.65, blending: THREE.AdditiveBlending });
      const line = new THREE.Line(tg, tm); line.frustumCulled = false; ctx.scene.add(line); ctx.track(tg); ctx.track(tm);
      spawn(ctx, {
        m: 'skydio_x2.glb', h: 0.9, x: 0, z: 0, y: 3.4, mo: 'custom',
        fn(bot, t, rec) {
          const a = t * 0.55, x = 6 * Math.sin(a), z = -2.5 + 2.6 * Math.sin(2 * a), y = 3.4 + Math.sin(a * 1.7) * 0.35;
          rec.holder.position.set(x, y, z);
          rec.holder.rotation.set(Math.cos(2 * a) * 0.12, Math.atan2(Math.cos(a) * 6, Math.cos(2 * a) * 5.2), Math.sin(a) * 0.18);
          for (let i = 0; i < trailN - 1; i++) { trail[i * 3] = trail[(i + 1) * 3]; trail[i * 3 + 1] = trail[(i + 1) * 3 + 1]; trail[i * 3 + 2] = trail[(i + 1) * 3 + 2]; }
          trail.set([x, y, z], (trailN - 1) * 3); tg.attributes.position.needsUpdate = true;
        },
      });
    },
  },

  // ───────── NVIDIA Physical AI: act in the world, see it as a point cloud ─────────
  nvidia: {
    accent: '#9dff72', exposure: 0.7, bloom: 0.3, cam: { r: 12.5, y: 3, ty: 1.8, swing: 0.25 },
    build(ctx) {
      ctx.pedestal(-4.4, -0.8, 1.3); ctx.pedestal(0.2, -0.4, 1.2); ctx.pedestal(4.6, -0.8, 1.3);
      ctx.pending.push(cloudTwin(ctx, { m: 'lo-unitree_g1.glb', h: 3.6, x: -4.4, z: -0.8, y: 0.22, yaw: 0.2, count: 22000, a: '#6fd13a', b: '#f2ffe6', size: 0.042, alpha: 0.34 }));
      spawn(ctx, { m: 'franka_fr3.glb', h: 3.3, x: 0.2, z: -0.4, y: 0.22, mo: 'arm', phase: 0.6, amp: 0.6 });
      spawn(ctx, { m: 'unitree_g1.glb', h: 3.6, x: 4.6, z: -0.8, y: 0.22, yaw: -0.2, mo: 'wave' });
      ctx.cone(-4.4, -0.8, 9, 2.2, '#9dff72', 0.12);
    },
  },

  // ───────── CAD & hardware: parts pulled apart, drawn with their edges ─────────
  cad: {
    accent: '#7ab8ff', gridScale: 0.6, cam: { r: 12, y: 3, ty: 1.9, swing: 0.25 }, bloom: 0.65,
    build(ctx) {
      ctx.pedestal(-3, -0.5, 1.5); ctx.pedestal(3.2, -0.5, 1.5);
      ctx.pending.push((async () => {
        const a = await ctx.item({ m: 'so_arm100.glb', h: 3.4, x: -3, z: -0.5, y: 0.22 });
        const b = await ctx.item({ m: 'trossen_wx250s.glb', h: 3.2, x: 3.2, z: -0.5, y: 0.22 });
        const exA = explodable(ctx, a, ctx.accent), exB = explodable(ctx, b, ctx.accent);
        ctx.updaters.push((t) => {
          const k = 0.5 - 0.5 * Math.cos(t * 0.55);
          exA(k * 1.15); exB(k * 1.15);
          armHold(a.bot, t, 0); armHold(b.bot, t, 1.7);
        });
      })());
    },
  },

  // ───────── Health & assistive: a mobile manipulator, a service robot and a dexterous hand ─────────
  health: {
    accent: '#7affd9', fog: 0.026, cam: { r: 12.5, y: 2.8, ty: 1.9, swing: 0.28 },
    build(ctx) {
      ctx.pedestal(-4.7, -0.6, 1.2);
      ctx.cone(-4.7, -0.6, 9, 1.6, ctx.accent, 0.08);
      spawn(ctx, { m: 'kinova_gen3.glb', h: 3.3, x: -4.7, z: -0.6, y: 0.22, mo: 'arm', phase: 0.8, amp: 0.5 });
      spawn(ctx, {
        m: 'stretch3.glb', h: 3.8, x: 0, z: -0.3, mo: 'custom',
        fn(bot, t) {
          const s = 0.5 + 0.5 * Math.sin(t * 0.6);
          bot.pose('home', { joint_lift: 0.25 + 0.5 * s, joint_arm_l0: 0.05 * s, joint_arm_l1: 0.05 * s, joint_arm_l2: 0.05 * s, joint_arm_l3: 0.05 * s, joint_wrist_yaw: Math.sin(t * 0.9) * 0.7, joint_head_pan: Math.sin(t * 0.4) * 0.6 });
        },
      });
      spawn(ctx, { m: 'pal_tiago.glb', h: 3.8, x: 4.7, z: -0.6, mo: 'arm', phase: 1, amp: 0.4 });
      // soft panels behind, like a ward at night
      for (let i = -2; i <= 2; i++) {
        const p = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 6), new THREE.MeshBasicMaterial({ color: ctx.accent, transparent: true, opacity: 0.07 + (i === 0 ? 0.05 : 0), blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide }));
        p.position.set(i * 3.6, 3.2, -7); ctx.scene.add(p); ctx.track(p.geometry); ctx.track(p.material);
      }
    },
  },

  // ───────── Forest twin: a field robot among instanced pines, with a drone overhead ─────────
  forest: {
    accent: '#3dff8a', bg: '#02080a', fog: 0.045, exposure: 0.95, cam: { r: 12.5, y: 3, ty: 1.2, swing: 0.3 }, drift: 0.12, seed: 5,
    terrain: { amp: 4.6, flat: 8, low: '#020b07', high: '#0a2619', size: 90, seg: 150 },
    build(ctx) {
      pines(ctx, { count: ctx.small ? 380 : 760, clear: 7.5 });
      ctx.cone(-3, -3, 14, 4, '#9affc4', 0.1); ctx.cone(5, -7, 14, 3.4, '#9affc4', 0.08);
      spawn(ctx, { m: 'spot.glb', h: 2.5, x: -2, z: -1, mo: 'trot', gait: 6, amp: 0.28, path: { cx: -1.5, cz: -1.8, rx: 3.6, rz: 1.8, w: 0.28 } });
      spawn(ctx, { m: 'anymal_c.glb', h: 2.2, x: 3.5, z: -2, mo: 'trot', gait: 7, phase: 2, path: { cx: 3, cz: -3.2, rx: 3, rz: 1.5, w: -0.33 } });
      spawn(ctx, {
        m: 'skydio_x2.glb', h: 0.85, x: 0, z: 0, y: 4.6, mo: 'custom',
        fn(bot, t, rec) { const a = t * 0.35; rec.holder.position.set(Math.cos(a) * 7, 4.4 + Math.sin(a * 2) * 0.3, -3 + Math.sin(a) * 3.5); rec.holder.rotation.set(0.1, -a + Math.PI, 0.12); },
      });
    },
  },

  // ───────── S.A.P.: a reserved bay, a dormant outline under a light ─────────
  sap: {
    accent: '#7cffd0', fog: 0.036, exposure: 1, cam: { r: 11, y: 2.6, ty: 1.7, swing: 0.2 }, shift: 0.14,
    build(ctx) {
      ctx.pedestal(0, -0.6, 1.8); ctx.pedestal(-6, -3, 1.2); ctx.pedestal(6, -3, 1.2);
      ctx.cone(0, -0.6, 10, 3, ctx.accent, 0.16);
      ctx.pending.push(cloudTwin(ctx, { m: 'lo-booster_t1.glb', h: 3.4, x: 0, z: -0.6, y: 0.22, count: 26000, a: '#2fae8c', b: '#d6fff3', size: 0.04, alpha: 0.28 }));
    },
  },

  // ───────── Catalog: a carousel of twelve open models ─────────
  catalog: {
    accent: '#00e5a0', cam: { r: 16.5, y: 4.6, ty: 1.4, swing: 0.08 }, shift: 0.1,
    build(ctx) {
      const ring = new THREE.Group();
      ctx.scene.add(ring);
      const set = [
        ['lo-unitree_h1.glb', 3.2], ['lo-kinova_gen3.glb', 2.7], ['lo-unitree_go1.glb', 1.3], ['lo-booster_t1.glb', 2.6],
        ['lo-xarm7.glb', 2.5], ['lo-pal_talos.glb', 3.4], ['lo-so_arm100.glb', 1.7],
        ['lo-unitree_g1.glb', 2.7], ['lo-kuka_iiwa14.glb', 2.9], ['lo-unitree_z1.glb', 1.5],
      ];
      const R = 8.6;
      set.forEach(([m, h], i) => {
        const a = (i / set.length) * TAU, x = Math.sin(a) * R, z = Math.cos(a) * R;
        spawn(ctx, { m, h, x, z, y: 0, parent: ring, yaw: a, mo: m.includes('go1') ? 'trot' : m.includes('h1') || m.includes('t1') || m.includes('g1') || m.includes('talos') ? 'human' : 'arm', phase: i, gait: 5, amp: 0.2 });
        const ped = ctx.pedestal(x, z, 1.15); ctx.scene.remove(ped); ring.add(ped);
      });
      return { update: (t) => { ring.rotation.y = -t * 0.12; } };
    },
  },

  // ───────── Repo map: an arm at the centre of orbiting data plates ─────────
  repomap: {
    accent: '#00e5a0', cam: { r: 13, y: 3.6, ty: 2.4, swing: 0.22 },
    build(ctx) {
      ctx.pedestal(0, 0, 1.5); ctx.cone(0, 0, 10, 2.6, ctx.accent, 0.12);
      spawn(ctx, { m: 'kinova_gen3.glb', h: 3.4, x: 0, z: 0, y: 0.22, mo: 'arm', phase: 0.4, amp: 0.7, yaw: 0 });
      const rings = new THREE.Group(); ctx.scene.add(rings);
      // each plate is a small glass card carrying a real folder path and its status
      const cards = modules.map((m) => {
        const c = document.createElement('canvas'); c.width = 512; c.height = 300;
        const g = c.getContext('2d');
        g.fillStyle = '#04100d'; g.fillRect(0, 0, 512, 300);
        const grad = g.createLinearGradient(0, 0, 512, 300); grad.addColorStop(0, 'rgba(0,229,160,.28)'); grad.addColorStop(1, 'rgba(0,229,160,0)');
        g.fillStyle = grad; g.fillRect(0, 0, 512, 300);
        g.strokeStyle = m.tone === 'warn' ? '#ffce63' : '#00e5a0'; g.lineWidth = 4; g.strokeRect(6, 6, 500, 288);
        g.fillStyle = g.strokeStyle; g.font = '600 26px "Share Tech Mono", monospace'; g.fillText(String(m.status).toUpperCase().slice(0, 22), 28, 56);
        g.fillStyle = '#eafff6'; g.font = '700 54px Rajdhani, sans-serif';
        const words = String(m.title).split(' '); let line = '', y = 128;
        for (const w of words) { if (g.measureText(line + w).width > 440) { g.fillText(line, 28, y); line = ''; y += 54; } line += w + ' '; }
        g.fillText(line, 28, y);
        g.fillStyle = '#8fb3a6'; g.font = '24px "Share Tech Mono", monospace'; g.fillText(String(m.path).slice(0, 34), 28, 272);
        const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
        return tex;
      });
      const geo = new THREE.PlaneGeometry(1.7, 1.0);
      const mats = cards.map((tex) => new THREE.MeshBasicMaterial({ map: tex, side: THREE.DoubleSide, transparent: true, opacity: 0.92, toneMapped: false }));
      const defs = [[5.2, 2.0, 7, 0.16], [7.4, 3.5, 10, -0.11], [9.8, 5.0, 13, 0.08]];
      let k = 0;
      const groups = defs.map(([r, y, n, w]) => {
        const g = new THREE.Group(); g.position.y = y;
        for (let i = 0; i < n; i++) {
          const a = (i / n) * TAU;
          const m = new THREE.Mesh(geo, mats[k++ % mats.length]);
          m.position.set(Math.sin(a) * r, Math.sin(i * 1.7) * 0.3, Math.cos(a) * r);
          m.rotation.y = a;
          g.add(m);
        }
        rings.add(g); return { g, w };
      });
      ctx.track(geo); mats.forEach((m) => ctx.track(m)); cards.forEach((t) => ctx.track(t));
      return { update: (t) => groups.forEach(({ g, w }) => (g.rotation.y = t * w)) };
    },
  },

  // ───────── Roadmap: a staircase of platforms, small arms up to humanoids ─────────
  roadmap: {
    accent: '#00e5a0', cam: { r: 14, y: 3.2, ty: 2.0, swing: 0.28 },
    build(ctx) {
      const steps = [
        ['trossen_wx250s.glb', 1.7, 'arm'], ['so_arm100.glb', 1.9, 'arm'], ['unitree_go1.glb', 1.3, 'trot'],
        ['unitree_z1.glb', 1.8, 'arm'], ['unitree_h1.glb', 3.2, 'human'], ['booster_t1.glb', 2.8, 'human'],
      ];
      steps.forEach(([m, h, mo], i) => {
        const x = -7.2 + i * 2.9, top = 0.25 + i * 0.32;
        const geo = new RoundedBoxGeometry(2.4, top, 2.2, 3, 0.05);
        const mat = new THREE.MeshStandardMaterial({ color: '#0b1c19', metalness: 0.8, roughness: 0.35 });
        const b = new THREE.Mesh(geo, mat); b.position.set(x, top / 2, -0.8); ctx.scene.add(b); ctx.track(geo); ctx.track(mat);
        const ring = new THREE.Mesh(new THREE.RingGeometry(0.9, 0.98, 64), new THREE.MeshBasicMaterial({ color: ctx.accent, transparent: true, opacity: 0.8, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false }));
        ring.rotation.x = -Math.PI / 2; ring.position.set(x, top + 0.01, -0.8); ctx.scene.add(ring); ctx.track(ring.geometry); ctx.track(ring.material);
        spawn(ctx, { m, h, x, z: -0.8, y: top, mo, phase: i * 1.2, gait: 5, amp: 0.2, path: mo === 'trot' ? { cx: x, cz: -0.8, rx: 0.5, rz: 0.4, w: 0.6 } : undefined });
      });
    },
  },
};

// an arm that holds the pose but breathes slightly while taken apart
function armHold(bot, t, ph) {
  const q = bot.home.slice();
  bot.joints.forEach((j, i) => { if (j.type === 'hinge' && !/jaw|finger|gripper/i.test(j.name) && j.range) q[j.qposadr] = Math.min(j.range[1] - 0.05, Math.max(j.range[0] + 0.05, q[j.qposadr] + Math.sin(t * 0.5 + ph + i) * 0.25)); });
  bot.apply(q);
}
