import * as THREE from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { MeshSurfaceSampler } from 'three/examples/jsm/math/MeshSurfaceSampler.js';
import { ImprovedNoise } from 'three/examples/jsm/math/ImprovedNoise.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { loadRobot } from './models.js';
import { SCENES } from './scenes.js';

// A reusable cinematic stage: real robot models on a lit, reflective floor with
// volumetric light cones, drifting particles, bloom and a slow camera move.
// One stage lives at a time (the page header). Everything is disposed on leave.
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const ease = (x) => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
const SKIP = /finger|gripper|wheel|caster|rubber|driver|knuckle|spring|achilles|crank|rod|tarsus|plantar|heel|jaw|inner|motor|ankle|foot/i;

export async function mountStage(canvas, id, { thumb = false, a0, r: rOverride } = {}) {
  const cfg = SCENES[id];
  if (!cfg) return { dispose() {} };
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const small = matchMedia('(max-width: 760px), (pointer: coarse)').matches;
  const accent = new THREE.Color(cfg.accent || '#00e5a0');

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !small, powerPreference: 'high-performance', preserveDrawingBuffer: thumb });
  renderer.setPixelRatio(thumb ? 1 : Math.min(devicePixelRatio, small ? 1.5 : 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = cfg.exposure || 0.72;

  const scene = new THREE.Scene();
  const bg = new THREE.Color(cfg.bg || '#03090a');
  scene.background = bg;
  scene.fog = new THREE.FogExp2(bg, cfg.fog ?? 0.032);

  const pmrem = new THREE.PMREMGenerator(renderer);
  const envTex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environment = envTex;
  scene.environmentIntensity = cfg.env ?? 0.32;

  const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 220);
  scene.add(new THREE.HemisphereLight('#bfffe8', '#02100a', 0.45));
  const key = new THREE.DirectionalLight('#e6fff2', 1.25);
  key.position.set(-6, 12, 8);
  scene.add(key);
  const rim = new THREE.PointLight(accent, 45, 40, 1.5);
  rim.position.set(7, 4.5, -7);
  scene.add(rim);
  const fill = new THREE.PointLight('#ffb15e', 8, 30, 1.8);
  fill.position.set(-8, 3, 5);
  scene.add(fill);

  const disposables = [];
  const updaters = [];
  const track = (o) => { disposables.push(o); return o; };
  const rng = mulberry(cfg.seed || 11);

  // ── floor ──
  let floorY = 0;
  let heightAt = () => 0;
  if (cfg.terrain) {
    const T = makeTerrain(cfg.terrain, accent);
    scene.add(T.mesh);
    heightAt = T.heightAt;
    track(T.mesh.geometry); track(T.mesh.material);
  } else {
    if (!small && cfg.reflect !== false) {
      const refl = new Reflector(new THREE.CircleGeometry(36, 48), {
        textureWidth: 640, textureHeight: 360, clipBias: 0.003, color: new THREE.Color('#3a4f49'),
      });
      refl.rotation.x = -Math.PI / 2;
      scene.add(refl);
      track(refl.geometry);
    }
    const dim = new THREE.Mesh(
      new THREE.CircleGeometry(36, 64),
      new THREE.MeshStandardMaterial({ color: '#04120d', roughness: 0.85, metalness: 0.3, transparent: true, opacity: small || cfg.reflect === false ? 1 : 0.8 })
    );
    dim.rotation.x = -Math.PI / 2;
    dim.position.y = 0.004;
    scene.add(dim);
    track(dim.geometry); track(dim.material);
  }
  const grid = new THREE.Mesh(new THREE.CircleGeometry(30, 64), gridMaterial(accent, cfg.gridScale || 1));
  grid.rotation.x = -Math.PI / 2;
  grid.position.y = 0.02;
  scene.add(grid);
  track(grid.geometry); track(grid.material);
  updaters.push((t) => { grid.material.uniforms.uTime.value = t; });

  // ── particles ──
  const N = small ? 220 : 520;
  const sp = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) { sp[i * 3] = (rng() - 0.5) * 36; sp[i * 3 + 1] = rng() * 9; sp[i * 3 + 2] = (rng() - 0.5) * 30 - 4; }
  const spGeo = new THREE.BufferGeometry();
  spGeo.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  const spMat = new THREE.PointsMaterial({ color: accent.clone().lerp(new THREE.Color('#fff'), 0.4), size: 0.055, transparent: true, opacity: 0.75, blending: THREE.AdditiveBlending, depthWrite: false });
  scene.add(new THREE.Points(spGeo, spMat));
  track(spGeo); track(spMat);
  updaters.push((t, dt) => {
    const p = spGeo.attributes.position;
    for (let i = 0; i < N; i++) { let y = p.getY(i) + dt * (cfg.drift ?? 0.22); if (y > 9) y = 0; p.setY(i, y); }
    p.needsUpdate = true;
  });

  // ── helpers handed to scene builders ──
  const ctx = {
    THREE, scene, camera, accent, rng, small, reduce, heightAt, updaters, track, renderer,
    holders: [], pending: [],
    cone(x, z, h = 8, r = 2.6, color = accent, a = 0.2) {
      const geo = new THREE.ConeGeometry(r, h, 40, 1, true).translate(0, -h / 2, 0);
      const mat = new THREE.ShaderMaterial({
        transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
        uniforms: { uC: { value: new THREE.Color(color) }, uA: { value: a }, uH: { value: h } },
        vertexShader: 'varying float vY; varying vec3 vN; void main(){ vY = position.y; vN = normalize(normalMatrix*normal); vec4 mv = modelViewMatrix*vec4(position,1.); gl_Position = projectionMatrix*mv; vN = normalize(vN); }',
        fragmentShader: 'uniform vec3 uC; uniform float uA; uniform float uH; varying float vY; varying vec3 vN; void main(){ float k = clamp(1.+vY/uH,0.,1.); float f = pow(1.-abs(vN.z),1.4); gl_FragColor = vec4(uC, uA*k*k*(0.35+f)); }',
      });
      const m = new THREE.Mesh(geo, mat);
      m.position.set(x, h, z);
      scene.add(m); track(geo); track(mat);
      return m;
    },
    pedestal(x, z, r = 1.5, y = 0) {
      const g = new THREE.Group();
      const body = new THREE.Mesh(
        new THREE.CylinderGeometry(r, r * 1.06, 0.22, 56),
        new THREE.MeshStandardMaterial({ color: '#0b1c19', metalness: 0.85, roughness: 0.32 })
      );
      body.position.y = y + 0.11;
      const ring = new THREE.Mesh(
        new THREE.RingGeometry(r * 0.86, r * 0.93, 72),
        new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: 0.85, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
      );
      ring.rotation.x = -Math.PI / 2;
      ring.position.y = y + 0.225;
      g.add(body, ring);
      g.position.set(x, 0, z);
      scene.add(g);
      track(body.geometry); track(body.material); track(ring.geometry); track(ring.material);
      return g;
    },
    // spawn a real model: returns {bot, holder}; popped in as soon as the GLB arrives
    async item(it) {
      const bot = await loadRobot(it.m);
      bot.fit(it.h);
      const pivot = new THREE.Group();
      pivot.rotation.y = Math.PI / 2; // Menagerie robots face -X in glTF; turn them to face +Z
      pivot.add(bot.root);
      const holder = new THREE.Group();
      holder.add(pivot);
      holder.position.set(it.x || 0, (it.y || 0) + heightAt(it.x || 0, it.z || 0), it.z || 0);
      holder.rotation.y = it.yaw ?? -(it.x || 0) * 0.05;
      holder.scale.setScalar(0.001);
      (it.parent || scene).add(holder);
      const rec = { ...it, bot, holder, born: -1, base: holder.position.clone() };
      ctx.holders.push(rec);
      return rec;
    },
    cloud(bot, count, a = '#00e5a0', b = '#eafff6', o = {}) { return pointCloud(ctx, bot, count, a, b, o); },
    motions: { arm: armMotion, human: humanMotion, trot: trotMotion, wave: waveMotion },
    ease, clamp,
  };

  // scene-specific build (adds items, props, per-frame animation)
  const sceneApi = (await cfg.build?.(ctx)) || {};

  // ── post ──
  let composer = null;
  if (!small || thumb) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(512, 512), cfg.bloom ?? 0.45, 0.55, 0.8));
    composer.addPass(new OutputPass());
  }

  // ── sizing: push the models right on wide screens (copy sits left), up on phones ──
  function resize() {
    const w = canvas.clientWidth || 800, h = canvas.clientHeight || 450;
    renderer.setSize(w, h, false);
    composer?.setSize(w, h);
    camera.aspect = w / h;
    camera.fov = w < 760 ? 52 : 40;
    if (thumb) camera.clearViewOffset(); else camera.setViewOffset(w, h, w > h * 1.2 ? -w * (cfg.shift ?? 0.12) : 0, w > h * 1.2 ? 0 : h * 0.16, w, h);
    camera.updateProjectionMatrix();
  }
  const ro = new ResizeObserver(resize);
  ro.observe(canvas);
  resize();

  const mouse = { x: 0, y: 0 };
  const onMove = (e) => { mouse.x = e.clientX / innerWidth - 0.5; mouse.y = e.clientY / innerHeight - 0.5; };
  addEventListener('pointermove', onMove, { passive: true });

  let visible = true;
  const io = new IntersectionObserver(([e]) => (visible = e.isIntersecting));
  io.observe(canvas);

  const rigCfg = { r: 12, y: 2.6, ty: 1.4, tx: 0, tz: 0, a0: 0, swing: 0.3, speed: 0.12, ...(cfg.cam || {}) };
  if (thumb) { rigCfg.swing = 0; if (a0 != null) rigCfg.a0 = a0; rigCfg.r *= rOverride || 0.86; rigCfg.y *= 0.85; }
  const clock = new THREE.Clock();
  let t = 0, raf = 0, alive = true, fpsAcc = 0, fpsN = 0;
  const wall0 = performance.now(); // intro and pop-in follow the wall clock so slow first frames never stall the move
  const target = new THREE.Vector3();

  function frame() {
    if (!alive) return;
    raf = requestAnimationFrame(frame);
    if (!visible && !thumb) { clock.getDelta(); return; }
    const dt = Math.min(clock.getDelta(), 0.05);
    t += reduce ? 0 : dt;
    const tt = thumb ? (cfg.thumbT ?? 3.2) : t;

    for (const rec of ctx.holders) {
      if (rec.born < 0) rec.born = (performance.now() - wall0) / 1000;
      const k = thumb ? 1 : ease(((performance.now() - wall0) / 1000 - rec.born) / 0.9);
      rec.holder.scale.setScalar(Math.max(0.001, k));
    }
    for (const u of updaters) u(tt, dt);
    sceneApi.update?.(tt, dt);

    const intro = thumb ? 1 : ease((performance.now() - wall0) / 2800);
    const ang = rigCfg.a0 + Math.sin(tt * rigCfg.speed) * rigCfg.swing + (thumb ? 0 : mouse.x * 0.35);
    const r = rigCfg.r * (1.35 - 0.35 * intro);
    camera.position.set(rigCfg.tx + Math.sin(ang) * r, rigCfg.y * (1.3 - 0.3 * intro) + mouse.y * -1.2 + Math.sin(tt * 0.2) * 0.12, rigCfg.tz + Math.cos(ang) * r);
    target.set(rigCfg.tx, rigCfg.ty, rigCfg.tz);
    camera.lookAt(target);

    if (composer) composer.render(); else renderer.render(scene, camera);
    if (composer && !thumb) {
      fpsAcc += dt; fpsN++;
      if (fpsAcc > 3) { if (fpsN / fpsAcc < 38) composer = null; fpsAcc = 0; fpsN = 0; }
    }
  }
  frame();

  return {
    ready: Promise.all(ctx.pending),
    dispose() {
      alive = false;
      cancelAnimationFrame(raf);
      ro.disconnect(); io.disconnect();
      removeEventListener('pointermove', onMove);
      sceneApi.dispose?.();
      disposables.forEach((o) => o.dispose?.());
      envTex.dispose(); pmrem.dispose();
      composer?.dispose?.();
      renderer.dispose();
      renderer.forceContextLoss();
    },
  };
}

