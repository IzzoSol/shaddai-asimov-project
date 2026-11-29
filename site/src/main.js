import './styles/sh-ui.css';
import './styles/site.css';
import { gsap } from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import { modules, roadmap } from './data/modules.js';
import { tools } from './data/catalog.js';
import { projects, categories, cardHTML, addCardHTML, detailHTML, getProject, icon, assetUrl } from './projects.js';
import { shouldPlayIntro, playIntro } from './intro.js';
import { SPECIES, height, crown, carbonT } from './data/species.js';

gsap.registerPlugin(ScrollTrigger);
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
    labels: categories.filter((c) => c.id !== 'sap').map((c) => c.label),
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
  const img = list.find((p) => p.image);
  return `
  <article class="chap" data-cat="${c.id}">
    <div class="chap-media">${img ? `<img src="${esc(assetUrl(img.image))}" alt="" loading="lazy" />` : `<div class="ph">${icon(c.id)}</div>`}</div>
    <div class="chap-body">
      <span class="chap-n">${String(i + 1).padStart(2, '0')}</span>
      <h3>${esc(c.label)}</h3>
      <p>${esc(c.blurb)}</p>
      <footer><span class="shui-badge">${list.length} ${list.length === 1 ? 'project' : 'projects'}</span><a class="shui-btn soft sm" href="#projects" data-tab-link="${c.id}">Open ${esc(c.label)} →</a></footer>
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

// ── topbar ──
const bar = $('#topbar');
ScrollTrigger.create({ start: 60, onUpdate: (s) => bar.classList.toggle('solid', s.scroll() > 60) });
const navLinks = [...document.querySelectorAll('.navrail a')];
navLinks.forEach((a) => {
  const sec = $(a.getAttribute('href'));
  if (!sec) return;
  ScrollTrigger.create({ trigger: sec, start: 'top 45%', end: 'bottom 45%', onToggle: (s) => s.isActive && navLinks.forEach((l) => l.classList.toggle('on', l === a)) });
});

// ── repo map ──
$('#module-grid').innerHTML = modules.map((m, i) => `
  <article class="module reveal" data-tone="${m.tone}">
    <div class="module-glow" aria-hidden="true"></div>
    <header><span class="mn">${String(i + 1).padStart(2, '0')}</span><span class="shui-badge ${m.tone}">${esc(m.status)}</span></header>
    <h3>${esc(m.title)}</h3>
    <p>${esc(m.blurb)}</p>
    <code>${esc(m.path)}</code>
    <footer>
      ${m.tab ? `<a class="shui-btn soft sm" href="#projects" data-tab-link="${m.tab}">Open tab</a>` : m.href?.startsWith('#') ? `<a class="shui-btn soft sm" href="${m.href}">Open section</a>` : ''}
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
  gsap.fromTo('.timeline', { '--fill': '0%' }, { '--fill': '100%', ease: 'none', scrollTrigger: { trigger: '.timeline', start: 'top 70%', end: 'bottom 60%', scrub: true } });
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

// ── projects: tabs, grid, per-project pages ──
const tabsEl = $('#proj-tabs'), gridEl = $('#project-grid'), blurbEl = $('#cat-blurb');
const TABS = [{ id: 'all', label: 'All projects', blurb: `${projects.length} projects across ${categories.length} areas. Filter with the tabs, or open a card for its page.` }, ...categories];
let tab = 'all';
tabsEl.innerHTML = TABS.map((t) => `<button role="tab" data-tab="${t.id}" aria-selected="${t.id === 'all'}">${esc(t.label)}${t.id === 'all' ? '' : `<small>${projects.filter((p) => p.category === t.id).length}</small>`}</button>`).join('');

function setTab(id, { scroll = false } = {}) {
  if (!TABS.some((t) => t.id === id)) id = 'all';
  tab = id;
  [...tabsEl.children].forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === id)));
  const list = id === 'all' ? projects : projects.filter((p) => p.category === id);
  blurbEl.textContent = TABS.find((t) => t.id === id).blurb;
  gridEl.innerHTML = list.map(cardHTML).join('') + (id === 'all' ? addCardHTML() : '');
  document.querySelectorAll('.panel').forEach((p) => (p.hidden = p.dataset.cat !== id));
  if (id === 'humanoids') import('./bom.js').then((m) => m.initBom());
  if (id === 'forest') window.drawTwin?.();
  if (!reduce) gsap.from(gridEl.children, { y: 16, opacity: 0, duration: 0.45, stagger: 0.035, ease: 'power2.out', overwrite: true, clearProps: 'all' });
  if (scroll) $('#projects').scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' });
  ScrollTrigger.refresh();
}
tabsEl.addEventListener('click', (e) => { const b = e.target.closest('button'); if (b) { history.replaceState(null, '', `#tab=${b.dataset.tab}`); setTab(b.dataset.tab); } });
document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-tab-link]');
  if (!a) return;
  e.preventDefault();
  history.replaceState(null, '', `#tab=${a.dataset.tabLink}`);
  setTab(a.dataset.tabLink, { scroll: true });
});

const detail = $('#detail'), detailInner = $('#detail-inner');
let lastY = null, curCat = 'all';
function route() {
  const h = decodeURIComponent(location.hash);
  const m = h.match(/^#\/p\/(.+)$/);
  const p = m && getProject(m[1]);
  if (p) {
    if (detail.hidden) lastY = scrollY;
    curCat = p.category;
    detailInner.innerHTML = detailHTML(p);
    detail.hidden = false; detail.scrollTop = 0;
    document.body.classList.add('detail-open');
    document.title = `${p.title} · Asimov hub`;
  } else {
    if (!detail.hidden) {
      detail.hidden = true; document.body.classList.remove('detail-open');
      document.title = 'Asimov — the open robotics hub · S.A.P.';
      scrollTo(0, lastY);
    }
    const t = h.match(/^#tab=(.+)$/);
    if (t && t[1] !== tab) setTab(t[1]);
  }
}
detail.addEventListener('click', (e) => {
  if (e.target.closest('[data-close]') || e.target === detail) { location.hash = `#tab=${curCat}`; }
});
addEventListener('keydown', (e) => { if (e.key === 'Escape' && !detail.hidden) $('[data-close]', detail)?.click(); });
addEventListener('hashchange', route);
setTab((location.hash.match(/^#tab=(.+)$/) || [])[1] || 'all');
route();
