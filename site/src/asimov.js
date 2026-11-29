import plates from './data/asimov1-plates.json';
import pol from './data/asimov1-policies.json';
import rig from './data/asimov1-rig.json';
import notes from './data/asimov1-field-notes.json';
import { createTeardown, ROBOTS } from './teardown.js';

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const deg = (r) => Math.round((r * 180) / Math.PI);
const STOPS = ['Assembled', 'Assemblies', 'Every part'];
let td = null, started = false;

/* ───────── teardown ───────── */
function stopLabel(v) { return v < 0.25 ? STOPS[0] : v < 0.75 ? STOPS[1] : STOPS[2]; }

function infoCard(a, spec) {
  const j = a.joints;
  const range = j.length ? j.map((x) => `<li><span>${esc(x.name)}</span><b>${x.lo == null ? '' : x.deg === false ? `${x.lo.toFixed(2)} to ${x.hi.toFixed(2)} m` : `${deg(x.lo)}° to ${deg(x.hi)}°`}</b></li>`).join('') : '<li><span>No joints</span><b>fixed</b></li>';
  return `<h3>${esc(a.label)}</h3><p>${esc(a.text)}</p>
    <dl class="td-stats"><div><dt>Joints</dt><dd>${j.length}</dd></div><div><dt>Parts shown</dt><dd>${a.parts}</dd></div>${a.mass ? `<div><dt>Mass</dt><dd>${a.mass.toFixed(2)} kg</dd></div>` : `<div><dt>Triangles</dt><dd>${Math.round(a.tris).toLocaleString()}</dd></div>`}</dl>
    <ul class="td-joints">${range}</ul>`;
}

