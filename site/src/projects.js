import data from './data/projects.json';
import { tools } from './data/catalog.js';

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
export const assetUrl = (p) => {
  if (!p) return p;
  if (/^https?:/i.test(p)) return p;
  return `${import.meta.env.BASE_URL}${String(p).replace(/^\//, '')}`;
};
const byCat = Object.fromEntries(data.categories.map((c) => [c.id, c]));
const catalog = Object.fromEntries(tools.map((t) => [t.name, t]));
const ICON = {
  humanoids: '<rect x="30" y="22" width="40" height="56" rx="8"/><rect x="42" y="34" width="16" height="10" rx="2"/><path d="M38 62h24"/>',
  quadrupeds: '<rect x="22" y="38" width="56" height="24" rx="6"/><rect x="20" y="62" width="10" height="18" rx="2"/><rect x="36" y="62" width="10" height="18" rx="2"/><rect x="54" y="62" width="10" height="18" rx="2"/><rect x="70" y="62" width="10" height="18" rx="2"/>',
  arms: '<rect x="18" y="70" width="36" height="14" rx="3"/><rect x="44" y="28" width="14" height="48" rx="3"/><rect x="56" y="22" width="28" height="12" rx="3"/>',
  sim: '<path d="M14 70 50 86l36-16-36-16z"/><path d="M14 54 50 70l36-16M50 22l36 16-36 16-36-16z"/>',
  nvidia: '<rect x="26" y="26" width="48" height="48" rx="6"/><path d="M38 26V14M50 26V14M62 26V14M38 86V74M50 86V74M62 86V74M26 38H14M26 50H14M26 62H14M86 38H74M86 50H74M86 62H74"/><rect x="40" y="40" width="20" height="20"/>',
  cad: '<path d="M50 14 22 30v36l28 16 28-16V30z"/><path d="M22 30l28 16 28-16M50 46v36"/>',
  health: '<path d="M30 14c14 6 22 20 20 38s-2 28 6 34M30 14v10"/><circle cx="56" cy="86" r="5"/><path d="M62 60h18"/>',
  sap: '<rect x="18" y="18" width="64" height="64" rx="8" stroke-dasharray="6 6"/><path d="M50 38v24M38 50h24"/>',
  forest: '<path d="M50 14 30 46h12L26 72h48L58 46h12z"/><path d="M50 72v16"/>',
};
export const icon = (cat) => `<svg class="pic" viewBox="0 0 100 100" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">${ICON[cat] || ''}</svg>`;
const st = (k) => data.statuses[k] || { label: k, tone: '' };

export function resolve(p) {
  const c = p.catalog ? catalog[p.catalog] : null;
  return {
    ...p,
    license: p.license || c?.license || '',
    copyleft: p.copyleft ?? c?.copyleft ?? false,
    use: c?.use || '',
    upstream: c?.url || '',
  };
}

export const projects = data.projects.map(resolve);
export const categories = data.categories;
export const getProject = (id) => projects.find((p) => p.id === id);

function media(p) {
  return p.image
    ? `<img src="${esc(assetUrl(p.image))}" alt="${esc(p.alt || p.title)}" loading="lazy" />`
    : `<div class="ph">${icon(p.category)}</div>`;
}

export function cardHTML(p) {
  const s = st(p.status);
  return `
  <article class="pcard" data-id="${esc(p.id)}">
    <a class="pcard-link" href="#/p/${esc(p.id)}" aria-label="${esc(p.title)} details">
      <div class="pcard-media">${media(p)}<span class="pcat">${esc(byCat[p.category]?.label || p.category)}</span></div>
      <div class="pcard-body">
        <div class="pcard-top"><span class="shui-badge ${s.tone}">${esc(s.label)}</span>${p.copyleft ? '<span class="shui-badge warn">copyleft</span>' : ''}</div>
        <h4>${esc(p.title)}</h4>
        <p>${esc(p.summary)}</p>
        <div class="pcard-foot"><span class="lic ${p.copyleft ? 'cl' : ''}">${esc((p.license || '').split('. ')[0] || 'See details')}</span><span class="more">Details →</span></div>
      </div>
    </a>
  </article>`;
}

