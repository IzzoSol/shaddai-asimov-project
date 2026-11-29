import './styles/sh-ui.css';
import './styles/site.css';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { modules, roadmap } from './data/modules.js';
import { tools } from './data/catalog.js';
import { projects, categories, cardHTML, detailHTML, getProject, overviewHTML, assetUrl, thumbFor, origins } from './projects.js';
import { shouldPlayIntro, playIntro } from './intro.js';
import sapData from './data/sap-growth.json';
import { SPECIES, height, crown, carbonT } from './data/species.js';

gsap.registerPlugin(ScrollTrigger);
gsap.ticker.lagSmoothing(0);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
if (!reduce) document.documentElement.classList.add('motion');
const $ = (s, r = document) => r.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

// ── hero ──
const hudRobot = $('#hud-robot'), hudClass = $('#hud-class');
let hero = null;
import('./hero.js')
  .then(({ initHero }) => { hero = initHero($('#hero-canvas'), { onShow: (name, cls) => { hudRobot.textContent = name; hudClass.textContent = cls; } }); })
  .catch(() => document.documentElement.classList.add('no-webgl'));
ScrollTrigger.create({ trigger: '#hero', start: 'top top', end: 'bottom top', onUpdate: (s) => hero?.setScroll(s.progress) });

// split hero title into words for the entrance
const title = $('[data-split]');
title.innerHTML = title.innerHTML
  .split(/(<br\s*\/?>)/)
  .map((part) => (part.startsWith('<br') ? part : part.split(' ').filter(Boolean).map((w) => `<span class="w"><span>${w}</span></span>`).join(' ')))
  .join('');

function heroEntrance() {
  if (reduce) return;
  gsap.timeline({ delay: 0.1 })
    .from('.kicker', { y: 16, opacity: 0, duration: 0.6, ease: 'power3.out' })
    .from('.hero-title .w > span', { yPercent: 110, duration: 1, stagger: 0.06, ease: 'expo.out' }, '-=0.3')
    .from('.hero-sub', { y: 20, opacity: 0, duration: 0.8, ease: 'power3.out' }, '-=0.6')
    .from('.hero-cta > *', { y: 16, opacity: 0, duration: 0.6, stagger: 0.08, ease: 'power3.out' }, '-=0.5')
    .from('.hud > div', { x: 20, opacity: 0, duration: 0.6, stagger: 0.08 }, '-=0.5');
}
if (!reduce) {
  gsap.to('.hero-copy', { yPercent: -18, opacity: 0.15, ease: 'none', scrollTrigger: { trigger: '#hero', start: 'top top', end: 'bottom top', scrub: true } });
}

// ── cinematic intro → shutter opens on the live hero ──
const introEl = $('#intro');
if (introEl && shouldPlayIntro()) {
  playIntro(introEl, {
    labels: categories.map((c) => c.label),
    onReveal: () => { hero?.start?.(); heroEntrance(); },
  });
} else {
  introEl?.remove();
  document.documentElement.classList.remove('intro-on');
  heroEntrance();
}

// ── reel (HyperFrames render) ──
const reelDlg = $('#reel'), reelVid = $('#reel-video');
$('#reel-open').addEventListener('click', () => { reelDlg.showModal(); reelVid.play().catch(() => {}); });
const closeReel = () => { reelVid.pause(); reelDlg.close(); };
$('#reel-close').addEventListener('click', closeReel);
reelDlg.addEventListener('click', (e) => { if (e.target === reelDlg) closeReel(); });
reelDlg.addEventListener('close', () => reelVid.pause());