async function pickRobot(id) {
  const load = $('td-load'); load.hidden = false; load.textContent = 'Loading parts…';
  document.querySelectorAll('#td-robots button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.id === id)));
  $('td-credit').textContent = ROBOTS[id].credit;
  $('td-credit').dataset.copyleft = ROBOTS[id].copyleft ? '1' : '';
  $('td-info').innerHTML = '<h3>Loading…</h3>';
  setExplodeUi(0); $('td-auto').setAttribute('aria-pressed', 'false'); $('td-auto').textContent = 'Play';
  try { await td.load(id); } catch (e) { load.textContent = 'Could not load this model.'; console.warn(e); }
}

function setExplodeUi(v) {
  $('td-explode').value = Math.round(v * 100);
  $('td-explode-out').textContent = stopLabel(v);
  document.querySelectorAll('#td-stops button').forEach((b) => b.classList.toggle('on', Math.abs(+b.dataset.v / 100 - v) < 0.12));
}

function initTeardown() {
  const robots = $('td-robots');
  robots.innerHTML = Object.entries(ROBOTS).map(([id, r]) => `<button type="button" data-id="${id}" aria-pressed="false">${esc(r.label)}${id === 'asimov1' ? '' : ' <i>third-party</i>'}</button>`).join('');
  let asmId = null, spec = null, asms = [];
  const showAsm = (id) => {
    asmId = asmId === id ? null : id; td.setFocus(asmId);
    document.querySelectorAll('#td-chips button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.id === asmId)));
    const a = asms.find((x) => x.id === asmId);
    $('td-info').innerHTML = a ? infoCard(a, spec) : overall();
  };
  const overall = () => {
    const joints = asms.reduce((n, a) => n + a.joints.length, 0), parts = asms.reduce((n, a) => n + a.parts, 0);
    const mass = asms.reduce((n, a) => n + a.mass, 0);
    const miss = spec?.missing?.length || 0;
    return `<h3>${esc(spec.label)}</h3><p>Pick an assembly to isolate it, or click any part.</p>
      <dl class="td-stats"><div><dt>Assemblies</dt><dd>${asms.length}</dd></div><div><dt>Joints</dt><dd>${joints}</dd></div><div><dt>Parts shown</dt><dd>${parts}</dd></div>${mass ? `<div><dt>Mass</dt><dd>${mass.toFixed(1)} kg</dd></div>` : ''}</dl>
      ${miss ? `<p class="mut">Mesh unavailable for ${miss} bought-hardware part${miss === 1 ? '' : 's'} (${spec.missing.map((m) => m.id).join(', ')}). They are not drawn as boxes.</p>` : ''}`;
  };
  td = createTeardown($('td-canvas'), {
    progress: (p) => { $('td-load').hidden = p >= 1; $('td-load').textContent = `Loading parts… ${Math.round(p * 100)}%`; },
    ready: ({ spec: sp, asms: list }) => {
      spec = sp; asms = list; asmId = null; $('td-load').hidden = true;
      $('td-chips').innerHTML = list.map((a) => `<button type="button" data-id="${esc(a.id)}" aria-pressed="false">${esc(a.label)}</button>`).join('');
      $('td-info').innerHTML = overall();
    },
    level: (v) => setExplodeUi(v),
    autoOff: () => { $('td-auto').setAttribute('aria-pressed', 'false'); $('td-auto').textContent = 'Play'; },
    hover: (it) => {
      const tip = $('td-tip'); if (!it) { tip.hidden = true; return; }
      tip.hidden = false; tip.textContent = it.id != null ? `Part ${it.id} · ${it.link}` : it.link;
    },
    select: (it) => {
      if (!it) { $('td-info').innerHTML = asmId ? infoCard(asms.find((x) => x.id === asmId), spec) : overall(); return; }
      const a = asms.find((x) => x.id === it.asm);
      $('td-info').innerHTML = it.id != null
        ? `<h3>Part ${it.id}</h3><p>${esc(it.link)} · ${esc(a.label)}${it.hw ? ' · bought hardware' : ''}</p><dl class="td-stats"><div><dt>Width</dt><dd>${Math.round(it.size[0])} mm</dd></div><div><dt>Depth</dt><dd>${Math.round(it.size[1])} mm</dd></div><div><dt>Height</dt><dd>${Math.round(it.size[2])} mm</dd></div></dl><p class="mut">Finish: ${{ o: 'orange', b: 'black', s: 'steel' }[it.finish] || 'black'}.</p>`
        : `<h3>${esc(it.link)}</h3><p>One mesh in the ${esc(a.label)} assembly.</p>`;
    },
  });
  robots.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) pickRobot(b.dataset.id); });
  $('td-chips').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) showAsm(b.dataset.id); });
  $('td-explode').addEventListener('input', (e) => { const v = e.target.value / 100; td.play(false); td.setLevel(v); setExplodeUi(v); $('td-auto').setAttribute('aria-pressed', 'false'); $('td-auto').textContent = 'Play'; });
  $('td-stops').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; td.play(false); td.setLevel(+b.dataset.v / 100); setExplodeUi(+b.dataset.v / 100); });
  $('td-auto').addEventListener('click', () => { const on = $('td-auto').getAttribute('aria-pressed') !== 'true'; $('td-auto').setAttribute('aria-pressed', String(on)); $('td-auto').textContent = on ? 'Pause' : 'Play'; td.play(on); });
  $('td-reset').addEventListener('click', () => { td.reset(); asmId = null; setExplodeUi(0); $('td-auto').setAttribute('aria-pressed', 'false'); $('td-auto').textContent = 'Play'; document.querySelectorAll('#td-chips button').forEach((b) => b.setAttribute('aria-pressed', 'false')); $('td-info').innerHTML = overall(); });
  pickRobot('asimov1');
}

