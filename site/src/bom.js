import parts from './data/asimov1-parts.json';

// Asimov-1 parts explorer. List + filter run without three.js; the bounding-box
// viewer is loaded on first use so the rest of the page stays light.
const $ = (s) => document.querySelector(s);
const FIN = { orange: '#ff9d3c', black: '#8da39a', steel: '#b9c7d6' };
let sel = null, link = 'all', q = '', viewer = null, inited = false;

const rows = parts.parts.map(([id, linkId, label, asm, finish, size, hw]) => ({ id, linkId, label, asm, finish, size, hw: !!hw }));
const pad = (n) => String(n).padStart(3, '0');
const mm = (n) => `${n.toFixed(1)} mm`;

function bars() {
  const counts = new Map();
  rows.forEach((r) => counts.set(r.linkId, { label: r.label, n: (counts.get(r.linkId)?.n || 0) + 1 }));
  const list = [...counts.entries()].sort((a, b) => b[1].n - a[1].n);
  const max = list[0][1].n;
  $('#bom-bars').innerHTML = `<button class="bar ${link === 'all' ? 'on' : ''}" data-link="all"><span>All links</span><i style="--w:100%"></i><b>${rows.length}</b></button>` +
    list.map(([k, v]) => `<button class="bar ${link === k ? 'on' : ''}" data-link="${k}"><span>${v.label}</span><i style="--w:${(v.n / max) * 100}%"></i><b>${v.n}</b></button>`).join('');
}

function filtered() {
  const qq = q.trim().toLowerCase();
  return rows.filter((r) => (link === 'all' || r.linkId === link) && (!qq || `${r.id} ${r.label} ${r.finish} ${r.asm} ${r.hw ? 'hardware' : ''}`.toLowerCase().includes(qq)));
}

function list() {
  const f = filtered();
  $('#bom-count').textContent = `${f.length} of ${rows.length} parts`;
  $('#bom-table tbody').innerHTML = f.map((r) => `<tr data-id="${r.id}" class="${sel?.id === r.id ? 'on' : ''}" tabindex="0"><td>${pad(r.id)}</td><td>${r.label}${r.hw ? ' <span class="shui-badge">hardware</span>' : ''}</td><td><i class="sw" style="background:${FIN[r.finish]}"></i>${r.finish}</td><td>${r.size.map((n) => n.toFixed(0)).join(' × ')}</td></tr>`).join('') || '<tr><td colspan="4">No parts match.</td></tr>';
}

function select(r) {
  sel = r;
  $('#bom-title').textContent = `Part ${pad(r.id)} · ${r.label}`;
  const flag = $('#bom-flag'); flag.textContent = r.hw ? 'hardware' : 'machined part'; flag.className = `shui-badge ${r.hw ? '' : 'ok'}`;
  $('#bd-x').textContent = mm(r.size[0]); $('#bd-y').textContent = mm(r.size[1]); $('#bd-z').textContent = mm(r.size[2]);
  $('#bd-asm').textContent = r.asm.replace('_', ' ');
  document.querySelectorAll('#bom-table tbody tr').forEach((tr) => tr.classList.toggle('on', +tr.dataset.id === r.id));
  viewer?.show(r.size, FIN[r.finish]);
}

export async function initBom() {
  if (inited) { viewer?.resize(); return; }
  inited = true;
  bars(); list();
  $('#bom-bars').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; link = b.dataset.link; bars(); list(); });
  $('#bom-search').addEventListener('input', (e) => { q = e.target.value; list(); });
  const pick = (e) => { const tr = e.target.closest('tr[data-id]'); if (tr) select(rows[+tr.dataset.id]); };
  $('#bom-table').addEventListener('click', pick);
  $('#bom-table').addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e); } });
  sel = rows[0];
  try {
    const { createBoxViewer } = await import('./boxviewer.js');
    viewer = createBoxViewer($('#bom-canvas'));
  } catch { $('#bom-canvas').replaceWith(Object.assign(document.createElement('p'), { className: 'note', textContent: 'The 3D preview needs WebGL.' })); }
  select(sel);
}