// ── chapters: scroll-driven horizontal reel of every category ──
const chapTrack = $('#chap-track');
chapTrack.innerHTML = categories.map((c, i) => {
  const list = projects.filter((p) => p.category === c.id);
  return `
  <article class="chap" data-cat="${c.id}">
    <div class="chap-media"><img src="${esc(assetUrl(`media/cat-${c.id}-a.jpg`))}" alt="" loading="lazy" /></div>
    <div class="chap-body">
      <span class="chap-n">${String(i + 1).padStart(2, '0')}</span>
      <h3>${esc(c.label)}</h3>
      <p>${esc(c.blurb)}</p>
      <footer><span class="shui-badge">${list.length} ${list.length === 1 ? 'project' : 'projects'}</span><a class="shui-btn soft sm" href="#/c/${c.id}">Open ${esc(c.label)} →</a></footer>
    </div>
  </article>`;
}).join('');
const wide = matchMedia('(min-width: 900px)');
if (!reduce && wide.matches) {
  const dist = () => chapTrack.scrollWidth - chapTrack.parentElement.clientWidth;
  gsap.to(chapTrack, {
    x: () => -dist(), ease: 'none',
    scrollTrigger: { trigger: '#chapters', pin: '.chap-pin', start: 'top top', end: () => `+=${dist()}`, scrub: 0.6, invalidateOnRefresh: true,
      onUpdate: (s) => $('.chap-progress span').style.transform = `scaleX(${s.progress})` },
  });
  gsap.utils.toArray('.chap').forEach((el) => gsap.from(el.querySelector('.chap-media'), { scale: 1.15, ease: 'none', scrollTrigger: { trigger: '#chapters', start: 'top top', end: 'bottom bottom', scrub: true } }));
} else {
  document.documentElement.classList.add('chap-stack');
}

// ── repo map ──
$('#module-grid').innerHTML = modules.map((m, i) => `
  <article class="module reveal" data-tone="${m.tone}">
    <div class="module-glow" aria-hidden="true"></div>
    <header><span class="mn">${String(i + 1).padStart(2, '0')}</span><span class="shui-badge ${m.tone}">${esc(m.status)}</span></header>
    <h3>${esc(m.title)}</h3>
    <p>${esc(m.blurb)}</p>
    <code>${esc(m.path)}</code>
    <footer>
      ${m.tab ? `<a class="shui-btn soft sm" href="#/c/${m.tab}">Open page</a>` : m.href?.startsWith('#') ? `<a class="shui-btn soft sm" href="${m.href}">Open page</a>` : ''}
      ${m.ext ? `<a class="shui-btn ghost sm" href="${m.ext}" target="_blank" rel="noopener">Source ↗</a>` : ''}
    </footer>
  </article>`).join('');
// pointer-tracked glow on cards
document.querySelectorAll('.module').forEach((el) => {
  el.addEventListener('pointermove', (e) => {
    const r = el.getBoundingClientRect();
    el.style.setProperty('--mx', `${e.clientX - r.left}px`);
    el.style.setProperty('--my', `${e.clientY - r.top}px`);
  });
});

// ── catalog ──
const grid = $('#catalog-grid');
let tier = 'all', q = '';
const tierLabel = { now: 'Runs now', ref: 'Reference', future: 'GPU / hardware' };
const tierTone = { now: 'ok', ref: '', future: 'warn' };
function renderCatalog() {
  const qq = q.trim().toLowerCase();
  const list = tools.filter((t) => (tier === 'all' || t.tier === tier) &&
    (!qq || `${t.name} ${t.by} ${t.license} ${t.kind} ${t.use} ${t.status}`.toLowerCase().includes(qq)));
  grid.innerHTML = list.length ? list.map((t) => `
    <a class="tool" href="${esc(t.url)}" target="_blank" rel="noopener">
      <div class="tool-top"><span class="kind">${t.kind}</span><span class="shui-badge ${tierTone[t.tier]}">${tierLabel[t.tier]}</span></div>
      <h4>${esc(t.name)}</h4>
      ${t.by ? `<p class="by">${esc(t.by)}</p>` : ''}
      <p class="use">${esc(t.use || t.status)}</p>
      <div class="lic ${t.copyleft ? 'cl' : ''}">${esc(t.license)}${t.copyleft ? ' · copyleft' : ''}</div>
    </a>`).join('') : `<div class="shui-empty"><div class="ic">⌁</div><h4>Nothing matches</h4><p>Try a robot name, a simulator, or a license like MIT.</p></div>`;
  if (!reduce) gsap.from(grid.children, { y: 14, opacity: 0, duration: 0.4, stagger: 0.02, ease: 'power2.out', overwrite: true });
}
$('#cat-tabs').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  tier = b.dataset.tier;
  [...e.currentTarget.children].forEach((x) => x.setAttribute('aria-selected', String(x === b)));
  renderCatalog();
});
$('#cat-search').addEventListener('input', (e) => { q = e.target.value; renderCatalog(); });
renderCatalog();

