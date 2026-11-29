import * as THREE from 'three';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';

// Hero: a robotics lab floor. Server racks and light towers power up around three
// sim robots (humanoid, quadruped, arm) while the camera visits each in turn. Budgeted for an Intel HD 620:
// instancing, capped pixel ratio, bloom off on small/coarse screens, paused off-screen.
export function initHero(canvas, { onYear, onShow } = {}) {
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

  // lab racks (instanced body + light bar), loose grid around the robot stations
  const trees = [];
  const rng = mulberry(7);
  for (let x = -16; x <= 16; x += 2.1) {
    for (let z = -16; z <= 3; z += 2.1) {
      if (z > -6 && Math.abs(x) < 9.5) continue; // keep the foreground clear so the robots read first
      if (Math.hypot(x + 5, z + 1) < 2.6 || Math.hypot(x - 5, z + 1) < 2.6) continue; // humanoid + arm stations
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
  const trunkGeo = new THREE.BoxGeometry(0.9, 1, 0.6).translate(0, 0.5, 0);
  const crownGeo = new THREE.BoxGeometry(0.92, 0.06, 0.04);
  const trunks = new THREE.InstancedMesh(trunkGeo, new THREE.MeshStandardMaterial({ color: '#0a1a1c', metalness: 0.6, roughness: 0.45 }), trees.length);
  const crowns = new THREE.InstancedMesh(
    crownGeo,
    new THREE.MeshBasicMaterial({ color: '#00e5a0' }),
    trees.length
  );
  scene.add(trunks, crowns);
  const tmp = new THREE.Object3D();
  const col = new THREE.Color();

  function layoutTrees(year) {
    trees.forEach((t, i) => {
      const age = Math.max(0, year - t.delay);
      const g = t.max * (1 - Math.exp(-t.k * 1.6 * age)); // racks power up and rise in sequence
      const h = 0.05 + g * 3.4;
      const face = Math.round(t.spin / (Math.PI / 2)) * (Math.PI / 2) * 0.15;
      tmp.position.set(t.x, 0, t.z);
      tmp.rotation.set(0, face, 0);
      tmp.scale.set(1, h, 1);
      tmp.updateMatrix();
      trunks.setMatrixAt(i, tmp.matrix);
      tmp.position.set(t.x, h * (0.35 + (i % 3) * 0.2), t.z + 0.31);
      tmp.scale.set(1, 1, 1);
      tmp.updateMatrix();
      crowns.setMatrixAt(i, tmp.matrix);
      col.setHSL(i % 5 === 0 ? 0.08 : 0.44, 0.9, 0.12 + g * 0.42);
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
  bot.scale.setScalar(1.5);
  scene.add(bot);

  // humanoid: box-built biped, standing with a slow arm wave
  const humanoid = new THREE.Group();
  humanoid.position.set(-5, 0, -1);
  humanoid.rotation.y = 0.5;
  const hum = {};
  const part = (w, h, d, mat, y) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.y = y; return m; };
  hum.pelvis = part(0.5, 0.22, 0.34, dark, 1.32); humanoid.add(hum.pelvis);
  hum.torso = part(0.62, 0.8, 0.38, shell, 0.5); hum.torso.position.y = 0.55; hum.pelvis.add(hum.torso);
  const chestGlow = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.06, 0.02), glow); chestGlow.position.set(0, 0.3, 0.2); hum.torso.add(chestGlow);
  hum.head = part(0.3, 0.26, 0.3, shell, 1.08); hum.torso.add(hum.head);
  const visor = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.06, 0.02), glow); visor.position.set(0, 0.02, 0.16); hum.head.add(visor);
  function limb(parent, x, y, upLen, loLen, wUp, mat) {
    const hip = new THREE.Group(); hip.position.set(x, y, 0);
    const up = new THREE.Mesh(new THREE.BoxGeometry(wUp, upLen, wUp).translate(0, -upLen / 2, 0), mat);
    const joint = new THREE.Group(); joint.position.y = -upLen;
    const lo = new THREE.Mesh(new THREE.BoxGeometry(wUp * 0.85, loLen, wUp * 0.85).translate(0, -loLen / 2, 0), shell);
    joint.add(lo); up.add(joint); hip.add(up); parent.add(hip);
    return { hip, up, joint };
  }
  hum.armL = limb(hum.torso, -0.4, 0.34, 0.42, 0.4, 0.1, dark);
  hum.armR = limb(hum.torso, 0.4, 0.34, 0.42, 0.4, 0.1, dark);
  hum.legL = limb(hum.pelvis, -0.16, -0.1, 0.55, 0.55, 0.14, dark);
  hum.legR = limb(hum.pelvis, 0.16, -0.1, 0.55, 0.55, 0.14, dark);
  [hum.legL, hum.legR].forEach((l) => { const foot = part(0.2, 0.08, 0.34, dark, -0.58); foot.position.z = 0.06; l.joint.children[0].add(foot); });
  humanoid.scale.setScalar(1.5);
  scene.add(humanoid);

  // arm: a three-joint desk arm doing pick-and-place: a part into a tray
  const arm = new THREE.Group();
  arm.position.set(5, 0, -1);
  arm.rotation.y = -0.6;
  const base = new THREE.Mesh(new THREE.CylinderGeometry(0.45, 0.55, 0.18, 24).translate(0, 0.09, 0), dark);
  arm.add(base);
  const yaw = new THREE.Group(); yaw.position.y = 0.18; arm.add(yaw);
  const seg = (len, w, mat) => new THREE.Mesh(new THREE.BoxGeometry(w, len, w).translate(0, len / 2, 0), mat);
  const shoulder = new THREE.Group(); yaw.add(shoulder); shoulder.add(seg(1.1, 0.16, shell));
  const elbow = new THREE.Group(); elbow.position.y = 1.1; shoulder.add(elbow); elbow.add(seg(0.95, 0.13, shell));
  const wrist = new THREE.Group(); wrist.position.y = 0.95; elbow.add(wrist); wrist.add(seg(0.32, 0.1, dark));
  const jaw = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.06, 0.05), glow); jaw.position.set(0, 0.34, 0); wrist.add(jaw);
  [shoulder, elbow, wrist].forEach((g, i) => { const b = new THREE.Mesh(new THREE.SphereGeometry(0.12 - i * 0.015, 12, 12), glow); g.add(b); });
  const pot = new THREE.Mesh(new THREE.BoxGeometry(0.62, 0.14, 0.5).translate(0, 0.07, 0), new THREE.MeshStandardMaterial({ color: '#16323a', metalness: 0.4, roughness: 0.5 }));
  pot.position.set(-1.2, 0, 0.9); arm.add(pot);
  const seed = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.2, 0.2).translate(0, 0.1, 0), new THREE.MeshStandardMaterial({ color: '#ffb547', emissive: '#5a3200' }));
  arm.add(seed);
  arm.scale.setScalar(1.4);
  scene.add(arm);

  // showcase: camera visits each robot in turn
  const SHOW = [
    { name: 'HUMANOID', cls: 'STAND + WAVE · SIM', look: new THREE.Vector3(-5, 1.7, -1), cam: new THREE.Vector3(-4.6, 3.4, 10.5) },
    { name: 'QUADRUPED', cls: 'TROT · SIM', look: new THREE.Vector3(0, 1.0, -2), cam: new THREE.Vector3(0, 3.6, 10) },
    { name: 'ARM', cls: 'REACH + PLACE · SIM', look: new THREE.Vector3(5, 1.7, -1), cam: new THREE.Vector3(4.6, 3.6, 10.5) },
  ];
  let showIdx = -1;
  const camTarget = new THREE.Vector3(0, 1.6, -3);
  const camGoal = new THREE.Vector3(0, 7.5, 22);
  const lookNow = new THREE.Vector3(0, 1.6, -3);

  // scan ring
  const ring = new THREE.Mesh(
    new THREE.RingGeometry(0.98, 1, 96),
    new THREE.MeshBasicMaterial({ color: '#00ffb0', transparent: true, opacity: 0.6, side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false })
  );
  ring.rotation.x = -Math.PI / 2;
  ring.position.y = 0.03;
  scene.add(ring);

  // drifting dust in the light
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
  let t0 = performance.now();
  let t = 0, lastYear = -1, scrollP = 0, fpsAcc = 0, fpsN = 0;
  const api = {
    setScroll: (p) => (scrollP = p),
    // called when the intro sequence hands over: restart the power-up and fly in from far out
    start: () => { t0 = performance.now(); camera.position.set(0, 10, 28); },
  };

  function frame() {
    requestAnimationFrame(frame);
    if (!visible) { clock.getDelta(); return; }
    const dt = Math.min(clock.getDelta(), 0.05);
    t += reduce ? 0 : dt;

    // power-up: racks rise over ~14s, then hold; scroll pushes it forward
    const real = (performance.now() - t0) / 1000; // wall clock, so slow GPUs still reach year 15
    const year = reduce ? 12 : Math.min(15, real * 1.1 + scrollP * 15);
    const yi = Math.floor(year);
    if (yi !== lastYear) { lastYear = yi; onYear?.(yi); }
    layoutTrees(year);

    // walker loop through the clearing
    const a = t * 0.35;
    const px = Math.cos(a) * 2.6, pz = Math.sin(a) * 1.4 - 2;
    bot.position.set(px, 0, pz);
    bot.rotation.y = -Math.atan2(Math.cos(a) * 1.4, -Math.sin(a) * 2.6);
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
    ring.scale.setScalar(0.5 + rr * 7);
    ring.material.opacity = (1 - rr) * 0.7;

    const pos = sporeGeo.attributes.position;
    for (let i = 0; i < N; i++) {
      let y = pos.getY(i) + dt * 0.25;
      if (y > 9) y = 0;
      pos.setY(i, y);
    }
    pos.needsUpdate = true;

    // humanoid idle + wave
    const w = t * 1.6;
    hum.pelvis.position.y = 1.32 + Math.sin(t * 1.2) * 0.012;
    hum.torso.rotation.y = Math.sin(t * 0.6) * 0.08;
    hum.head.rotation.y = Math.sin(t * 0.8) * 0.35;
    hum.armR.hip.rotation.z = -2.5 + Math.sin(w) * 0.25;
    hum.armR.joint.rotation.z = -0.5 + Math.sin(w * 2) * 0.35;
    hum.armL.hip.rotation.z = 0.08; hum.armL.joint.rotation.z = 0.2;
    hum.legL.joint.rotation.z = 0.02; hum.legR.joint.rotation.z = 0.02;

    // arm: reach part → lift → over tray → release, on an 8s loop
    const c = (t % 8) / 8;
    const ease = (x) => x * x * (3 - 2 * x);
    const seg3 = (a0, a1, x) => Math.min(1, Math.max(0, (x - a0) / (a1 - a0)));
    const reach = ease(seg3(0, 0.3, c)) - ease(seg3(0.8, 1, c)) * 0 ;
    const toPot = ease(seg3(0.45, 0.75, c));
    const back = ease(seg3(0.85, 1, c));
    const yawA = THREE.MathUtils.lerp(0, 1.15, toPot) * (1 - back) + (1 - ease(seg3(0, 0.25, c))) * 0 ;
    yaw.rotation.y = yawA + 0.25 * (1 - reach) * (1 - toPot);
    shoulder.rotation.z = THREE.MathUtils.lerp(0.35, -0.75, reach) * (1 - back) + 0.35 * back;
    elbow.rotation.z = THREE.MathUtils.lerp(-0.9, 1.35, reach) * (1 - back) + -0.9 * back;
    wrist.rotation.z = 0.4 + Math.sin(t * 0.7) * 0.05;
    // the part follows the gripper while carried, otherwise rests at its start or in the tray
    wrist.updateWorldMatrix(true, false);
    const tip = new THREE.Vector3(0, 0.34, 0); wrist.localToWorld(tip); arm.worldToLocal(tip);
    const carried = c > 0.3 && c < 0.78;
    if (carried) seed.position.copy(tip).setY(Math.max(0.12, tip.y - 0.2));
    else if (c >= 0.78) seed.position.set(pot.position.x, 0.14, pot.position.z);
    else seed.position.set(0.95, 0, 0.3);

    // showcase camera
    const idx = reduce ? 1 : Math.floor(real / 5.5) % SHOW.length;
    if (idx !== showIdx) { showIdx = idx; onShow?.(SHOW[idx].name, SHOW[idx].cls); }
    const sh = SHOW[idx];
    const shift = camera.aspect > 1.1 ? 4.4 : 0; // keep the focused robot clear of the headline on wide screens
    camGoal.set(sh.cam.x + mouse.x * 1.6, sh.cam.y - scrollP * 2 - mouse.y * 1, sh.cam.z - scrollP * 6);
    camTarget.set(sh.look.x - shift, sh.look.y + (camera.aspect > 1.1 ? 0 : -2.6), sh.look.z);
    camera.position.lerp(camGoal, 0.035);
    lookNow.lerp(camTarget, 0.07);
    camera.lookAt(lookNow);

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
