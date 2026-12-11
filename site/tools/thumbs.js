// Dev-only: renders a page's 3D stage to a still (used for project-card images). Not part of the build.
import { mountStage } from '../src/stage.js';
const q = new URLSearchParams(location.search);
const stage = await mountStage(document.getElementById('c'), q.get('scene'), { thumb: true, a0: q.has('a0') ? +q.get('a0') : undefined, r: q.has('r') ? +q.get('r') : undefined });
await stage.ready;
await new Promise((r) => setTimeout(r, 900));
window.__done = true;