// ── roadmap ──
$('#timeline').innerHTML = roadmap.map((r) => `
  <li class="tl reveal" data-state="${r.state}">
    <span class="tl-dot" aria-hidden="true"></span>
    <span class="tl-label">${r.label}</span>
    <h4>${esc(r.title)}</h4>
    <p>${esc(r.body)}</p>
  </li>`).join('');


// non-home pages animate on entry instead of on scroll
document.querySelectorAll('.view:not(#view-home) .reveal').forEach((e) => e.classList.remove('reveal'));
// ── scroll reveals + counters ──
if (!reduce) {
  ScrollTrigger.batch('.reveal', {
    start: 'top 88%',
    once: true,
    onEnter: (els) => gsap.fromTo(els, { y: 36, opacity: 0 }, { y: 0, opacity: 1, duration: 0.9, stagger: 0.08, ease: 'expo.out', overwrite: true }),
  });
  document.querySelectorAll('[data-count]').forEach((el) => {
    const end = +el.dataset.count, o = { v: 0 };
    ScrollTrigger.create({ trigger: el, start: 'top 90%', once: true,
      onEnter: () => gsap.to(o, { v: end, duration: 1.6, ease: 'power2.out', onUpdate: () => (el.textContent = Math.round(o.v)) }) });
  });
  gsap.to('.marquee-track', { xPercent: -50, duration: 28, ease: 'none', repeat: -1 });
  gsap.utils.toArray('.frame img').forEach((img) => gsap.fromTo(img, { scale: 1.12 }, { scale: 1, ease: 'none', scrollTrigger: { trigger: img, scrub: true } }));
} else {
  document.documentElement.classList.add('reduced');
}



