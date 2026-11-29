import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

// Loads a meshopt-compressed GLB and exposes a joint poser.
// Joints live on node.userData.mujoco_joints (glTF extras). Hinge/slide values are
// applied from each node's rest pose about the joint axis. One download per file;
// every loadRobot() call returns an independent clone that shares geometry.
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);

export const modelUrl = (file) => `${import.meta.env.BASE_URL}models/${file}`;
const cache = new Map();
const gltfOf = (file) => {
  if (!cache.has(file)) cache.set(file, loader.loadAsync(modelUrl(file)));
  return cache.get(file);
};

export async function loadRobot(file) {
  const gltf = await gltfOf(file);
  const root = gltf.scene.clone(true);
  const tmpAxis = new THREE.Vector3();

  let meta = null;
  const joints = [];
  root.traverse((o) => {
    const extras = o.userData || {};
    if (extras.qpos0) meta = extras;
    const list = extras.mujoco_joints;
    if (!Array.isArray(list)) return;
    for (const j of list) {
      if (j.type !== 'hinge' && j.type !== 'slide') continue;
      joints.push({ obj: o, rq: o.quaternion.clone(), rp: o.position.clone(), ...j });
    }
  });

  const qpos0 = (meta?.qpos0 || []).slice();
  const keys = Object.fromEntries((meta?.keyframes || []).map((k) => [k.name, k.qpos]));
  const home = (keys.home || keys.stand || keys.hover || qpos0).slice();

  function apply(qpos) {
    if (!qpos) return;
    for (const j of joints) {
      const v = qpos[j.qposadr];
      if (v == null) continue;
      tmpAxis.set(j.axis[0], j.axis[1], j.axis[2]);
      if (j.type === 'hinge') {
        j.obj.quaternion.copy(j.rq);
        j.obj.rotateOnAxis(tmpAxis, v);
      } else {
        j.obj.position.copy(j.rp).addScaledVector(tmpAxis, v);
      }
    }
  }
  apply(home);

  const byName = (name) => joints.find((j) => j.name === name);

  // copy a key pose, then write named hinge/slide values (absolute radians / metres)
  function pose(base, overrides) {
    const q = (typeof base === 'string' ? keys[base] : base)?.slice() || home.slice();
    for (const [name, val] of Object.entries(overrides || {})) {
      const j = byName(name);
      if (j && j.qposadr != null) q[j.qposadr] = val;
    }
    apply(q);
    return q;
  }

  // scale to a target height, stand on y=0, centre on x/z
  function fit(height) {
    root.updateWorldMatrix(true, true);
    let b = new THREE.Box3().setFromObject(root);
    root.scale.setScalar(height / Math.max(1e-6, b.max.y - b.min.y));
    root.updateWorldMatrix(true, true);
    b = new THREE.Box3().setFromObject(root);
    root.position.x -= (b.min.x + b.max.x) / 2;
    root.position.z -= (b.min.z + b.max.z) / 2;
    root.position.y -= b.min.y;
    return root.scale.x;
  }

  return { root, joints, keys, qpos0, home, apply, pose, byName, fit };
}
