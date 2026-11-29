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
// real-model renders (see tools/thumbs.html) stand in when a project has no picture of its own
export const thumbFor = (p) => {
  const n = [...String(p.id)].reduce((a, c) => a + c.charCodeAt(0), 0);
  return assetUrl(`media/cat-${p.category}-${n % 2 ? 'a' : 'b'}.jpg`);
};
export const origins = data.origins;
export const originOf = (p) => origins[p.origin] || origins.third;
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
export const stages = data.stages;
export const stageOf = (p) => st(p.status).stage || 'planned';
const stageBadge = (p) => `<span class="stage-badge ${stageOf(p)}">${esc(stages[stageOf(p)].label)}</span>`;
const pairedOf = (p) => (p.pairedTool ? projects.find((x) => x.id === p.pairedTool) : null);

// What's built / what we're building / what's next, for a list of projects (one area or all)
export function overviewHTML(list, cat) {
  const prog = (data.progress || []).filter((x) => !cat || x.category === cat);
  const col = (key, items, extra = []) => `<div class="ov-col ${key}"><h4><span class="stage-badge ${key}">${esc(stages[key].label)}</span><b>${items.length + extra.length}</b></h4><p class="ov-sub">${esc({ built: "What's built", building: "What I'm building", planned: "What's next" }[key])}</p><ul>${
    extra.map((x) => `<li><a href="#/c/${esc(x.category)}"><b>${esc(x.title)}</b><span>${esc(x.note)}</span></a></li>`).join('')}${
    items.slice(0, 7).map((x) => `<li><a href="#/p/${esc(x.id)}"><b>${esc(x.title)}</b><span>${esc(x.tagline || x.summary)}</span></a></li>`).join('')}${items.length > 7 ? `<li class="more-li">+ ${items.length - 7} more below</li>` : ''}</ul></div>`;
  const by = (k) => list.filter((x) => stageOf(x) === k);
  return `<div class="overview">${col('built', by('built'))}${col('building', by('building'), prog.filter((x) => x.stage === 'building'))}${col('planned', by('planned'))}</div>`;
}
export const categories = data.categories;
export const getProject = (id) => projects.find((p) => p.id === id);

function media(p) {
  return p.image
    ? `<img src="${esc(assetUrl(p.image))}" alt="${esc(p.alt || p.title)}" loading="lazy" />`
    : `<img class="thumb" src="${esc(thumbFor(p))}" alt="" loading="lazy" />`;
}

export function cardHTML(p) {
  const s = st(p.status);
  return `
  <article class="pcard" data-id="${esc(p.id)}">
    <a class="pcard-link" href="#/p/${esc(p.id)}" aria-label="${esc(p.title)} details">
      <div class="pcard-media">${media(p)}<span class="pcat">${esc(byCat[p.category]?.label || p.category)}</span><span class="porigin ${originOf(p).tone}">${esc(originOf(p).short)}</span></div>
      <div class="pcard-body">
        <div class="pcard-top">${stageBadge(p)}<span class="shui-badge ${s.tone}">${esc(s.label)}</span>${p.copyleft ? '<span class="shui-badge warn">copyleft</span>' : ''}</div>
        <h4>${esc(p.title)}</h4>
        <p>${esc(p.tagline || p.summary)}</p>
        ${pairedOf(p) ? `<p class="paired"><span class="origin-badge own">Our tool</span> ${esc(pairedOf(p).title)}</p>` : ''}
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
    <button class="detail-close shui-btn ghost sm" type="button" data-close>← Back</button>
    <div class="detail-grid">
      <div class="detail-media">
        <div class="detail-frame">${media(p)}</div>
        ${p.run ? `<pre class="term"><code>${esc(p.run)}</code></pre>` : ''}
      </div>
      <div class="detail-copy">
        <p class="eyebrow">${esc(cat?.label || p.category)}</p>
        <h2 id="detail-title">${esc(p.title)}</h2>
        <div class="pcard-top">${stageBadge(p)}<span class="origin-badge ${originOf(p).tone}" title="${esc(originOf(p).note)}">${esc(originOf(p).label)}</span><span class="shui-badge ${s.tone}">${esc(s.label)}</span>${p.copyleft ? '<span class="shui-badge warn">copyleft</span>' : ''}${(p.tags || []).map((t) => `<span class="shui-badge">${esc(t)}</span>`).join('')}</div>
        <p class="lede">${esc(p.tagline || p.summary)}</p>
        ${p.tagline ? `<p>${esc(p.summary)}</p>` : ''}
        ${p.open ? `<p><a class="shui-btn" href="${esc(p.open)}">Open it →</a></p>` : ''}
        ${pairedOf(p) ? `<p class="usecase"><b>Our own tool for this robot.</b> <a href="#/p/${esc(pairedOf(p).id)}">${esc(pairedOf(p).title)}</a>: ${esc(pairedOf(p).tagline)} <a class="shui-btn soft sm" href="${esc(pairedOf(p).open)}">Open the tool →</a></p>` : ''}
        ${p.use ? `<p class="usecase"><b>What Asimov can use it for.</b> ${esc(p.use)}</p>` : ''}
        ${p.real?.length ? `<h4>What works</h4>${list(p.real)}` : ''}
        ${p.contents?.length ? `<h4>In the folder</h4><div class="bom-scroll"><table class="shui-table contents-table"><thead><tr><th>Path</th><th>What it is</th><th>Status</th></tr></thead><tbody>${p.contents.map((c) => `<tr><td><code>${esc(c.path)}</code></td><td>${esc(c.what)}</td><td>${esc(c.status)}</td></tr>`).join('')}</tbody></table></div>` : ''}
        ${p.policies?.length ? `<h4>The 7+1 field policies</h4><p class="note">A small policy framework proposed for Asimov-1, in response to Menlo's public ask for community policies. These are our work, not Menlo products.</p><ul class="policy-list">${p.policies.map((x) => `<li><div><b>${esc(x.name)}</b> <span class="shui-badge">${esc(x.status)}</span></div><p>${esc(x.summary)}</p></li>`).join('')}</ul>` : ''}
        ${p.limits?.length ? `<h4>Honest limits</h4>${list(p.limits)}` : ''}
        <dl class="facts-dl">
          <div><dt>Origin</dt><dd>${esc(originOf(p).label)}. ${esc(originOf(p).note)}</dd></div>
          ${p.license ? `<div><dt>License</dt><dd class="${p.copyleft ? 'cl' : ''}">${esc(p.license)}</dd></div>` : ''}
          ${p.path ? `<div><dt>In the repo</dt><dd><code>${esc(p.path)}</code></dd></div>` : ''}
        </dl>
        ${links.length ? `<div class="detail-links">${links.map((l) => `<a class="shui-btn soft sm" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)} ↗</a>`).join('')}</div>` : ''}
      </div>
    </div>
    ${related.length ? `<h4 class="rel-h">More in ${esc(cat?.label)}</h4><div class="project-grid rel">${related.map(cardHTML).join('')}</div>` : ''}`;
}
