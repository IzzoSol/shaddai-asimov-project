import * as THREE from 'three';
import { loadRobot } from './models.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

// Hero: a robotics lab floor. Server racks and light towers power up around three
// sim robots (humanoid, quadruped, arm) while the camera visits each in turn. Budgeted for an Intel HD 620:
// instancing, capped pixel ratio, bloom off on small/coarse screens, paused off-screen.
export function initHero(canvas, { onShow } = {}) {
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const small = matchMedia('(max-width: 760px), (pointer: coarse)').matches;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !small, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, small ? 1.5 : 1.75));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 0.95;

  const scene = new THREE.Scene();
  const bg = new THREE.Color('#03090a');
  scene.background = bg;
  scene.fog = new THREE.FogExp2(bg, 0.03);

  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.38;
  const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200);
  camera.position.set(0, 5, 16);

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

  const rng = mulberry(7);
  const tmp = new THREE.Object3D();
  void tmp;

  // Real, permissively licensed models (see public/NOTICE.txt).
  // Loaded lazily so the rest of the page paints first. No box or stick stand-ins.
  const robots = { g1: null, go2: null, panda: null };
  const holders = {
    g1: new THREE.Group(),
    go2: new THREE.Group(),
    panda: new THREE.Group(),
  };
  holders.g1.position.set(-5, 0, -1);
  holders.g1.rotation.y = Math.PI / 2;
  holders.go2.position.set(0, 0, -2);
  holders.panda.position.set(5, 0, -1);
  holders.panda.rotation.y = Math.PI / 2;
  Object.values(holders).forEach((g) => g.scale.setScalar(1.3));
  scene.add(holders.g1, holders.go2, holders.panda);

  // a sample plate and a vial the arm moves (machined shapes, not figures)
  const tray = new THREE.Group();
  const plate = new THREE.Mesh(new THREE.CylinderGeometry(0.34, 0.36, 0.05, 48), new THREE.MeshStandardMaterial({ color: '#10282c', metalness: 0.85, roughness: 0.3 }));
  plate.position.y = 0.025;
  const rimR = new THREE.Mesh(new THREE.TorusGeometry(0.33, 0.012, 8, 64), new THREE.MeshBasicMaterial({ color: '#00ffb0' }));
  rimR.rotation.x = Math.PI / 2; rimR.position.y = 0.052;
  tray.add(plate, rimR);
  tray.position.set(-0.96, 0, 0.79);
  tray.scale.setScalar(1.7);
  holders.panda.add(tray);
  const part = new THREE.Mesh(
    new THREE.CapsuleGeometry(0.035, 0.1, 6, 16).translate(0, 0.085, 0),
    new THREE.MeshStandardMaterial({ color: '#ffb547', emissive: '#7a4300', emissiveIntensity: 0.8, roughness: 0.25, metalness: 0.2 })
  );
  part.position.set(0.79, 0, 0.35);
  part.scale.setScalar(1.7);
  holders.panda.add(part);

  const jobs = [
    ['g1', 'unitree_g1.glb', 3.4],
    ['go2', 'unitree_go2.glb', 1.3],
    ['panda', 'franka_panda.glb', 3.3],
  ];
  Promise.all(jobs.map(async ([id, file, h]) => {
    const bot = await loadRobot(file);
    bot.fit(h);
    holders[id].add(bot.root);
    robots[id] = bot;
  })).then(() => loadBackdrop()).catch((err) => {
    console.warn('Hero models failed to load; leaving the lab empty rather than drawing stand-in figures.', err);
  });

  // A hall of real models behind the three stars: they rise out of the floor in sequence.
  const backdrop = [];
  const BG = [['lo-unitree_h1.glb', 3.2], ['lo-kinova_gen3.glb', 2.7], ['lo-booster_t1.glb', 2.6], ['lo-unitree_go1.glb', 1.2], ['lo-pal_talos.glb', 3.4],
    ['lo-xarm7.glb', 2.5], ['lo-kuka_iiwa14.glb', 2.9], ['lo-unitree_g1.glb', 2.7], ['lo-so_arm100.glb', 1.7], ['lo-unitree_z1.glb', 1.5]];
  async function loadBackdrop() {
    const slots = [];
    for (let row = 0; row < 3; row++) {
      for (let x = -17; x <= 17; x += 3.4) {
        const z = -6.5 - row * 4.2;
        if (Math.abs(x) < 8 && row === 0) continue; // keep the stage clear
        slots.push({ x: x + (rng() - 0.5) * 1.2 + (row % 2) * 1.5, z: z + (rng() - 0.5) * 1.1 });
      }
    }
    const take = small ? 8 : 20;
    for (let i = 0; i < Math.min(take, slots.length); i++) {
      const [file, h] = BG[i % BG.length];
      const bot = await loadRobot(file);
      bot.fit(h);
      const holder = new THREE.Group();
      const pivot = new THREE.Group();
      pivot.rotation.y = Math.PI / 2;
      pivot.add(bot.root);
      holder.add(pivot);
      holder.position.set(slots[i].x, -h - 0.5, slots[i].z);
      holder.rotation.y = -slots[i].x * 0.03;
      scene.add(holder);
      backdrop.push({ holder, h, delay: i * 0.18 + 1.2 });
    }
  }

  const SHOW = [
    { name: 'HUMANOID', cls: 'OPEN MODEL · WAVE', look: new THREE.Vector3(-5, 2.0, -1), cam: new THREE.Vector3(-3.8, 2.4, 6.2), id: 'g1' },
    { name: 'QUADRUPED', cls: 'OPEN MODEL · TROT', look: new THREE.Vector3(0, 0.9, -2), cam: new THREE.Vector3(1.2, 2.0, 5.8), id: 'go2' },
    { name: 'ARM', cls: 'OPEN MODEL · REACH', look: new THREE.Vector3(5, 1.8, -1), cam: new THREE.Vector3(5.6, 2.4, 6.2), id: 'panda' },
  ];
  let showIdx = -1;
  const camTarget = new THREE.Vector3(0, 1.6, -3);
  const camGoal = new THREE.Vector3(0, 7.5, 22);
  const lookNow = new THREE.Vector3(0, 1.6, -3);

  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.98, 1, 96),
    new THREE.MeshBasicMaterial({ color: '#00ffb0', transparent: true, opacity: 0.6, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.03;
  scene.add(ring);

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

  let composer = null;
  if (!small) {
    composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    composer.addPass(new UnrealBloomPass(new THREE.Vector2(512, 512), 0.55, 0.6, 0.2));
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
  let t0 = performance.now();
  let t = 0, scrollP = 0, fpsAcc = 0, fpsN = 0;
  const api = {
    setScroll: (p) => (scrollP = p),
    start: () => { t0 = performance.now(); camera.position.set(0, 10, 28); },
  };

  function frame() {
    requestAnimationFrame(frame);
    if (!visible) { clock.getDelta(); return; }
    const dt = Math.min(clock.getDelta(), 0.05);
    t += reduce ? 0 : dt;
    const real = (performance.now() - t0) / 1000;

    // Go2 walks a loop and trots
    const a = t * 0.35;
    const px = Math.cos(a) * 2.6, pz = Math.sin(a) * 1.4 - 2;
    holders.go2.position.set(px, 0, pz);
    holders.go2.rotation.y = -Math.atan2(Math.cos(a) * 1.4, -Math.sin(a) * 2.6) + Math.PI / 2;
    if (robots.go2) {
      const gait = t * 8;
      const ext = (phase) => ({
        FL_hip_joint: Math.sin(gait + phase) * 0.2,
        FL_thigh_joint: 0.9 + Math.sin(gait + phase) * 0.35,
        FL_calf_joint: -1.8 + Math.max(0, Math.cos(gait + phase)) * 0.35,
        FR_hip_joint: Math.sin(gait + phase + Math.PI) * 0.2,
        FR_thigh_joint: 0.9 + Math.sin(gait + phase + Math.PI) * 0.35,
        FR_calf_joint: -1.8 + Math.max(0, Math.cos(gait + phase + Math.PI)) * 0.35,
        RL_hip_joint: Math.sin(gait + phase + Math.PI) * 0.2,
        RL_thigh_joint: 0.9 + Math.sin(gait + phase + Math.PI) * 0.35,
        RL_calf_joint: -1.8 + Math.max(0, Math.cos(gait + phase + Math.PI)) * 0.35,
        RR_hip_joint: Math.sin(gait + phase) * 0.2,
        RR_thigh_joint: 0.9 + Math.sin(gait + phase) * 0.35,
        RR_calf_joint: -1.8 + Math.max(0, Math.cos(gait + phase)) * 0.35,
      });
      robots.go2.pose('home', reduce ? {} : ext(0));
    }

    for (const b of backdrop) {
      const g = reduce ? 1 : Math.min(1, Math.max(0, (real - b.delay) / 1.3));
      const e = 1 - Math.pow(1 - g, 3);
      b.holder.position.y = -(b.h + 0.5) * (1 - e);
    }
    const rr = (t * 0.9) % 1;
    ring.position.x = px; ring.position.z = pz;
    ring.scale.setScalar(0.5 + rr * 7);
    ring.material.opacity = (1 - rr) * 0.7;

    const pos = sporeGeo.attributes.position;
    for (let i = 0; i < N; i++) {
      let y = pos.getY(i) + dt * 0.25;
      if (y > 9) y = 0;
      pos.setY(i, y);
    }
    pos.needsUpdate = true;

    if (robots.g1) {
      const w = t * 1.6;
      robots.g1.pose('stand', reduce ? {} : {
        right_shoulder_pitch_joint: 0.2,
        right_shoulder_roll_joint: -0.35 + Math.sin(w) * 0.15,
        right_elbow_joint: 1.28 + Math.sin(w * 2) * 0.25,
        left_shoulder_roll_joint: 0.2,
        waist_yaw_joint: Math.sin(t * 0.6) * 0.12,
      });
    }

    if (robots.panda) {
      const c = (t % 8) / 8;
      const ease = (x) => x * x * (3 - 2 * x);
      const seg = (a0, a1, x) => Math.min(1, Math.max(0, (x - a0) / (a1 - a0)));
      const reach = ease(seg(0, 0.3, c));
      const toTray = ease(seg(0.45, 0.75, c));
      const back = ease(seg(0.85, 1, c));
      const j1 = 0.9 * toTray * (1 - back);
      const j2 = 0.55 - 0.7 * reach * (1 - back);
      const j4 = -1.57 + 0.6 * reach * (1 - back);
      const j6 = 1.57 - 0.3 * reach;
      const grip = (c > 0.3 && c < 0.78) ? 0.005 : 0.04;
      robots.panda.pose('home', reduce ? {} : {
        joint1: j1, joint2: j2, joint4: j4, joint6: j6,
        finger_joint1: grip, finger_joint2: grip,
      });
      const carried = c > 0.3 && c < 0.78;
      if (carried) part.position.set(-0.26, 0.96 + Math.sin(c * 6) * 0.03, 0.26);
      else if (c >= 0.78) part.position.set(tray.position.x, 0.17, tray.position.z);
      else part.position.set(0.79, 0, 0.35);
    }

    const idx = reduce ? 1 : Math.floor(real / 5.5) % SHOW.length;
    if (idx !== showIdx) { showIdx = idx; onShow?.(SHOW[idx].name, SHOW[idx].cls); }
    const sh = SHOW[idx];
    const shift = camera.aspect > 1.1 ? 4.4 : 0;
    camGoal.set(sh.cam.x + mouse.x * 1.6, sh.cam.y - scrollP * 2 - mouse.y * 1, sh.cam.z - scrollP * 6);
    camTarget.set(sh.look.x - shift, sh.look.y + (camera.aspect > 1.1 ? 0 : -2.6), sh.look.z);
    camera.position.lerp(camGoal, 0.035);
    lookNow.lerp(camTarget, 0.07);
    camera.lookAt(lookNow);

    if (composer) composer.render(); else renderer.render(scene, camera);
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