// ── forest twin calculator ──
const sel = $('#species'), yrs = $('#years'), cnt = $('#count');
if (sel && yrs && cnt) {
  sel.innerHTML = Object.keys(SPECIES).map((s) => `<option>${s}</option>`).join('');
  const chart = $('#twin-chart'), ctx = chart.getContext('2d');
  function fmt(n, d = 1) { return n.toLocaleString(undefined, { maximumFractionDigits: d, minimumFractionDigits: d }); }
  function drawTwin() {
    const p = SPECIES[sel.value], y = +yrs.value, n = +cnt.value;
    $('#years-out').textContent = y; $('#count-out').textContent = n;
    const h = height(y, p);
    $('#st-h').textContent = fmt(h);
    $('#st-c').textContent = fmt(crown(h, p));
    $('#st-co2').textContent = fmt(carbonT(h, p) * n, 1);

    const W = chart.width, H = chart.height, pad = 34;
    ctx.clearRect(0, 0, W, H);
    ctx.font = '11px "Share Tech Mono", monospace';
    ctx.strokeStyle = 'rgba(120,150,140,.18)'; ctx.fillStyle = '#6f8a80';
    for (let i = 0; i <= 5; i++) {
      const yy = pad + ((H - pad * 2) * i) / 5;
      ctx.beginPath(); ctx.moveTo(pad, yy); ctx.lineTo(W - 10, yy); ctx.stroke();
      ctx.fillText(String(Math.round(25 - i * 5)), 6, yy + 4);
    }
    ctx.fillText('m', 6, pad - 14);
    ctx.fillText('year 0', pad, H - 10); ctx.fillText('15', W - 26, H - 10);
    const X = (a) => pad + ((W - pad - 10) * a) / 15, Y = (m) => H - pad - ((H - pad * 2) * m) / 25;
    Object.values(SPECIES).forEach((q) => {
      ctx.beginPath();
      for (let a = 0; a <= 15; a += 0.25) { const m = height(a, q); a ? ctx.lineTo(X(a), Y(m)) : ctx.moveTo(X(a), Y(m)); }
      ctx.strokeStyle = 'rgba(0,229,160,.12)'; ctx.lineWidth = 1; ctx.stroke();
    });
    const grad = ctx.createLinearGradient(0, pad, 0, H - pad);
    grad.addColorStop(0, 'rgba(0,229,160,.35)'); grad.addColorStop(1, 'rgba(0,229,160,0)');
    ctx.beginPath(); ctx.moveTo(X(0), Y(0));
    for (let a = 0; a <= y; a += 0.25) ctx.lineTo(X(a), Y(height(a, p)));
    ctx.lineTo(X(y), Y(0)); ctx.closePath(); ctx.fillStyle = grad; ctx.fill();
    ctx.beginPath();
    for (let a = 0; a <= 15; a += 0.25) { const m = height(a, p); a ? ctx.lineTo(X(a), Y(m)) : ctx.moveTo(X(a), Y(m)); }
    ctx.strokeStyle = '#00e5a0'; ctx.lineWidth = 2; ctx.stroke();
    ctx.beginPath(); ctx.arc(X(y), Y(h), 5, 0, Math.PI * 2); ctx.fillStyle = '#eafff6'; ctx.fill();
    ctx.beginPath(); ctx.arc(X(y), Y(h), 10, 0, Math.PI * 2); ctx.strokeStyle = 'rgba(0,229,160,.5)'; ctx.stroke();
  }
  [sel, yrs, cnt].forEach((el) => el.addEventListener('input', drawTwin));
  drawTwin();
  window.drawTwin = drawTwin;
}


// S.A.P. explorer: the calibrated reference curves, one year at a time
const sapYear = $('#sap-year');
function drawSap() {
  const cv = $('#sap-chart'); if (!cv) return;
  const y = +sapYear.value, g = cv.getContext('2d'), W = cv.width, H = cv.height;
  const L = 64, R = 24, T = 24, B = 52, X = (a) => L + (a / 15) * (W - L - R), Y = (v) => T + (1 - v / 100) * (H - T - B);
  g.clearRect(0, 0, W, H);
  g.font = '20px "Share Tech Mono", monospace'; g.lineWidth = 1;
  for (let v = 0; v <= 100; v += 20) { g.strokeStyle = 'rgba(0,229,160,.12)'; g.beginPath(); g.moveTo(L, Y(v)); g.lineTo(W - R, Y(v)); g.stroke(); g.fillStyle = '#7fa597'; g.fillText(`${v}%`, 8, Y(v) + 6); }
  for (let a = 0; a <= 15; a += 5) { g.fillStyle = '#7fa597'; g.fillText(`Y${a}`, X(a) - 14, H - 18); }
  const series = [['mangrove', '#00e5a0'], ['urban', '#5aa9ff']];
  series.forEach(([k, col]) => {
    const c = sapData[k].canopy;
    g.beginPath(); c.slice(0, y + 1).forEach((v, a) => (a ? g.lineTo(X(a), Y(v)) : g.moveTo(X(a), Y(v))));
    g.lineTo(X(y), Y(0)); g.lineTo(X(0), Y(0)); g.closePath();
    const gr = g.createLinearGradient(0, T, 0, H - B); gr.addColorStop(0, col + '55'); gr.addColorStop(1, col + '00'); g.fillStyle = gr; g.fill();
    g.beginPath(); c.forEach((v, a) => (a ? g.lineTo(X(a), Y(v)) : g.moveTo(X(a), Y(v)))); g.strokeStyle = col + '44'; g.lineWidth = 2; g.stroke();
    g.beginPath(); c.slice(0, y + 1).forEach((v, a) => (a ? g.lineTo(X(a), Y(v)) : g.moveTo(X(a), Y(v)))); g.strokeStyle = col; g.lineWidth = 4; g.stroke();
    g.beginPath(); g.arc(X(y), Y(c[y]), 8, 0, Math.PI * 2); g.fillStyle = '#eafff6'; g.fill();
    g.beginPath(); g.arc(X(y), Y(c[y]), 15, 0, Math.PI * 2); g.strokeStyle = col; g.lineWidth = 2; g.stroke();
  });
  $('#sap-year-out').textContent = y;
  $('#sap-mg-c').textContent = `${sapData.mangrove.canopy[y].toFixed(1)}% canopy`; $('#sap-mg-t').textContent = `${sapData.mangrove.co2e[y].toFixed(0)} t CO₂e`;
  $('#sap-ur-c').textContent = `${sapData.urban.canopy[y].toFixed(1)}% canopy`; $('#sap-ur-t').textContent = `${sapData.urban.co2e[y].toFixed(0)} t CO₂e`;
}
let sapTimer = 0;
sapYear.addEventListener('input', () => { clearInterval(sapTimer); drawSap(); });
$('#sap-play').addEventListener('click', () => {
  clearInterval(sapTimer); sapYear.value = 0; drawSap();
  sapTimer = setInterval(() => { if (+sapYear.value >= 15) return clearInterval(sapTimer); sapYear.value = +sapYear.value + 1; drawSap(); }, 420);
});