// ── motion libraries (names matched on the open models' own joint names) ──
export function waveMotion(bot, t) {
  bot.pose('stand', {
    right_shoulder_pitch_joint: 0.2,
    right_shoulder_roll_joint: -0.35 + Math.sin(t * 1.6) * 0.15,
    right_elbow_joint: 1.28 + Math.sin(t * 3.2) * 0.25,
    left_shoulder_roll_joint: 0.2,
    waist_yaw_joint: Math.sin(t * 0.6) * 0.12,
  });
}

export function humanMotion(bot, t, phase = 0, amp = 0.28) {
  const q = bot.home.slice();
  bot.joints.forEach((j, i) => {
    if (j.type !== 'hinge' || SKIP.test(j.name)) return;
    if (!/shoulder|elbow|arm_(left|right)_[1-4]|head|waist|torso/i.test(j.name)) return;
    const [lo, hi] = j.range || [-3, 3];
    const side = /right/i.test(j.name) ? 1 : /left/i.test(j.name) ? -1 : 0.6;
    q[j.qposadr] = clamp(q[j.qposadr] + amp * Math.sin(t * 0.9 + phase + i * 0.7) * (0.6 + 0.4 * side), lo + 0.05, hi - 0.05);
  });
  bot.apply(q);
}

export function armMotion(bot, t, phase = 0, amp = 0.55, speed = 0.55) {
  const q = bot.home.slice();
  let n = 0;
  for (const j of bot.joints) {
    if (j.type !== 'hinge' || SKIP.test(j.name)) continue;
    const [lo, hi] = j.range || [-3, 3];
    const span = (hi - lo) / 2;
    const a = Math.min(amp, span * 0.45);
    q[j.qposadr] = clamp(q[j.qposadr] + a * Math.sin(t * speed + phase + n * 1.1), lo + 0.05, hi - 0.05);
    n++;
  }
  bot.apply(q);
}