/* ───────── print planner ───────── */
const ASMNAME = Object.fromEntries([['head', 'Head'], ['torso', 'Torso'], ['pelvis', 'Pelvis'], ['left_arm', 'Left arm'], ['right_arm', 'Right arm'], ['left_leg', 'Left leg'], ['right_leg', 'Right leg']]);
function initPlanner() {
  let bed = '256', asm = 'head', idx = 0;
  const beds = Object.keys(plates.beds);
  $('pp-beds').innerHTML = beds.map((b) => `<button class="shui-tab" role="tab" data-b="${b}">${b} mm</button>`).join('');
  $('pp-asm').innerHTML = Object.entries(ASMNAME).map(([k, v]) => `<option value="${k}">${v}</option>`).join('');
  const draw = () => {
    const B = plates.beds[bed], list = B.asm[asm] || [], pl = list[idx] || [];
    $('pp-idx').textContent = `${list.length ? idx + 1 : 0} / ${list.length}`;
    document.querySelectorAll('#pp-beds button').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.b === bed)));
    $('pp-stats').innerHTML = [['Printable parts', B.fit], ['Bought hardware', B.hardware], ['Plates in all', B.plates], ['Too big for this bed', B.tooBig.length]].map(([k, v]) => `<div><b>${v}</b><span>${k}</span></div>`).join('');
    const c = $('pp-canvas'), g = c.getContext('2d'), S = c.width / +bed;
    g.clearRect(0, 0, c.width, c.height); g.fillStyle = '#07130f'; g.fillRect(0, 0, c.width, c.height);
    g.strokeStyle = 'rgba(0,229,160,.14)'; g.lineWidth = 1;
    for (let m = 0; m <= +bed; m += 20) { g.beginPath(); g.moveTo(m * S, 0); g.lineTo(m * S, c.height); g.moveTo(0, m * S); g.lineTo(c.width, m * S); g.stroke(); }
    g.strokeStyle = '#00e5a0'; g.lineWidth = 2; g.strokeRect(1, 1, c.width - 2, c.height - 2);
    g.font = '600 15px "Share Tech Mono", monospace';
    pl.forEach(([id, x, y, w, h]) => {
      g.fillStyle = 'rgba(255,130,38,.78)'; g.fillRect(x * S + 1, y * S + 1, w * S - 2, h * S - 2);
      g.strokeStyle = '#ffb27a'; g.lineWidth = 1; g.strokeRect(x * S + 1, y * S + 1, w * S - 2, h * S - 2);
      if (w * S > 34 && h * S > 18) { g.fillStyle = '#12090a'; g.fillText(String(id), x * S + 6, y * S + 18); }
    });
    const max = Math.max(...Object.values(B.perAsm));
    $('pp-bars').innerHTML = Object.entries(ASMNAME).map(([k, v]) => `<button type="button" class="pp-bar${k === asm ? ' on' : ''}" data-a="${k}"><span>${v}</span><i style="width:${(B.perAsm[k] / max) * 100}%"></i><b>${B.perAsm[k]}</b></button>`).join('');
    $('pp-note').textContent = `${B.tooBig.length} part${B.tooBig.length === 1 ? '' : 's'} do not fit a ${bed} mm bed in any orientation and would need splitting or a bigger printer (part ${B.tooBig.map((t) => t[0]).join(', ')}). ${plates.model}.`;
  };
  $('pp-beds').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { bed = b.dataset.b; idx = 0; draw(); } });
  $('pp-asm').addEventListener('change', (e) => { asm = e.target.value; idx = 0; draw(); });
  $('pp-bars').addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { asm = b.dataset.a; $('pp-asm').value = asm; idx = 0; draw(); } });
  $('pp-prev').addEventListener('click', () => { const n = (plates.beds[bed].asm[asm] || []).length; if (n) idx = (idx + n - 1) % n; draw(); });
  $('pp-next').addEventListener('click', () => { const n = (plates.beds[bed].asm[asm] || []).length; if (n) idx = (idx + 1) % n; draw(); });
  $('pp-asm').value = asm; draw();
}