// ═════════════ pages: one route per area, a cinematic header on each ═════════════
$('#home-ov-body').innerHTML = overviewHTML(projects);
const SC_PORTED = [
  ['3D world', 'The hologram core, glowing water channels, a low-poly forest with tree markers, carbon and biosphere hologram panels, the rover and robots, a year timeline and the four toggles.'],
  ['Sim', 'The growth simulator: species, stand size, year slider, live carbon and canopy numbers, comparisons and the atlas of real places.'],
  ['Play', 'The Grove garden game, embedded.'],
  ['Live', 'Real weather, air quality and green space for any place, from Open-Meteo and OpenStreetMap.'],
  ['Status', 'Mission control: what runs on one laptop, the NVIDIA verdict table and honest limits.'],
  ['Maps', 'The diagrams: agent council, growth model and NVIDIA admission map.'],
  ['Settings', 'Which brain answers, local first, and which switches are on.'],
];
const PAGES = [
  ...categories.map((c) => ({ id: c.id, view: 'cat', hash: `#/c/${c.id}`, label: c.label, blurb: c.blurb, stage: c.id, count: projects.filter((p) => p.category === c.id).length })),
  { id: 'asimov-1', view: 'asimov', hash: '#/asimov-1', label: 'Asimov-1', blurb: 'Take the open humanoid apart in 3D, plan its print plates and read its safety policies.', stage: 'asimov' },
  { id: 'workbench', view: 'workbench', hash: '#/workbench', label: 'Workbench', blurb: 'Our own tools, running live on open robot models: a reach checker and a gait lab.', stage: 'workbench' },
  { id: 'sap-center', view: 'sapcenter', hash: '#/sap-center', label: 'S.A.P. Center', blurb: 'The full 3D canopy twin: forest, simulator, live weather, status and maps.', stage: 'sapcenter' },
  { id: 'catalog', view: 'catalog', hash: '#/catalog', label: 'Catalog', blurb: 'Open-source robotics projects we can build on, each with its license.', stage: 'catalog' },
  { id: 'repo-map', view: 'repo-map', hash: '#/repo-map', label: 'Repo map', blurb: 'Every folder you can open and run, with an honest status.', stage: 'repomap' },
  { id: 'roadmap', view: 'roadmap', hash: '#/roadmap', label: 'Roadmap', blurb: 'Done means merged. No dates until we can keep them.', stage: 'roadmap' },
];
const pageById = Object.fromEntries(PAGES.map((p) => [p.id, p]));
const numOf = (p) => String(PAGES.indexOf(p) + 1).padStart(2, '0');

