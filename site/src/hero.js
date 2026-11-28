import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

// Hero: a plot of trees that grows over "fifteen years" while a small quadruped
// trots a loop and a scan ring sweeps the ground. Budgeted for an Intel HD 620:
// instancing, capped pixel ratio, bloom off on small/coarse screens, paused off-screen.
export function initHero(canvas, { onYear } = {}) {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const small = matchMedia('(max-width: 760px), (pointer: coarse)').matches;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !small, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.5 : 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;

  const scene = new THREE.Scene();
  const bg = new THREE.Color('#03090a');
  scene.background = bg;
  scene.fog = new THREE.FogExp2(bg, 0.045);

  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200);
  camera.position.set(0, 7.5, 22);

  scene.add(new THREE.HemisphereLight('#9fffe0', '#02100a', 0.55));
  const key = new THREE.DirectionalLight('#d7ffe9', 1.4);
  key.position.set(-8, 14, 6);
  scene.add(key);
  const rim = new THREE.PointLight('#00e5a0', 40, 40, 1.6);
  rim.position.set(6, 4, -6);
  scene.add(rim);

  // ground: dark disc + glowing survey grid
  const ground = new THREE.Mesh(
    new THREE.CircleGeometry(40, 64),
    new THREE.MeshStandardMaterial({ color: '#04140f', roughness: 1 })
  );
  ground.rotation.x = -Math.PI / 2;
  scene.add(ground);
  const grid = new THREE.GridHelper(60, 60, '#0f6b4c', '#0a3a2b');
  grid.material.transparent = true;
  grid.material.opacity = 0.45;
  grid.position.y = 0.01;
  scene.add(grid);

  // trees (instanced trunk + crown), jittered planting grid
  const trees = [];
  const rng = mulberry(7);
  for (let x = -9; x <= 9; x += 1.9) {
    for (let z = -12; z <= 6; z += 1.9) {
      if (Math.hypot(x, z + 3) < 3.2) continue; // clearing for the walker
      trees.push({
        x: x + (rng() - 0.5) * 1.1,
        z: z + (rng() - 0.5) * 1.1,
        k: 0.08 + rng() * 0.06,
        max: 0.8 + rng() * 0.6,
        delay: rng() * 2.5,
        spin: rng() * Math.PI,
      });
    }
  }
  const trunkGeo = new THREE.CylinderGeometry(0.06, 0.1, 1, 6).translate(0, 0.5, 0);
  const crownGeo = new THREE.IcosahedronGeometry(0.5, 0);
  const trunks = new THREE.InstancedMesh(trunkGeo, new THREE.MeshStandardMaterial({ color: '#3b2a1c', roughness: 0.9 }), trees.length);
  const crowns = new THREE.InstancedMesh(
    crownGeo,
    new THREE.MeshStandardMaterial({ color: '#1fbf7a', emissive: '#063d27', roughness: 0.6, flatShading: true }),
    trees.length
  );
  scene.add(trunks, crowns);
  const tmp = new THREE.Object3D();
  const col = new THREE.Color();

  function layoutTrees(year) {
    trees.forEach((t, i) => {
      const age = Math.max(0, year - t.delay);
      const g = t.max * (1 - Math.exp(-t.k * 1.6 * age)); // same saturating shape as EduTwin
      const h = 0.05 + g * 3.2;
      tmp.position.set(t.x, 0, t.z);
      tmp.rotation.set(0, t.spin, 0);
      tmp.scale.set(0.6 + g, h, 0.6 + g);
      tmp.updateMatrix();
      trunks.setMatrixAt(i, tmp.matrix);
      const r = 0.15 + g * 1.25;
      tmp.position.set(t.x, h + r * 0.55, t.z);
      tmp.scale.set(r, r * 1.25, r);
      tmp.updateMatrix();
      crowns.setMatrixAt(i, tmp.matrix);
      col.setHSL(0.42 - g * 0.06, 0.75, 0.28 + g * 0.12);
      crowns.setColorAt(i, col);
    });
    trunks.instanceMatrix.needsUpdate = true;
    crowns.instanceMatrix.needsUpdate = true;
    if (crowns.instanceColor) crowns.instanceColor.needsUpdate = true;
  }

  // the walker: box body + 4 two-segment legs, trot gait
  const bot = new THREE.Group();
  const shell = new THREE.MeshStandardMaterial({ color: '#e8f5ee', roughness: 0.35, metalness: 0.2 });
  const dark = new THREE.MeshStandardMaterial({ color: '#0d1a16', roughness: 0.6 });
  const glow = new THREE.MeshBasicMaterial({ color: '#00ffb0' });
  const body = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.28, 0.5), shell);
  body.position.y = 0.62;
  bot.add(body);
  const eye = new THREE.Mesh(new THREE.BoxGeometry(0.04, 0.07, 0.34), glow);
  eye.position.set(0.56, 0.66, 0);
  bot.add(eye);
  const legs = [];
  [[0.42, 0.22], [0.42, -0.22], [-0.42, 0.22], [-0.42, -0.22]].forEach(([lx, lz], i) => {
    const hip = new THREE.Group();
    hip.position.set(lx, 0.55, lz);
    const upper = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.3, 0.08).translate(0, -0.15, 0), dark);
    const knee = new THREE.Group();
    knee.position.y = -0.3;
    const lower = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.28, 0.06).translate(0, -0.14, 0), shell);
    knee.add(lower);
    upper.add(knee);
    hip.add(upper);
    bot.add(hip);
    legs.push({ upper, knee, phase: i === 0 || i === 3 ? 0 : Math.PI });
  });
  scene.add(bot);

  // scan ring
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.98, 1, 96),
    new THREE.MeshBasicMaterial({ color: '#00ffb0', transparent: true, opacity: 0.6, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.03;
  scene.add(ring);

  // drifting spores
  const N = small ? 260 : 600;
  const sp = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    sp[i * 3] = (rng() - 0.5) * 34;
    sp[i * 3 + 1] = rng() * 9;
    sp[i * 3 + 2] = (rng() - 0.5) * 30 - 3;
  }
  const sporeGeo = new THREE.BufferGeometry();
  sporeGeo.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  const spores = new THREE.Points(
    sporeGeo,
    new THREE.PointsMaterial({ color: '#7dffcf', size: 0.06, transparent: true, opacity: 0.8, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  scene.add(spores);

  // post
  let composer = null;
  if (!small) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(512, 512), 0.7, 0.6, 0.2));
    composer.addPass(new OutputPass());
  }

  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    renderer.setSize(w, h, false);
    composer?.setSize(w, h);
    camera.aspect = w / h;
    camera.fov = w < 760 ? 58 : 42;
    camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas);
  resize();

  const mouse = { x: 0, y: 0 };
  addEventListener('pointermove', (e) => {
    mouse.x = e.clientX / innerWidth - 0.5;
    mouse.y = e.clientY / innerHeight - 0.5;
  }, { passive: true });

  let visible = true;
  new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(canvas);

  const clock = new THREE.Clock();
  const t0 = performance.now();
  let t = 0, lastYear = -1, scrollP = 0, fpsAcc = 0, fpsN = 0;
  const api = { setScroll: (p) => (scrollP = p) };

  function frame() {
    requestAnimationFrame(frame);
    if (!visible) { clock.getDelta(); return; }
    const dt = Math.min(clock.getDelta(), 0.05);
    t += reduce ? 0 : dt;

    // year: grows 0→15 over ~14s, then holds; scroll pushes it forward
    const real = (performance.now() - t0) / 1000; // wall clock, so slow GPUs still reach year 15
    const year = reduce ? 12 : Math.min(15, real * 1.1 + scrollP * 15);
    const yi = Math.floor(year);
    if (yi !== lastYear) { lastYear = yi; onYear?.(yi); }
    layoutTrees(year);

    // walker loop through the clearing
    const a = t * 0.35;
    const px = Math.cos(a) * 2.4, pz = Math.sin(a) * 1.6 - 3;
    bot.position.set(px, 0, pz);
    bot.rotation.y = -Math.atan2(Math.cos(a) * 1.6, -Math.sin(a) * 2.4);
    const gait = t * 9;
    body.position.y = 0.62 + Math.abs(Math.sin(gait)) * 0.025;
    legs.forEach((l) => {
      const s = Math.sin(gait + l.phase);
      l.upper.rotation.z = s * 0.45;
      l.knee.rotation.z = -Math.max(0, Math.cos(gait + l.phase)) * 0.7;
    });

    // scan ring follows the walker, expanding
    const rr = (t * 0.9) % 1;
    ring.position.x = px; ring.position.z = pz;
    ring.scale.setScalar(0.5 + rr * 9);
    ring.material.opacity = (1 - rr) * 0.7;

    const pos = sporeGeo.attributes.position;
    for (let i = 0; i < N; i++) {
      let y = pos.getY(i) + dt * 0.25;
      if (y > 9) y = 0;
      pos.setY(i, y);
    }
    pos.needsUpdate = true;

    // camera: slow drift + parallax + scroll dolly
    const cx = Math.sin(t * 0.08) * 3 + mouse.x * 2.2;
    camera.position.x += (cx - camera.position.x) * 0.04;
    camera.position.y += (7.5 - scrollP * 3 - mouse.y * 1.4 - camera.position.y) * 0.04;
    camera.position.z += (22 - scrollP * 9 - camera.position.z) * 0.04;
    camera.lookAt(0, 1.6, -3);

    if (composer) composer.render(); else renderer.render(scene, camera);

    // drop bloom if the machine struggles
    if (composer) {
      fpsAcc += dt; fpsN++;
      if (fpsAcc > 3) { if (fpsN / fpsAcc < 40) composer = null; fpsAcc = 0; fpsN = 0; }
    }
  }
  frame();
  return api;
}

function mulberry(a) {
  return () => {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
