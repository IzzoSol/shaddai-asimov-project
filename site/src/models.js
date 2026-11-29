import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

// Load a Menagerie-derived, meshopt-compressed GLB and expose a joint poser.
// Joints live on node.userData.mujoco_joints (glTF extras). Hinge/slide
// offsets are applied from each node's rest pose, about the joint axis.
const loader = new GLTFLoader();
loader.setMeshoptDecoder(MeshoptDecoder);

export async function loadRobot(url) {
  const gltf = await loader.loadAsync(url);
  const root = gltf.scene;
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
      if (!o.userData._restQuat) {
        o.userData._restQuat = o.quaternion.clone();
        o.userData._restPos = o.position.clone();
      }
      joints.push({ obj: o, ...j });
    }
  });

  const qpos0 = (meta?.qpos0 || []).slice();
  const keys = Object.fromEntries((meta?.keyframes || []).map((k) => [k.name, k.qpos]));

  function apply(qpos) {
    if (!qpos) return;
    for (const j of joints) {
      const v = qpos[j.qposadr];
      if (v == null) continue;
      if (j.type === 'hinge') {
        j.obj.quaternion.copy(j.obj.userData._restQuat);
        tmpAxis.set(j.axis[0], j.axis[1], j.axis[2]);
        j.obj.rotateOnAxis(tmpAxis, v);
      } else {
        j.obj.position.copy(j.obj.userData._restPos);
        tmpAxis.set(j.axis[0], j.axis[1], j.axis[2]);
        j.obj.position.addScaledVector(tmpAxis, v);
      }
    }
  }

  // start in the author's home/stand pose when one exists
  apply(keys.home || keys.stand || qpos0);

  function byName(name) {
    return joints.find((j) => j.name === name);
  }

  // copy a key pose, then write named hinge/slide values (absolute radians / metres)
  function pose(base, overrides) {
    const q = (typeof base === 'string' ? keys[base] : base)?.slice() || qpos0.slice();
    for (const [name, val] of Object.entries(overrides || {})) {
      const j = byName(name);
      if (j && j.qposadr != null) q[j.qposadr] = val;
    }
    apply(q);
    return q;
  }

  function sitOnGround() {
    root.updateWorldMatrix(true, true);
    const box = new THREE.Box3().setFromObject(root);
    if (Number.isFinite(box.min.y)) root.position.y -= box.min.y;
  }

  return { root, joints, keys, qpos0, apply, pose, byName, sitOnGround };
}