// area rail on every page + next-page card + full-screen menu
const railHTML = (cur) => PAGES.map((p) => `<a href="${p.hash}" data-page="${p.id}" ${p.id === cur ? 'aria-current="page"' : ''}>${esc(p.label)}</a>`).join('');
const nextHTML = (cur) => { const p = PAGES[(PAGES.indexOf(pageById[cur]) + 1) % PAGES.length]; return `<a href="${p.hash}"><span>Next page · ${numOf(p)}</span><b>${esc(p.label)}</b><i>→</i></a>`; };
const menuGrid = $('#menu-grid');
menuGrid.innerHTML = PAGES.map((p) => `
  <a class="menu-item" href="${p.hash}" data-page="${p.id}">
    <span class="mi-n">${numOf(p)}</span>
    <b>${esc(p.label)}</b>
    <p>${esc(p.blurb)}</p>
    ${p.count != null ? `<small>${p.count} ${p.count === 1 ? 'project' : 'projects'}</small>` : ''}
  </a>`).join('');
const menu = $('#menu');
const openMenu = () => { menu.hidden = false; document.body.classList.add('menu-open'); if (!reduce) gsap.fromTo('.menu-item', { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, stagger: 0.03, ease: 'power3.out' }); $('.menu-close').focus(); };
const closeMenu = () => { menu.hidden = true; document.body.classList.remove('menu-open'); };
$('#menu-open').addEventListener('click', openMenu);
document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-action]');
  if (a?.dataset.action === 'menu') openMenu();
  if (a?.dataset.action === 'menu-close') closeMenu();
  if (e.target.closest('.menu-item') || e.target.closest('.brand')) closeMenu();
});
addEventListener('keydown', (e) => { if (e.key === 'Escape' && !menu.hidden) closeMenu(); });

const bar = $('#topbar');
ScrollTrigger.create({ start: 60, onUpdate: (s) => bar.classList.toggle('solid', s.scroll() > 60) });

// the home triggers (pinned chapters, counters, parallax) sleep while another page is open
const homeST = ScrollTrigger.getAll().filter((s) => s.vars.start !== 60);
const views = Object.fromEntries([...document.querySelectorAll('.view')].map((v) => [v.dataset.view, v]));
const wipe = $('#wipe');
let stage = null, curView = null, curPage = null, timelineST = null, lastY = 0;

const assetPill = () => `<a class="shui-badge asset-pill" href="${assetUrl('NOTICE.txt')}" target="_blank" rel="noopener" title="The 3D robot models in this scene are third-party assets under their own licences.">3D robot models: third-party assets · licences ↗</a>`;
function statusBadges(list) {
  const tally = {};
  list.forEach((p) => { tally[p.status] = (tally[p.status] || 0) + 1; });
  return Object.entries(tally).map(([k, n]) => `<span class="shui-badge">${n} ${esc(k.replace(/-/g, ' '))}</span>`).join('');
}

async function mountPageStage(view, id) {
  stage?.dispose?.(); stage = null;
  const old = $('.stage-canvas', view);
  if (!old) return;
  const fresh = old.cloneNode(false);
  old.replaceWith(fresh); // a lost WebGL context cannot be reused
  try {
    const { mountStage } = await import('./stage.js');
    if (curView !== view.dataset.view) return;
    stage = await mountStage(fresh, id);
  } catch (err) {
    console.warn('stage unavailable', err);
    view.classList.add('no-webgl');
  }
}