/* ───────── policies ───────── */
function initPolicies() {
  $('pol-attr').textContent = pol.attribution;
  const verdictCls = ['go', 'hold', 'stop'];
  $('pol-laws').innerHTML = `<div class="laws-row">${pol.laws.map((l) => `<article class="law"><span class="law-n">Law ${l.law}</span><h3>${esc(l.name)}</h3><p>${esc(l.rule)}</p></article>`).join('')}</div>
    <div class="verdicts" role="note">${pol.verdicts.map((v, i) => `<span class="verdict ${verdictCls[i]}">${v}</span>`).join('<i>→</i>')}<p>${esc(pol.note)}</p></div>`;
  const cls = (s) => (/^LIVE/.test(s) ? 'live' : /^SIM/.test(s) ? 'sim' : 'plan');
  const short = (s) => s.split(/ \(| —/)[0];
  $('pol-grid').innerHTML = pol.policies.map((p) => `<article class="pol ${cls(p.status)}"><header><span class="pol-n">${p.id === 8 ? '+1' : p.id}</span><span class="pol-chip ${cls(p.status)}">${esc(short(p.status))}</span></header>
    <h3>${esc(p.name)}</h3><p>${esc(p.summary.length > 230 ? p.summary.slice(0, 227).replace(/\s+\S*$/, '') + '…' : p.summary)}</p>
    ${p.tool ? `<code>${esc(p.tool)}</code>` : '<code class="none">design only, no code yet</code>'}<small>${esc(p.status)}</small><button type="button" class="pol-more" data-id="${p.id}" aria-expanded="false">Read more</button></article>`).join('');
  $('pol-grid').addEventListener('click', (e) => { const b = e.target.closest('.pol-more'); if (b) openPolicy(+b.dataset.id, b); });
}

const table = (rows) => `<dl class="fn-rows">${rows.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>`;
function openPolicy(id, btn) {
  const box = $('pol-detail'), p = pol.policies.find((x) => x.id === id), n = notes.policies[id] || {}, x = notes.extras[id];
  document.querySelectorAll('.pol-more').forEach((b) => { b.setAttribute('aria-expanded', String(b === btn)); b.textContent = b === btn ? 'Showing below' : 'Read more'; });
  let h = `<header><h3>${p.id === 8 ? '+1' : p.id} · ${esc(p.name)}</h3><button type="button" class="shui-btn ghost sm" id="pol-close">Close</button></header>`;
  if (n.menlo) h += `<div class="fn-why"><div><b>Why it helps Menlo</b><p>${esc(n.menlo)}</p></div><div><b>Why it helps owners</b><p>${esc(n.customers)}</p></div></div>`;
  if (id === 1) h += governorDemo();
  if (x) h += `<h4>${esc(x.title)}</h4>${x.rows.length ? table(x.rows) : ''}${x.notes.length ? `<ul class="fn-notes">${x.notes.map((t) => `<li>${esc(t)}</li>`).join('')}</ul>` : ''}`;
  if (id === 3) h += orderToWalking();
  if (n.notYet) h += `<p class="fn-not"><b>Not done yet:</b> ${esc(n.notYet)}</p>`;
  if (n.origin) h += `<p class="mut">Origin: ${esc(n.origin)}</p>`;
  box.innerHTML = h; box.hidden = false;
  $('pol-close').onclick = () => { box.hidden = true; document.querySelectorAll('.pol-more').forEach((b) => { b.setAttribute('aria-expanded', 'false'); b.textContent = 'Read more'; }); };
  if (id === 1) wireGovernor(); if (id === 3) wireWalk();
  box.scrollIntoView({ behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'nearest' });
}
const governorDemo = () => `<h4>Try the Governor</h4><div class="gv"><div class="gv-pick" id="gv-pick">${notes.governorSituations.map((s, i) => `<button type="button" data-i="${i}">${esc(s[0])}</button>`).join('')}</div><div class="gv-out" id="gv-out"><span class="verdict go">GO</span><p>${esc(notes.governorSituations[0][2])}</p></div></div>`;
function wireGovernor() {
  $('gv-pick').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; const s = notes.governorSituations[+b.dataset.i];
    document.querySelectorAll('#gv-pick button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    $('gv-out').innerHTML = `<span class="verdict ${s[1].toLowerCase()}">${s[1]}</span><p>${esc(s[2])}</p>`; });
}
function orderToWalking() {
  const w = notes.firstWalk, b = notes.bom, tot = b.modules.reduce((a, m) => a + m[2], 0);
  return `<h4>Know before you pay</h4>${table(w.know)}${table(w.price)}
    <h4>The 10 checks before first walk</h4><p class="mut">Tick each one as you finish it. Progress stays in this tab only.</p>
    <ol class="fw-steps" id="fw-steps">${w.steps.map((t, i) => `<li><label><input type="checkbox" data-i="${i}" /> <span>${esc(t)}</span></label></li>`).join('')}</ol>
    <div class="fw-gate" id="fw-gate" role="status"></div>
    <h4>Build parts by module</h4><div class="fw-bom">${b.modules.map((m) => `<div><b>${m[2]}</b><span>${m[0]} ${esc(m[1])}</span></div>`).join('')}<div class="tot"><b>${tot}</b><span>Total parts</span></div></div>
    <p class="mut">${esc(b.note)}</p>`;
}
function wireWalk() {
  const upd = () => { const done = document.querySelectorAll('#fw-steps input:checked').length, n = notes.firstWalk.steps.length;
    $('fw-gate').className = 'fw-gate' + (done === n ? ' open' : ''); $('fw-gate').textContent = done === n ? 'FIRST WALK: UNLOCKED. Small, witnessed, flat floor.' : `FIRST WALK: LOCKED. ${n - done} check${n - done === 1 ? '' : 's'} to go. ${done} of ${n} done.`; };
  $('fw-steps').addEventListener('change', upd); upd();
}

export function initAsimovPage() {
  if (started) { td?.resize(); return; }
  started = true;
  initPolicies(); initPlanner();
  const stage = $('td-canvas');
  const go = () => initTeardown();
  if ('IntersectionObserver' in window) {
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { io.disconnect(); go(); } }, { rootMargin: '300px' });
    io.observe(stage);
  } else go();
}
