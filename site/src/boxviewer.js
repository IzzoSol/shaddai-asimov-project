import * as THREE from 'three';

// Draws one part's real bounding box to scale. Not the part's shape.
export function createBoxViewer(canvas) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  const scene = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(35, 1, 0.1, 100);
  scene.add(new THREE.HemisphereLight('#c8fff0', '#05110d', 1.1));
  const key = new THREE.DirectionalLight('#ffffff', 1.4); key.position.set(3, 5, 4); scene.add(key);
  const grid = new THREE.GridHelper(4, 16, '#0f6b4c', '#0a3a2b'); grid.position.y = -1; scene.add(grid);
  const group = new THREE.Group(); scene.add(group);
  let mesh, edges, rot = { x: -0.4, y: 0.7 }, drag = null, auto = true;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

  function show(size, color) {
    if (mesh) { group.remove(mesh, edges); mesh.geometry.dispose(); edges.geometry.dispose(); }
    const m = Math.max(...size, 1); // fit longest side to 1.6 units; proportions stay true
    const [x, y, z] = size.map((n) => Math.max(n, 0.4) / m * 1.6);
    const geo = new THREE.BoxGeometry(x, y, z);
    mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color, roughness: 0.45, metalness: 0.25, transparent: true, opacity: 0.88 }));
    edges = new THREE.LineSegments(new THREE.EdgesGeometry(geo), new THREE.LineBasicMaterial({ color: '#00ffb0' }));
    group.add(mesh, edges);
    grid.position.y = -y / 2 - 0.05;
  }
  function resize() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.position.set(0, 0.6, 4.6); cam.lookAt(0, 0, 0); cam.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(canvas); resize();
  canvas.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; auto = false; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener('pointermove', (e) => { if (!drag) return; rot.y += (e.clientX - drag[0]) * 0.01; rot.x += (e.clientY - drag[1]) * 0.01; drag = [e.clientX, e.clientY]; });
  canvas.addEventListener('pointerup', () => { drag = null; });
  let visible = true; new IntersectionObserver(([e]) => (visible = e.isIntersecting)).observe(canvas);
  (function loop() {
    requestAnimationFrame(loop);
    if (!visible || !canvas.clientWidth) return;
    if (auto && !reduce) rot.y += 0.006;
    group.rotation.set(rot.x, rot.y, 0);
    renderer.render(scene, cam);
  })();
  return { show, resize };
}
