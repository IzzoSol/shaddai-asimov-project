/* Asimov-1 teardown viewer — Asimov-1 only.
 *
 * This viewer loads exactly two model files, and nothing else:
 *   models/asimov.json  (26 links, 273 parts, joint data)
 *   models/asimov.bin   (quantized geometry for those parts)
 * There is no model switcher, no model parameter and no code path that
 * can load any other robot. The loader, explode, dance, label and
 * inspection maths follow the deployed viewer's Asimov-1 path, using
 * the Three.js build in ../three.min.js (MIT).
 */
(function () {
  'use strict';
  var Q = function (id) { return document.getElementById(id); };
  var params = new URLSearchParams(location.search);
  var reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var still = params.has('still');

  /* ---------- Static Asimov-1 text data ---------- */
  var ASSEMBLY_NAMES = { head: 'Head', torso: 'Torso', pelvis: 'Pelvis', left_arm: 'Left arm', right_arm: 'Right arm', left_leg: 'Left leg', right_leg: 'Right leg' };
  var ASSEMBLY_ORDER = ['head', 'torso', 'pelvis', 'left_arm', 'right_arm', 'left_leg', 'right_leg'];
  var ASSEMBLY_DESC = {
    head: 'Turns and nods on a 2-joint neck, and carries the 2 MP camera and stereo microphones.',
    torso: 'Twists on the 1-joint waist and houses the 10 W speaker and IMU.',
    pelvis: 'The base of the robot. Both legs and the waist joint attach here.',
    left_arm: 'Five joints: three at the shoulder, one at the elbow and one at the wrist. Menlo rates a bicep curl at 5 kg, with a 15 kg peak.',
    right_arm: 'Five joints: three at the shoulder, one at the elbow and one at the wrist. Menlo rates a bicep curl at 5 kg, with a 15 kg peak.',
    left_leg: 'Six joints, from hip to ankle, handle walking and balance.',
    right_leg: 'Six joints, from hip to ankle, handle walking and balance.'
  };
  var LINK_DESC = {
    pelvis: 'The base of the robot. Both legs and the waist joint attach here.',
    hip_pitch: 'Swings the leg forward and back, the main motion of a walking step.',
    hip_roll: 'Moves the leg out to the side, which helps with balance as weight shifts.',
    hip_yaw: 'Twists the leg to turn the foot. This link forms the thigh.',
    knee: 'Bends the leg. This link forms the shin and carries much of the walking and squatting load.',
    ankle_pitch: 'Tips the foot up and down to keep the sole on the ground through each step.',
    ankle_roll: 'Tilts the foot side to side. This link includes the foot and its sole.',
    waist_yaw: 'The torso. It twists at the waist and houses the 10 W speaker and IMU listed in the published specs.',
    neck_yaw: 'Turns the head left and right.',
    neck_pitch: 'The head. It nods up and down and carries the 2 MP camera and stereo microphones listed in the published specs.',
    shoulder_pitch: 'Swings the arm forward and back.',
    shoulder_roll: 'Lifts the arm out to the side.',
    shoulder_yaw: 'Twists the upper arm.',
    elbow: 'Bends the arm. Forearm plates and the joint housing live here.',
    wrist_yaw: 'Twists the end of the arm, where a hand or gripper would mount.'
  };
  var KIND_DESC = {
    'Body shell': 'Outer cover that gives the robot its shape and protects what sits inside.',
    'Anodized plate': 'Thin structural or side plate. Coloured to match the anodized plates in build photos.',
    'Housing': 'Enclosed body or bracket that holds other parts of this joint together.',
    'Metal part': 'Small hardware or a metal component shown in a steel finish.',
    'Fasteners & detail': 'Hundreds of tiny fragments, such as bolts and surface detail, grouped into one piece for the web.'
  };
  var KIND_BY_FINISH = { shell: 'Body shell', orange: 'Anodized plate', black: 'Housing', steel: 'Metal part' };
  var FINISH_OVERRIDE = { 'waist_yaw_link:2': 'shell', 'neck_pitch_link:0': 'shell', 'neck_pitch_link:1': 'shell' };
  var MODULE_NAMES = { 100: 'Torso', 200: 'Waist', 300: 'Right arm', 400: 'Left arm', 500: 'Right leg', 600: 'Left leg', 700: 'Head' };
  var PART_MAKING = {
    A: ['Aluminium 7075', 'CNC machined', 'Machined aluminium part, used where the structure needs strength and stiffness.'],
    B: ['316L stainless steel', '3D printed (SLM)', '3D-printed stainless steel part, used where a small part takes high loads.'],
    C: ['PA12 nylon', '3D printed (MJF)', '3D-printed nylon part, used for light structure and complex shapes.'],
    X: ['Varies', 'Off the shelf', 'Off-the-shelf component that builders buy instead of fabricating.']
  };
  var PART_NOTE = 'Part type is identified from shape. Joint figures come from the robot\u2019s URDF.';

  function partDesc(part) {
    var key = part.link.name.replace(/^(left|right)_/, '').replace(/_link$/, '');
    var role = '';
    if (part.ids) {
      var making = PART_MAKING[part.ids[0].slice(-1)];
      if (making) role = making[2];
    } else if (KIND_DESC[part.kind]) {
      role = KIND_DESC[part.kind];
    }
    return ((LINK_DESC[key] || '') + ' ' + role).trim();
  }
  function specRows(rows) {
    return '<dl class="a-specs">' + rows.map(function (r) { return '<dt>' + r[0] + '</dt><dd>' + r[1] + '</dd>'; }).join('') + '</dl>';
  }
  function aCard(title, body) { return '<section class="a-card"><h3>' + title + '</h3>' + body + '</section>'; }
  function aLink(label, href) { return '<a href="' + href + '" target="_blank" rel="noopener">' + label + '</a>'; }
  var ABOUT_HTML =
    '<button id="about-close" aria-label="Close info">\u00D7</button>' +
    '<p class="eyebrow">Real robot \u00B7 by Menlo</p><h2>Meet Asimov 1</h2><div class="a-cards">' +
    aCard('What it is', '<p>An open-source humanoid from Menlo Research that you can build, train and customize. The CAD, electronics, simulation model and software are all public, which is why you can take the real geometry apart here.</p>' +
      specRows([['Height', '1.2 m'], ['Weight', '35.6 kg'], ['Joints', '25 actuated'], ['Legs', '6 joints each'], ['Arms', '5 joints each'], ['Waist', '1 joint'], ['Neck', '2 joints']])) +
    aCard('Inside', specRows([['Compute', 'Raspberry Pi 5 + Radxa CM5'], ['Sensors', '2 MP camera, stereo mics, IMU'], ['Audio', '10 W speaker'], ['Structure', '7075 aluminium, PA12 nylon']])) +
    aCard('What it can lift', specRows([['Bicep curl', '5 kg rated, 15 kg peak'], ['Front raise', '5 kg rated, 15 kg peak'], ['Lateral raise', '6 kg rated, 18 kg peak'], ['Squat', '5 kg rated']]) +
      '<p class="a-fine">Arm figures are per arm, as published by Menlo.</p>') +
    aCard('From Menlo', '<div class="a-links">' +
      aLink('Asimov 1 on GitHub', 'https://github.com/menloresearch/asimov-1') +
      aLink('Official website', 'https://asimov.inc') +
      aLink('Build manual', 'https://manual.asimov.inc') +
      aLink('DIY kit', 'https://asimov.inc/diy-kit') +
      '</div><p class="a-fine">Menlo lists the kit at $20,000, unassembled. Check their site for the current price. We aren\u2019t affiliated with Menlo.</p>') +
    '</div>';

  /* ---------- Renderer / scene ---------- */
  var renderer;
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch (e) {
    Q('load-text').textContent = 'This page needs WebGL, which your browser has turned off.';
    throw e;
  }
  var smallScreen = Math.min(window.innerWidth, window.innerHeight) < 600;
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, smallScreen ? 1.5 : 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.autoUpdate = false;
  Q('stage').appendChild(renderer.domElement);

  var scene = new THREE.Scene();
  var pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new THREE.RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.82;

  var camera = new THREE.PerspectiveCamera(28, 1, 0.05, 30);
  var controls = new THREE.OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.dampingFactor = 0.08;
  controls.enablePan = false;
  controls.minDistance = 0.5;
  controls.maxDistance = 9;
  controls.maxPolarAngle = Math.PI * 0.56;
  controls.autoRotateSpeed = 0.9;

  var keyLight = new THREE.DirectionalLight(0xffffff, 2.2);
  keyLight.position.set(2.5, 4.5, 2);
  keyLight.castShadow = true;
  keyLight.shadow.mapSize.setScalar(smallScreen ? 1024 : 2048);
  keyLight.shadow.bias = -0.0004;
  keyLight.shadow.normalBias = 0.012;
  keyLight.shadow.radius = 6;
  Object.assign(keyLight.shadow.camera, { left: -1.6, right: 1.6, top: 2.6, bottom: -0.6, near: 0.5, far: 11 });
  var fillLight = new THREE.DirectionalLight(0xffffff, 1);
  fillLight.position.set(-3, 2.2, -2.5);
  scene.add(keyLight, fillLight);

  var ground = new THREE.Mesh(new THREE.PlaneGeometry(14, 14), new THREE.ShadowMaterial({ opacity: 0.2 }));
  ground.rotation.x = -Math.PI / 2;
  ground.receiveShadow = true;
  scene.add(ground);

  /* ---------- Materials (Asimov-1 finishes only) ---------- */
  function buildMaterials() {
    var bases = {
      shell: new THREE.MeshPhysicalMaterial({ color: 14829322, roughness: 0.46, metalness: 0.25, clearcoat: 0.3, clearcoatRoughness: 0.45 }),
      orange: new THREE.MeshStandardMaterial({ color: 15759890, roughness: 0.38, metalness: 0.75 }),
      black: new THREE.MeshStandardMaterial({ color: 1513499, roughness: 0.62, metalness: 0.2 }),
      steel: new THREE.MeshStandardMaterial({ color: 11843514, roughness: 0.36, metalness: 0.9 })
    };
    var out = {};
    Object.keys(bases).forEach(function (name) {
      var base = bases[name];
      var hover = base.clone();
      hover.emissive = new THREE.Color(8930328); hover.emissiveIntensity = 0.3; hover.emissiveMap = null;
      var sel = base.clone();
      sel.emissive = new THREE.Color(16742938); sel.emissiveIntensity = 0.75; sel.emissiveMap = null;
      var ghost = base.clone();
      ghost.transparent = true; ghost.opacity = 0.09; ghost.depthWrite = false;
      out[name] = { base: base, hover: hover, sel: sel, ghost: ghost };
    });
    return out;
  }
  var MATERIALS = buildMaterials();

  /* ---------- State ---------- */
  var model = null;
  var explodeVal = 0;
  var labelsOn = true;
  var playing = false, playElapsed = 0;
  var dancing = false, danceElapsed = 0, danceLift = 0;
  var selectedAssembly = null, selectedPart = null, hoverPart = null;
  var needRender = true, shadowDirty = true, isVisible = true;
  var cameraScale = 1, frameDist = 4;
  var introActive = false, introT = 0;
  var focus = { target: new THREE.Vector3(), active: false };
  var infoOpen = window.innerWidth >= 1100 && !still;

  function smoothstep(a, b, x) {
    var r = Math.min(1, Math.max(0, (x - a) / (b - a)));
    return r * r * (3 - 2 * r);
  }
  function deg(rad) { return Math.round(rad * 180 / Math.PI) + '\u00B0'; }

  /* ---------- Loading the exact Asimov-1 model files ---------- */
  function fetchBin(url, onProgress) {
    return fetch(url).then(function (res) {
      if (!res.ok) throw new Error(url + ': ' + res.status);
      var total = +res.headers.get('content-length') || 0;
      if (!res.body || !total || res.headers.get('content-encoding')) return res.arrayBuffer();
      var reader = res.body.getReader();
      var buf = new Uint8Array(total);
      var done = 0;
      function pump() {
        return reader.read().then(function (chunk) {
          if (chunk.done) return buf.buffer;
          buf.set(chunk.value, done);
          done += chunk.value.length;
          if (onProgress) onProgress(done / total);
          return pump();
        });
      }
      return pump();
    });
  }

  function makeLink(def, parentGroup) {
    var group = new THREE.Group();
    group.name = def.name;
    parentGroup.add(group);
    return {
      name: def.name, label: def.label, assembly: def.assembly, mass: def.mass,
      subassembly: def.subassembly, group: group, parts: [],
      basePos: new THREE.Vector3(), baseQuat: new THREE.Quaternion(),
      axis: null, angle: 0, offset: new THREE.Vector3(), jointMeta: null
    };
  }
  function addPart(link, def, bin, materials) {
    var geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(new Int16Array(bin, def.po, def.nv * 3), 3, true));
    var interleaved = new THREE.InterleavedBuffer(new Int8Array(bin, def.no, def.nv * 4), 4);
    geo.setAttribute('normal', new THREE.InterleavedBufferAttribute(interleaved, 3, 0, true));
    geo.setIndex(new THREE.BufferAttribute(def.wide ? new Uint32Array(bin, def.io, def.ni) : new Uint16Array(bin, def.io, def.ni), 1));
    var finish = FINISH_OVERRIDE[link.name + ':' + def.k] || def.finish;
    var mesh = new THREE.Mesh(geo, materials[finish]);
    mesh.castShadow = true;
    mesh.receiveShadow = true;
    mesh.position.fromArray(def.c);
    mesh.scale.setScalar(def.s);
    var kind = def.hw ? 'Fasteners & detail' : KIND_BY_FINISH[finish];
    var part = {
      finish: finish, kind: kind, size: def.size, k: def.k, ids: def.ids, likely: def.likely,
      weight: def.size[0] * def.size[1] * def.size[2],
      label: def.ids ? def.ids[0] : (def.hw ? kind : kind + ' ' + (def.k + 1)),
      link: link, mesh: mesh, home: mesh.position.clone(), dir: new THREE.Vector3()
    };
    mesh.userData.part = part;
    link.group.add(mesh);
    link.parts.push(part);
    return part;
  }

  function loadAsimov(onProgress) {
    return Promise.all([
      fetch('./models/asimov.json').then(function (res) {
        if (!res.ok) throw new Error('./models/asimov.json: ' + res.status);
        return res.json();
      }),
      fetchBin('./models/asimov.bin', onProgress)
    ]).then(function (results) {
      var json = results[0], bin = results[1];
      var inner = new THREE.Group();
      inner.rotation.x = -Math.PI / 2;
      var holder = new THREE.Group();
      holder.add(inner);
      var byName = {}, links = [], queue = json.links.slice();
      while (queue.length) {
        var idx = queue.findIndex(function (l) { return !l.joint || byName[l.joint.parent]; });
        if (idx < 0) throw new Error('asimov.json: link parent chain is broken');
        var def = queue.splice(idx, 1)[0];
        var parentGroup = def.joint ? byName[def.joint.parent].group : inner;
        var link = makeLink(def, parentGroup);
        byName[def.name] = link;
        links.push(link);
        if (def.joint) {
          link.basePos.fromArray(def.joint.xyz);
          var rpy = def.joint.rpy;
          link.baseQuat.setFromEuler(new THREE.Euler(rpy[0], rpy[1], rpy[2], 'ZYX'));
          link.axis = new THREE.Vector3().fromArray(def.joint.axis).normalize();
          link.jointMeta = { lower: def.joint.lower, upper: def.joint.upper, effort: def.joint.effort, velocity: def.joint.velocity, name: def.joint.name };
          var jp = link.basePos.clone();
          var len = jp.length();
          link.offset.copy(len > 1e-4 ? jp.normalize() : new THREE.Vector3(0, 0, 1)).multiplyScalar(0.055 + len * 0.28);
        }
        def.parts.forEach(function (p) { addPart(link, p, bin, MATERIALS_BY_FINISH()); });
      }
      // Explode directions: away from each link's weighted centre.
      links.forEach(function (link) {
        var centre = new THREE.Vector3();
        var totalWeight = link.parts.reduce(function (s, p) { return s + p.weight; }, 0) || 1;
        link.parts.forEach(function (p) { centre.addScaledVector(p.home, p.weight / totalWeight); });
        link.parts.forEach(function (p, i) {
          p.dir.copy(p.home).sub(centre);
          if (p.dir.length() < 0.008) p.dir.set(Math.cos(i * 2.4), Math.sin(i * 2.4) * 0.6, Math.sin(i * 1.7));
          p.dir.normalize().multiplyScalar(0.07 + 0.7 * p.home.distanceTo(centre));
        });
      });
      var assemblies = ASSEMBLY_ORDER.map(function (id) {
        var ls = links.filter(function (l) { return l.assembly === id; });
        return {
          id: id, name: ASSEMBLY_NAMES[id], links: ls,
          dof: ls.filter(function (l) { return l.jointMeta; }).length,
          mass: ls.reduce(function (s, l) { return s + (l.mass || 0); }, 0),
          parts: ls.reduce(function (s, l) { return s + l.parts.length; }, 0)
        };
      });
      var totalMass = links.reduce(function (s, l) { return s + l.mass; }, 0);
      var totalParts = links.reduce(function (s, l) { return s + l.parts.length; }, 0);
      var jointCount = links.filter(function (l) { return l.jointMeta; }).length;
      return {
        root: holder, links: links, byName: byName, assemblies: assemblies,
        title: 'Asimov 1',
        subtitle: 'The real open-source CAD. Drag the slider to take it apart, then click any part.',
        stats: [['Mass', totalMass.toFixed(1) + ' kg'], ['Joints', jointCount], ['Parts shown', totalParts]],
        credit: 'Asimov 1 by <a href="https://github.com/menloresearch/asimov-1" target="_blank" rel="noopener">Menlo Research</a>, CERN-OHL-S-2.0. Meshes simplified and recoloured. <a href="source/NOTICE.md">Licence and source</a>.',
        floorY: 0, lift: 0, spread: 1, explodedCenter: 0, height: 0, calibrated: false
      };
    });
  }
  function MATERIALS_BY_FINISH() {
    var m = {};
    Object.keys(MATERIALS).forEach(function (k) { m[k] = MATERIALS[k].base; });
    return m;
  }

  /* ---------- Explode / calibration ---------- */
  function applyJoint(link) {
    link.group.quaternion.copy(link.baseQuat);
    if (link.axis && link.angle) {
      link.group.quaternion.multiply(new THREE.Quaternion().setFromAxisAngle(link.axis, link.angle));
    }
  }
  function centreY() {
    var a = smoothstep(0, 0.5, explodeVal), b = smoothstep(0.42, 1, explodeVal);
    return THREE.MathUtils.lerp(model.height / 2, model.explodedCenter, a * 0.7 + b * 0.3);
  }
  function setExplode(v) {
    explodeVal = v;
    var a = smoothstep(0, 0.5, v), b = smoothstep(0.42, 1, v);
    model.links.forEach(function (link) {
      link.group.position.copy(link.basePos).addScaledVector(link.offset, a);
      link.parts.forEach(function (p) {
        p.mesh.position.copy(p.home);
        if (b > 0) p.mesh.position.addScaledVector(p.dir, b);
      });
    });
    model.root.position.y = model.floorY + model.lift * a;
    var mix = a * 0.7 + b * 0.3;
    var scale = 1 + (model.spread - 1) * mix;
    camera.position.sub(controls.target).multiplyScalar(scale / cameraScale).add(controls.target);
    cameraScale = scale;
    if (!focus.active && !selectedAssembly) {
      var cy = centreY();
      camera.position.y += cy - controls.target.y;
      controls.target.y = cy;
    }
    Q('explode').value = v;
    needRender = true; shadowDirty = true;
  }
  function calibrate() {
    if (model.calibrated) return;
    model.calibrated = true;
    model.floorY = 0; model.lift = 0; model.spread = 1; model.explodedCenter = 0;
    function bounds() {
      model.root.updateMatrixWorld(true);
      return new THREE.Box3().setFromObject(model.root, true);
    }
    setExplode(0);
    var b0 = bounds();
    model.floorY = -b0.min.y;
    model.height = b0.max.y - b0.min.y;
    setExplode(1);
    var b1 = bounds();
    model.lift = Math.max(0, -b1.min.y - model.floorY + 0.03);
    var h = b1.max.y - b1.min.y, w = b1.max.x - b1.min.x, d = b1.max.z - b1.min.z;
    model.spread = Math.max(h, Math.hypot(w, d) * 0.9) / model.height * 1.2;
    model.explodedCenter = h / 2;
    setExplode(0);
  }
  function updateMaterials() {
    model.links.forEach(function (link) {
      link.parts.forEach(function (p) {
        var set = MATERIALS[p.finish];
        var ghosted = selectedAssembly && link.assembly !== selectedAssembly.id;
        var mat = set.base;
        if (ghosted) mat = set.ghost;
        else if (selectedPart === p) mat = set.sel;
        else if (hoverPart === p) mat = set.hover;
        p.mesh.material = mat;
        p.mesh.castShadow = !ghosted;
      });
    });
    needRender = true; shadowDirty = true;
  }
  function frameCamera() {
    var h = model.height;
    var aspect = window.innerWidth / window.innerHeight;
    var dist = h * 1.62 / 2 / Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * Math.max(1, 0.9 / aspect);
    frameDist = Math.hypot(dist * 0.86, h * 0.62 - h / 2, dist * 0.5);
    cameraScale = 1;
    controls.target.set(0, h / 2, 0);
    focus.active = false;
    camera.position.set(dist * 0.86, h * 0.62, dist * 0.5);
    controls.update();
    needRender = true;
  }

  /* ---------- Inspector ---------- */
  function refreshInfoVisibility() {
    Q('about').hidden = !infoOpen || !Q('inspector').hidden;
    Q('info').setAttribute('aria-pressed', Q('about').hidden ? 'false' : 'true');
  }
  function showInspector(opts) {
    Q('i-desc').textContent = opts.desc || '';
    Q('i-note').textContent = opts.note || '';
    Q('inspector').hidden = false;
    refreshInfoVisibility();
    Q('i-eyebrow').textContent = opts.eyebrow;
    Q('i-title').textContent = opts.title;
    Q('i-data').innerHTML = opts.rows.map(function (r) { return '<dt>' + r[0] + '</dt><dd>' + r[1] + '</dd>'; }).join('');
    var meta = opts.link && opts.link.jointMeta;
    Q('i-joint').hidden = !meta;
    if (meta) {
      var input = Q('joint');
      input.min = meta.lower; input.max = meta.upper; input.value = opts.link.angle;
      input.dataset.link = opts.link.name;
      Q('j-name').textContent = 'Move this joint';
      Q('j-val').textContent = deg(opts.link.angle);
      Q('j-min').textContent = deg(meta.lower);
      Q('j-max').textContent = deg(meta.upper);
    }
  }
  function hideInspector() { Q('inspector').hidden = true; refreshInfoVisibility(); }

  function inspectPart(part) {
    selectedPart = part;
    var link = part.link, meta = link.jointMeta;
    var rows = [];
    if (part.ids) {
      rows.push([part.likely ? 'Likely part no.' : 'Part no.', part.ids.length > 1 ? part.ids[0] + ' +' + (part.ids.length - 1) + ' identical' : part.ids[0]]);
    }
    if (link.subassembly) rows.unshift(['Subassembly', 'ASV1_' + link.subassembly + ' \u00B7 ' + (MODULE_NAMES[link.subassembly] || '')]);
    else rows.push(['Assembly', ASSEMBLY_NAMES[link.assembly]]);
    rows.push(['Size', part.size.map(function (s) { return Math.round(s); }).join(' \u00D7 ') + ' mm']);
    if (part.ids) {
      var making = PART_MAKING[part.ids[0].slice(-1)];
      if (making) { rows.push(['Material', making[0]]); rows.push(['Made by', making[1]]); }
    }
    if (link.mass) rows.push(['Link mass', link.mass.toFixed(2) + ' kg']);
    if (meta && meta.effort) rows.push(['Peak torque', meta.effort + ' N\u00B7m']);
    if (meta && meta.velocity) rows.push(['Max speed', meta.velocity + ' rad/s']);
    showInspector({ eyebrow: link.label, title: part.label, rows: rows, link: link, desc: partDesc(part), note: PART_NOTE });
    updateMaterials();
  }
  function assemblyCentre(assembly) {
    var box = new THREE.Box3();
    model.root.updateMatrixWorld(true);
    assembly.links.forEach(function (link) {
      link.parts.forEach(function (p) { box.expandByObject(p.mesh); });
    });
    return box.getCenter(new THREE.Vector3());
  }
  function inspectAssembly(assembly) {
    selectedAssembly = (selectedAssembly === assembly) ? null : assembly;
    selectedPart = null;
    document.querySelectorAll('#list button').forEach(function (b) {
      b.setAttribute('aria-pressed', selectedAssembly && b.dataset.id === selectedAssembly.id ? 'true' : 'false');
    });
    if (selectedAssembly) {
      var rows = [['Moving joints', assembly.dof], ['Parts shown', assembly.parts]];
      if (assembly.mass) rows.push(['Mass', assembly.mass.toFixed(2) + ' kg']);
      showInspector({ eyebrow: 'Assembly', title: assembly.name, rows: rows, link: null, desc: ASSEMBLY_DESC[assembly.id] || '' });
      focus.target.copy(assemblyCentre(assembly));
      focus.active = true;
    } else {
      hideInspector();
      focus.target.set(0, centreY(), 0);
      focus.active = true;
    }
    updateMaterials();
  }
  function clearSelection() {
    if (selectedAssembly) { inspectAssembly(selectedAssembly); }
    selectedPart = null;
    hideInspector();
    updateMaterials();
  }

  /* ---------- Labels with leader lines ---------- */
  var labelItems = [];
  function buildLabels() {
    var labelsEl = Q('labels'), leadersEl = Q('leaders');
    labelsEl.innerHTML = ''; leadersEl.innerHTML = '';
    labelItems = model.assemblies.filter(function (a) { return a.parts; }).map(function (assembly) {
      var el = document.createElement('div');
      el.className = 'tag';
      el.textContent = assembly.name;
      labelsEl.appendChild(el);
      var line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
      var dot = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
      dot.setAttribute('r', 2.5);
      leadersEl.appendChild(line); leadersEl.appendChild(dot);
      return { assembly: assembly, el: el, line: line, dot: dot, w: 0 };
    });
  }
  var tmpV = new THREE.Vector3();
  function updateLabels() {
    var show = labelsOn && explodeVal > 0.08 && !selectedAssembly;
    var opacity = show ? Math.min(1, (explodeVal - 0.08) * 8) : 0;
    Q('labels').style.opacity = opacity;
    Q('leaders').style.opacity = opacity;
    if (!show) return;
    var w = window.innerWidth, h = window.innerHeight, cx = w / 2;
    model.root.updateMatrixWorld(true);
    var placed = [];
    var points = labelItems.map(function (item) {
      var centre = new THREE.Vector3();
      var count = 0;
      item.assembly.links.forEach(function (link) {
        link.parts.forEach(function (p) { centre.add(p.mesh.getWorldPosition(tmpV)); count++; });
      });
      centre.divideScalar(count).project(camera);
      return { item: item, x: (centre.x + 1) / 2 * w, y: (1 - centre.y) / 2 * h };
    }).sort(function (a, b) { return a.y - b.y; });
    var maxOff = Math.max.apply(null, points.map(function (p) { return Math.abs(p.x - cx); }));
    var side = Math.min(maxOff + Math.min(w * 0.08, 90), w / 2 - 74);
    points.forEach(function (p) {
      var goLeft = p.item.assembly.id.indexOf('left') === 0 ||
        (p.item.assembly.id.indexOf('right') !== 0 && p.item.assembly.id !== 'torso');
      var labelX = cx + (goLeft ? side : -side);
      var labelY = p.y - 14;
      placed.forEach(function (pl) {
        if (pl.right === goLeft && Math.abs(pl.y - labelY) < 20) labelY = pl.y + 20;
      });
      placed.push({ right: goLeft, y: labelY });
      if (!p.item.w) p.item.w = p.item.el.offsetWidth;
      p.item.el.style.transform = 'translate(' + (goLeft ? labelX + 4 : labelX - p.item.w - 4) + 'px,' + (labelY - 5) + 'px)';
      p.item.line.setAttribute('x1', p.x); p.item.line.setAttribute('y1', p.y);
      p.item.line.setAttribute('x2', labelX); p.item.line.setAttribute('y2', labelY);
      p.item.dot.setAttribute('cx', p.x); p.item.dot.setAttribute('cy', p.y);
    });
  }

  /* ---------- Dance (Asimov-1 joint names only) ---------- */
  function setJoint(name, angle) {
    var link = model.byName[name];
    if (link && link.jointMeta) {
      link.angle = Math.min(link.jointMeta.upper, Math.max(link.jointMeta.lower, angle));
      applyJoint(link);
    }
  }
  function jointDirSign(name) {
    var link = model.byName[name];
    if (!link || !link.jointMeta) return 1;
    return Math.abs(link.jointMeta.upper) >= Math.abs(link.jointMeta.lower) ? 1 : -1;
  }
  function dancePose(t) {
    var r = t * 2.1;
    var bounceAmt = Math.abs(Math.sin(r * Math.PI));
    var phase = Math.floor(r / 8) % 3;
    var o = 0.1 + 0.2 * bounceAmt;
    ['left', 'right'].forEach(function (side) {
      var name = function (joint) { return side + '_' + joint + '_link'; };
      var kneeSign = jointDirSign(name('knee'));
      setJoint(name('knee'), kneeSign * o * 2);
      setJoint(name('hip_pitch'), -kneeSign * o);
      setJoint(name('ankle_pitch'), -kneeSign * o);
      var c = side === 'left' ? -1 : 1;
      var l = side === 'left' ? 1 : -1;
      var u = Math.sin(r * Math.PI / 2) * l;
      var swing = 0.45 + 0.55 * u;
      var elbowAmt = 1 + 0.55 * u;
      if (phase === 1) {
        swing = side === 'right' ? 2.1 + 0.25 * Math.sin(r * Math.PI) : 0.15;
        elbowAmt = side === 'right' ? 0.25 : 1.5;
      } else if (phase === 2) {
        swing = 0.9 + 0.3 * Math.sin(r * Math.PI);
        elbowAmt = 1.65;
      }
      setJoint(name('shoulder_pitch'), c * swing);
      setJoint(name('elbow'), jointDirSign(name('elbow')) * elbowAmt);
      setJoint(name('shoulder_roll'), (side === 'left' ? -1 : 1) * (0.14 + 0.1 * bounceAmt));
    });
    var sway = 0.3 * Math.sin(r * Math.PI / 2);
    setJoint('waist_yaw_link', sway);
    setJoint('neck_yaw_link', -sway * 0.9 + (phase === 1 ? 0.5 : 0));
    setJoint('neck_pitch_link', 0.14 * bounceAmt * jointDirSign('neck_pitch_link'));
    danceLift = model.height * 0.46 * (1 - Math.cos(o));
    model.root.position.y = model.floorY - danceLift;
    needRender = true; shadowDirty = true;
  }
  function stopDance() {
    if (!dancing) return;
    dancing = false; danceLift = 0;
    Q('dance').setAttribute('aria-pressed', 'false');
    Q('dance').textContent = 'Dance';
    model.links.forEach(function (link) { link.angle = 0; applyJoint(link); });
    setExplode(explodeVal);
  }
  function startDance() {
    stopPlay();
    introActive = false;
    clearSelection();
    setExplode(0);
    dancing = true; danceElapsed = 0;
    controls.autoRotate = !reducedMotion;
    Q('dance').setAttribute('aria-pressed', 'true');
    Q('dance').textContent = 'Stop';
  }

  /* ---------- Play (explode in / out on a loop) ---------- */
  function startPlay() {
    introActive = false;
    playing = true;
    playElapsed = explodeVal > 0.01 ? 4.8 * explodeVal * 0.5 : 0;
    Q('play').textContent = 'Pause';
    Q('play').setAttribute('aria-pressed', 'true');
    controls.autoRotate = !reducedMotion;
  }
  function stopPlay() {
    if (!playing) return;
    playing = false;
    Q('play').textContent = 'Play';
    Q('play').setAttribute('aria-pressed', 'false');
  }
  function resetAll() {
    stopDance(); stopPlay();
    introActive = false;
    selectedAssembly = null; selectedPart = null;
    document.querySelectorAll('#list button').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
    hideInspector();
    model.links.forEach(function (link) { link.angle = 0; applyJoint(link); });
    frameCamera();
    setExplode(0);
    updateMaterials();
  }

  /* ---------- Picking ---------- */
  var raycaster = new THREE.Raycaster();
  var pointer = new THREE.Vector2();
  function pickPart(ev) {
    var rect = renderer.domElement.getBoundingClientRect();
    pointer.set((ev.clientX - rect.left) / rect.width * 2 - 1, -((ev.clientY - rect.top) / rect.height) * 2 + 1);
    raycaster.setFromCamera(pointer, camera);
    var hits = raycaster.intersectObject(model.root, true);
    for (var i = 0; i < hits.length; i++) {
      var part = hits[i].object.userData.part;
      if (part && (!selectedAssembly || part.link.assembly === selectedAssembly.id)) return part;
    }
    return null;
  }

  /* ---------- UI wiring ---------- */
  function buildAssemblyList() {
    var list = Q('list');
    list.innerHTML = '';
    model.assemblies.filter(function (a) { return a.parts; }).forEach(function (assembly) {
      var li = document.createElement('li');
      var btn = document.createElement('button');
      btn.dataset.id = assembly.id;
      btn.setAttribute('aria-pressed', 'false');
      btn.innerHTML = '<span></span><small></small>';
      btn.querySelector('span').textContent = assembly.name;
      btn.querySelector('small').textContent = assembly.parts;
      btn.addEventListener('click', function () { stopPlay(); inspectAssembly(assembly); });
      li.appendChild(btn);
      list.appendChild(li);
    });
    Q('stats').innerHTML = model.stats.map(function (s) {
      return '<div><dt>' + s[0] + '</dt><dd>' + s[1] + '</dd></div>';
    }).join('');
  }
  function wireUI() {
    Q('title').textContent = model.title;
    Q('subtitle').textContent = model.subtitle;
    Q('credit').innerHTML = model.credit;
    Q('about').innerHTML = ABOUT_HTML;
    refreshInfoVisibility();

    var downAt = null, lastHoverCheck = 0;
    var tip = Q('tip');
    var canvas = renderer.domElement;
    canvas.addEventListener('pointerleave', function () { tip.hidden = true; });
    canvas.addEventListener('pointerdown', function (ev) {
      tip.hidden = true;
      downAt = [ev.clientX, ev.clientY];
      introActive = false;
      controls.autoRotate = false;
      focus.active = false;
    });
    canvas.addEventListener('pointerup', function (ev) {
      if (!downAt || Math.hypot(ev.clientX - downAt[0], ev.clientY - downAt[1]) > 6) return;
      var part = pickPart(ev);
      if (part) inspectPart(part); else clearSelection();
    });
    canvas.addEventListener('pointermove', function (ev) {
      if (ev.pointerType !== 'mouse' || ev.buttons) return;
      var now = performance.now();
      if (now - lastHoverCheck < 60) return;
      lastHoverCheck = now;
      var part = pickPart(ev);
      tip.style.transform = 'translate(' + (ev.clientX + 14) + 'px,' + (ev.clientY + 14) + 'px)';
      if (part !== hoverPart) {
        hoverPart = part;
        canvas.style.cursor = part ? 'pointer' : 'grab';
        tip.hidden = !part;
        if (part) tip.textContent = part.link.label + ' \u00B7 ' + part.label;
        var keepShadow = shadowDirty;
        updateMaterials();
        shadowDirty = keepShadow;
      }
    });
    controls.addEventListener('change', function () { needRender = true; });

    Q('explode').addEventListener('input', function (ev) {
      stopDance(); stopPlay(); introActive = false;
      setExplode(parseFloat(ev.target.value));
    });
    Q('play').addEventListener('click', function () {
      stopDance();
      if (playing) stopPlay(); else startPlay();
    });
    Q('toggle-labels').addEventListener('click', function (ev) {
      labelsOn = !labelsOn;
      ev.currentTarget.setAttribute('aria-pressed', String(labelsOn));
      needRender = true;
    });
    Q('reset').addEventListener('click', resetAll);
    Q('dance').addEventListener('click', function () { if (dancing) stopDance(); else startDance(); });
    Q('close').addEventListener('click', clearSelection);
    Q('joint').addEventListener('input', function (ev) {
      var link = model.byName[ev.target.dataset.link];
      if (link) {
        link.angle = parseFloat(ev.target.value);
        applyJoint(link);
        Q('j-val').textContent = deg(link.angle);
        needRender = true; shadowDirty = true;
      }
    });
    Q('info').addEventListener('click', function () {
      if (!Q('inspector').hidden) {
        infoOpen = true; selectedPart = null;
        document.querySelectorAll('#list button').forEach(function (b) { b.setAttribute('aria-pressed', 'false'); });
        selectedAssembly = null;
        updateMaterials();
        hideInspector();
      } else {
        infoOpen = !infoOpen;
        refreshInfoVisibility();
      }
      needRender = true;
    });
    Q('about').addEventListener('click', function (ev) {
      if (ev.target.closest('#about-close')) { infoOpen = false; refreshInfoVisibility(); }
    });
    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') clearSelection();
      if (ev.target.tagName !== 'INPUT' && ev.target.tagName !== 'BUTTON' && ev.key === ' ') {
        ev.preventDefault();
        stopDance();
        if (playing) stopPlay(); else startPlay();
      }
    });
    window.__td = {
      setExplode: function (v) { stopPlay(); introActive = false; controls.autoRotate = false; setExplode(v); },
      view: function (x, y, z) { camera.position.set(x, y, z); controls.update(); needRender = true; },
      get model() { return model; },
      inspectPart: inspectPart,
      inspectAssembly: inspectAssembly
    };
  }

  /* ---------- Resize / render loop ---------- */
  function resize() {
    renderer.setSize(window.innerWidth, window.innerHeight);
    camera.aspect = window.innerWidth / window.innerHeight;
    camera.setViewOffset(window.innerWidth, window.innerHeight, 0, window.innerWidth <= 820 ? 72 : 44, window.innerWidth, window.innerHeight);
    camera.updateProjectionMatrix();
    needRender = true;
  }
  window.addEventListener('resize', resize);
  new IntersectionObserver(function (entries) { isVisible = entries[0].isIntersecting; }).observe(renderer.domElement);

  var lastTime = performance.now();
  function loop(now) {
    requestAnimationFrame(loop);
    var dt = Math.min((now - lastTime) / 1000, 0.05);
    lastTime = now;
    if (!isVisible || !model || document.hidden) return;
    if (introActive) {
      introT += dt / 1.5;
      setExplode(0.62 * (1 - smoothstep(0, 1, Math.min(introT, 1))));
      if (introT >= 1) {
        introActive = false;
        controls.autoRotate = !reducedMotion && !still;
      }
    }
    if (dancing) { danceElapsed += dt; dancePose(danceElapsed); }
    if (playing) {
      playElapsed += dt;
      var e = (playElapsed % 12) / 12;
      if (e < 0.4) setExplode(smoothstep(0, 0.4, e));
      else if (e < 0.55) setExplode(1);
      else if (e < 0.9) setExplode(1 - smoothstep(0.55, 0.9, e));
      else setExplode(0);
    }
    if (focus.active) {
      var before = controls.target.clone();
      controls.target.lerp(focus.target, 1 - Math.pow(0.002, dt));
      camera.position.add(controls.target.clone().sub(before));
      if (controls.target.distanceTo(focus.target) < 0.002) focus.active = false;
      needRender = true;
    }
    if (controls.autoRotate) needRender = true;
    controls.update();
    if (needRender) {
      if (shadowDirty) { renderer.shadowMap.needsUpdate = true; shadowDirty = false; }
      renderer.render(scene, camera);
      updateLabels();
      needRender = false;
    }
  }

  /* ---------- Boot: Asimov-1, and only Asimov-1 ---------- */
  resize();
  loadAsimov(function (frac) { Q('progress').style.width = (frac * 100) + '%'; })
    .then(function (loaded) {
      model = loaded;
      scene.add(model.root);
      document.documentElement.dataset.model = 'asimov';
      model.links.forEach(applyJoint);
      buildAssemblyList();
      wireUI();
      calibrate();
      buildLabels();
      frameCamera();
      updateMaterials();
      Q('loader').classList.add('done');
      if (!reducedMotion && !still) {
        introActive = true; introT = 0;
        setExplode(0.62);
      }
      requestAnimationFrame(loop);
    })
    .catch(function (err) {
      console.error(err);
      Q('loader').classList.add('done');
      Q('load-error').hidden = false;
      Q('load-error-file').textContent = String(err && err.message ? err.message : err);
    });
})();