function fillPage(page) {
  const view = views[page.view];
  view.querySelectorAll('.areanav').forEach((n) => (n.innerHTML = railHTML(page.id)));
  const nx = view.querySelector('.pnext'); if (nx) nx.innerHTML = nextHTML(page.id);
  if (page.view === 'cat') {
    const list = projects.filter((p) => p.category === page.id);
    $('#ph-eyebrow').textContent = `Area ${numOf(page)} of ${String(categories.length).padStart(2, '0')}`;
    $('#ph-title').textContent = page.label;
    $('#ph-blurb').textContent = page.blurb;
    $('#ph-meta').innerHTML = `<span class="shui-badge">${list.length} ${list.length === 1 ? 'project' : 'projects'}</span>${statusBadges(list)}${assetPill()}`;
    // our own work first, then our work on outside assets, then the outside projects
    $('#project-grid').innerHTML = Object.entries(origins).map(([k, o]) => {
      const part = list.filter((p) => (p.origin || 'third') === k);
      return part.length ? `<section class="origin-group ${o.tone}"><header><span class="origin-badge ${o.tone}">${esc(o.short)}</span><h3>${esc(o.group)}</h3><p>${esc(o.note)}</p></header><div class="project-grid">${part.map(cardHTML).join('')}</div></section>` : '';
    }).join('');
    document.querySelectorAll('.panel').forEach((p) => (p.hidden = p.dataset.cat !== page.id));
    $('#cat-overview').innerHTML = overviewHTML(list, page.id);
    if (page.id === 'forest') window.drawTwin?.();
    // the S.A.P. showcase leads its page; every other page shows its project grid first
    const grid = $('#project-grid'), panels = $('#panels');
    if (page.id === 'sap') { grid.before(panels); drawSap(); } else grid.after(panels);
  }
  if (page.view === 'asimov') import('./asimov.js').then((m) => m.initAsimovPage());
  if (page.view === 'workbench') import('./workbench.js').then((m) => m.initWorkbench());
  if (page.view === 'sapcenter') {
    const f = $('#sc-iframe'); if (!f.getAttribute('src')) { f.src = assetUrl('sap-center/index.html'); f.addEventListener('load', () => ($('#sc-load').hidden = true), { once: true }); }
    $('#sc-list').innerHTML = SC_PORTED.map(([t, d]) => `<li><b>${esc(t)}</b><span>${esc(d)}</span></li>`).join('');
  }
  if (page.view !== 'cat') { const m = view.querySelector('.phead-meta'); if (m && !m.children.length) m.innerHTML = assetPill(); }
  view.querySelector('.phead').dataset.stage = page.stage;
}

function enterAnimation(view) {
  if (reduce) return;
  gsap.from(view.querySelectorAll('.phead-copy > *'), { y: 26, opacity: 0, duration: 0.8, stagger: 0.09, ease: 'expo.out', delay: 0.1 });
  gsap.from(view.querySelectorAll('.areanav a'), { y: 10, opacity: 0, duration: 0.4, stagger: 0.02, ease: 'power2.out', delay: 0.3 });
  const items = [...view.querySelectorAll('.pcard, .module, .tl, .tool')].slice(0, 36);
  gsap.from(items, { y: 22, opacity: 0, duration: 0.5, stagger: 0.03, ease: 'power2.out', delay: 0.35, clearProps: 'all' });
}

function setActiveNav(id) {
  document.querySelectorAll('.navrail a').forEach((a) => a.classList.toggle('on', a.dataset.route === id));
}

function showHome() {
  document.title = 'Asimov — the open robotics hub · S.A.P.';
  setActiveNav(null);
  homeST.forEach((s) => s.enable(false));
  ScrollTrigger.refresh();
  hero?.resume?.();
}