const DIAG = /(^|_)(FL|LF|fl|RR|RH|hr)(_|$)|front_left|hind_right/;
export function trotMotion(bot, t, speed = 7, amp = 0.32) {
  const q = bot.home.slice();
  for (const j of bot.joints) {
    if (j.type !== 'hinge') continue;
    const n = j.name;
    const ph = t * speed + (DIAG.test(n) ? 0 : Math.PI);
    const home = q[j.qposadr];
    if (/calf|KFE|knee|_kn$/.test(n)) q[j.qposadr] = home + Math.sign(home || -1) * amp * 1.1 * Math.max(0, Math.cos(ph));
    else if (/_hip_joint$|HAA|abduction|_hx$/.test(n)) q[j.qposadr] = home + Math.sin(ph) * 0.05;
    else if (/thigh|HFE|^hip_|_hy$/.test(n)) q[j.qposadr] = home + amp * Math.sin(ph);
  }
  bot.apply(q);
}

// ── point cloud twin of a model: surface samples with a scanning highlight ──
function pointCloud(ctx, bot, count, ca, cb, o = {}) {
  const { THREE } = ctx;
  bot.root.updateWorldMatrix(true, true);
  const meshes = [];
  bot.root.traverse((o) => { if (o.isMesh && o.geometry?.attributes?.position) meshes.push(o); });
  const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3();
  const areas = meshes.map((m) => {
    const g = m.geometry, p = g.attributes.position, ix = g.index;
    const n = (ix ? ix.count : p.count) / 3;
    let sum = 0;
    for (let i = 0; i < n; i += 1) {
      const a = ix ? ix.getX(i * 3) : i * 3, b = ix ? ix.getX(i * 3 + 1) : i * 3 + 1, c = ix ? ix.getX(i * 3 + 2) : i * 3 + 2;
      A.fromBufferAttribute(p, a).applyMatrix4(m.matrixWorld); B.fromBufferAttribute(p, b).applyMatrix4(m.matrixWorld); C.fromBufferAttribute(p, c).applyMatrix4(m.matrixWorld);
      sum += B.sub(A).cross(C.sub(A)).length() * 0.5;
    }
    return sum;
  });
  const total = areas.reduce((a, b) => a + b, 0) || 1;
  const pos = new Float32Array(count * 3), seed = new Float32Array(count);
  const v = new THREE.Vector3();
  let n = 0;
  meshes.forEach((m, mi) => {
    const k = Math.max(1, Math.round((areas[mi] / total) * count));
    const sampler = new MeshSurfaceSampler(m).build();
    for (let i = 0; i < k && n < count; i++, n++) {
      sampler.sample(v);
      v.applyMatrix4(m.matrixWorld);
      pos.set([v.x, v.y, v.z], n * 3);
      seed[n] = Math.random();
    }
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos.subarray(0, n * 3), 3));
  geo.setAttribute('aSeed', new THREE.BufferAttribute(seed.subarray(0, n), 1));
  const mat = new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uScan: { value: 0 }, uSize: { value: o.size || (ctx.small ? 0.05 : 0.034) }, uAlpha: { value: o.alpha ?? 0.16 }, uA: { value: new THREE.Color(ca) }, uB: { value: new THREE.Color(cb) } },
    vertexShader: `uniform float uTime, uScan, uSize; attribute float aSeed; varying float vG;
      void main(){ vec3 p = position; float d = abs(p.y - uScan); vG = smoothstep(0.22, 0., d);
        p += vec3(sin(uTime*1.7+aSeed*40.), cos(uTime*1.3+aSeed*31.), sin(uTime*1.1+aSeed*23.))*0.006;
        vec4 mv = modelViewMatrix*vec4(p,1.); gl_PointSize = uSize*(1.+vG*0.8)*(420./-mv.z); gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `uniform vec3 uA, uB; uniform float uAlpha; varying float vG;
      void main(){ vec2 c = gl_PointCoord-.5; float a = smoothstep(.5,0.,length(c)); gl_FragColor = vec4(mix(uA,uB,vG)+vG*.15, a*(uAlpha+vG*.28)); }`,
  });
  const points = new THREE.Points(geo, mat);
  ctx.track(geo); ctx.track(mat);
  let h0 = 0, h1 = 1;
  { const b = new THREE.Box3().setFromObject(bot.root); h0 = b.min.y; h1 = b.max.y; }
  return { points, mat, scan: (t) => { mat.uniforms.uTime.value = t; mat.uniforms.uScan.value = h0 + (h1 - h0) * (0.5 + 0.5 * Math.sin(t * 0.9)); } };
}

// ── terrain: flat in the middle, noisy outside, vertex-coloured by height ──
function makeTerrain(o, accent) {
  const size = o.size || 80, seg = o.seg || 130, amp = o.amp ?? 3.2, flat = o.flat ?? 9;
  const noise = new ImprovedNoise();
  const hAt = (x, z) => {
    const r = Math.hypot(x, z);
    const m = clamp((r - flat) / 11, 0, 1);
    const s = m * m * (3 - 2 * m);
    const n = noise.noise(x * 0.07, 3.1, z * 0.07) * 1.0 + noise.noise(x * 0.17, 8.2, z * 0.17) * 0.35 + noise.noise(x * 0.5, 1.7, z * 0.5) * 0.06;
    return n * amp * s + Math.max(0, r - 26) * 0.08 * s;
  };
  const geo = new THREE.PlaneGeometry(size, size, seg, seg);
  geo.rotateX(-Math.PI / 2);
  const p = geo.attributes.position;
  const col = new Float32Array(p.count * 3);
  const lo = new THREE.Color(o.low || '#04120d'), hi = new THREE.Color(o.high || '#0f3a2c'), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i), y = hAt(x, z);
    p.setY(i, y);
    c.copy(lo).lerp(hi, clamp(y / (amp * 0.9) + 0.35, 0, 1));
    col.set([c.r, c.g, c.b], i * 3);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  geo.computeVertexNormals();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92, metalness: 0.05, flatShading: true }));
  return { mesh, heightAt: hAt };
}

// ── shader grid: anti-aliased survey lines with a travelling pulse ──
function gridMaterial(accent, scale) {
  return new THREE.ShaderMaterial({
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    uniforms: { uC: { value: new THREE.Color(accent) }, uTime: { value: 0 }, uS: { value: scale } },
    vertexShader: 'varying vec2 vP; void main(){ vP = position.xy; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }',
    fragmentShader: `uniform vec3 uC; uniform float uTime, uS; varying vec2 vP;
      float line(vec2 p, float s){ vec2 g = abs(fract(p/s-.5)-.5)/fwidth(p/s); return 1.-min(min(g.x,g.y),1.); }
      void main(){ float r = length(vP); float fade = smoothstep(28.,3.,r);
        float l = line(vP, 1.*uS)*.35 + line(vP, 5.*uS)*.55;
        float pulse = smoothstep(.6,0.,abs(fract(r*.06-uTime*.08)-.5)*2.-.0)*.0 + smoothstep(1.2,0.,abs(mod(r-uTime*3.,14.)-7.))*.25;
        gl_FragColor = vec4(uC*(l*(.7+pulse)), l*fade*.75); }`,
  });
}

function mulberry(a) {
  return () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