export function addCardHTML() {
  return `<article class="pcard add"><div class="pcard-body"><div class="pcard-top"><span class="shui-badge">Next</span></div><h4>Your next project</h4><p>Add an entry to <code>site/src/data/projects.json</code> and it shows up here with its own page. No other code to change.</p></div></article>`;
}

export function detailHTML(p) {
  const s = st(p.status);
  const cat = byCat[p.category];
  const list = (a) => (a?.length ? `<ul>${a.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : '');
  const links = [...(p.links || [])];
  if (p.upstream && !links.some((l) => l.url === p.upstream)) links.unshift({ label: `Upstream: ${p.catalog}`, url: p.upstream });
  const related = projects.filter((x) => x.category === p.category && x.id !== p.id).slice(0, 3);
  return `
    <button class="detail-close shui-btn ghost sm" type="button" data-close>← Back to projects</button>
    <div class="detail-grid">
      <div class="detail-media">
        <div class="detail-frame">${media(p)}</div>
        ${p.credit ? `<p class="credit">Credit: ${esc(p.credit)}</p>` : ''}
        ${p.run ? `<pre class="term"><code>${esc(p.run)}</code></pre>` : ''}
      </div>
      <div class="detail-copy">
        <p class="eyebrow">${esc(cat?.label || p.category)}</p>
        <h2 id="detail-title">${esc(p.title)}</h2>
        <div class="pcard-top"><span class="shui-badge ${s.tone}">${esc(s.label)}</span>${p.copyleft ? '<span class="shui-badge warn">copyleft</span>' : ''}${(p.tags || []).map((t) => `<span class="shui-badge">${esc(t)}</span>`).join('')}</div>
        <p class="lede">${esc(p.summary)}</p>
        ${p.use ? `<p class="usecase"><b>What Asimov can use it for.</b> ${esc(p.use)}</p>` : ''}
        ${p.real?.length ? `<h4>What works</h4>${list(p.real)}` : ''}
        ${p.contents?.length ? `<h4>In the folder</h4><div class="bom-scroll"><table class="shui-table contents-table"><thead><tr><th>Path</th><th>What it is</th><th>Status</th></tr></thead><tbody>${p.contents.map((c) => `<tr><td><code>${esc(c.path)}</code></td><td>${esc(c.what)}</td><td>${esc(c.status)}</td></tr>`).join('')}</tbody></table></div>` : ''}
        ${p.policies?.length ? `<h4>The 7+1 field policies</h4><p class="note">A small policy framework proposed for Asimov-1, in response to Menlo's public ask for community policies. These are our work, not Menlo products.</p><ul class="policy-list">${p.policies.map((x) => `<li><div><b>${esc(x.name)}</b> <span class="shui-badge">${esc(x.status)}</span></div><p>${esc(x.summary)}</p></li>`).join('')}</ul>` : ''}
        ${p.limits?.length ? `<h4>Honest limits</h4>${list(p.limits)}` : ''}
        <dl class="facts-dl">
          ${p.license ? `<div><dt>License</dt><dd class="${p.copyleft ? 'cl' : ''}">${esc(p.license)}</dd></div>` : ''}
          ${p.path ? `<div><dt>In the repo</dt><dd><code>${esc(p.path)}</code></dd></div>` : ''}
        </dl>
        ${links.length ? `<div class="detail-links">${links.map((l) => `<a class="shui-btn soft sm" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)} ↗</a>`).join('')}</div>` : ''}
      </div>
    </div>
    ${related.length ? `<h4 class="rel-h">More in ${esc(cat?.label)}</h4><div class="project-grid rel">${related.map(cardHTML).join('')}</div>` : ''}`;
}