function swap(next, page) {
  const leavingHome = curView === 'home' || curView === null;
  Object.entries(views).forEach(([k, v]) => { v.hidden = k !== next; });
  if (leavingHome && next !== 'home') { homeST.forEach((s) => s.disable(false)); hero?.pause?.(); }
  curView = next; curPage = page?.id || null;
  scrollTo({ top: 0, behavior: 'instant' });
  if (next === 'home') {
    stage?.dispose?.(); stage = null;
    showHome();
  } else {
    fillPage(page);
    document.title = `${page.label} · Asimov hub`;
    setActiveNav(page.id);
    mountPageStage(views[next], page.stage);
    if (page.view === 'roadmap') {
      timelineST?.kill();
      if (!reduce) timelineST = ScrollTrigger.create({ trigger: '.timeline', start: 'top 70%', end: 'bottom 60%', scrub: true, onUpdate: (s) => $('.timeline').style.setProperty('--fill', `${s.progress * 100}%`) });
    }
    ScrollTrigger.refresh();
    enterAnimation(views[next]);
  }
}

let navSeq = 0;
async function transition(next, page) {
  if (!curView || reduce) { swap(next, page); return; }
  const my = ++navSeq;
  // Web Animations run on the compositor, so the wipe stays smooth while WebGL warms up
  wipe.style.pointerEvents = 'all';
  await wipe.animate([{ transform: 'translateY(100%)' }, { transform: 'translateY(0)' }], { duration: 360, easing: 'cubic-bezier(.65,0,.35,1)', fill: 'forwards' }).finished;
  if (my === navSeq) swap(next, page);
  await wipe.animate([{ transform: 'translateY(0)' }, { transform: 'translateY(-100%)' }], { duration: 480, delay: 60, easing: 'cubic-bezier(.65,0,.35,1)', fill: 'forwards' }).finished;
  if (my === navSeq) wipe.style.pointerEvents = 'none';
}

const detail = $('#detail'), detailInner = $('#detail-inner');
let openProject = null;
function parse() {
  let h = decodeURIComponent(location.hash || '');
  // older links
  const tab = h.match(/^#tab=(.+)$/); if (tab) h = tab[1] === 'all' ? '#/' : `#/c/${tab[1]}`;
  if (h === '#catalog') h = '#/catalog'; if (h === '#repomap') h = '#/repo-map'; if (h === '#roadmap') h = '#/roadmap';
  if (h === '' || h === '#' || h === '#top' || h === '#/') return { view: 'home' };
  const p = h.match(/^#\/p\/(.+)$/); const proj = p && getProject(p[1]);
  if (proj) return { project: proj, page: pageById[proj.category] };
  const c = h.match(/^#\/c\/(.+)$/);
  if (c && pageById[c[1]]?.view === 'cat') return { page: pageById[c[1]] };
  if (h === '#/teardown') h = '#/asimov-1';
  const flat = h.match(/^#\/(catalog|repo-map|roadmap|asimov-1|workbench|sap-center)$/);
  if (flat) return { page: pageById[flat[1]] };
  return { view: 'home' };
}

function route() {
  const r = parse();
  closeMenu();
  const wantView = r.page ? r.page.view : 'home';
  const same = wantView === curView && (wantView === 'home' || r.page.id === curPage);
  if (!same) {
    if (r.project) swap(wantView, r.page); // deep link: no wipe under the dialog
    else transition(wantView, r.page);
  }
  if (r.project) {
    if (detail.hidden) lastY = scrollY;
    detailInner.innerHTML = detailHTML(r.project);
    detail.hidden = false; detail.scrollTop = 0;
    document.body.classList.add('detail-open');
    document.title = `${r.project.title} · Asimov hub`;
    openProject = r.project;
    return;
  }
  if (!detail.hidden) {
    detail.hidden = true; document.body.classList.remove('detail-open');
    if (same) scrollTo({ top: lastY, behavior: 'instant' });
  }
  openProject = null;
}
detail.addEventListener('click', (e) => {
  if (e.target.closest('[data-close]') || e.target === detail) location.hash = openProject ? pageById[openProject.category].hash : '#/';
});
addEventListener('keydown', (e) => { if (e.key === 'Escape' && !detail.hidden) $('[data-close]', detail)?.click(); });
addEventListener('hashchange', route);
route();
