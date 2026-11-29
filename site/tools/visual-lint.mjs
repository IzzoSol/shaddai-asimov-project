// Runs the SHADDAI design-studio visual linter (tools/dash-visual-lint.js from
// IzzoSol/shaddai-design-studio, vendored here unchanged) against the built hub site.
//
//   npm run build && npx vite preview --port 4173 &
//   node tools/visual-lint.mjs --url http://localhost:4173/ [--mobile] [--chrome /path/to/chrome]
//
// The linter reads only the page contract (window.SHADDAI: ready, views, showView). The site
// itself is not a dashboard, so this runner supplies the contract in the headless page only:
// it wraps each section in a `<name>View` element and maps showView to the site's real
// navigation (tabs, the project page route). Nothing in the shipped site changes.
// Exit codes follow the design studio: 0 clean · 1 findings · 2 could not check.
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i > -1 ? process.argv[i + 1] : d; };
const url = arg('url', 'http://localhost:4173/');
const mobile = process.argv.includes('--mobile');
let chromium;
try { ({ chromium } = await import('playwright')); } catch { console.error('could not check: playwright is not installed'); process.exit(2); }

const browser = await chromium.launch({ executablePath: arg('chrome'), args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const ctx = await browser.newContext(mobile ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true } : { viewport: { width: 1440, height: 900 } });
const page = await ctx.newPage();
const pageErrors = [];
page.on('pageerror', (e) => pageErrors.push(e.message));
await page.goto(url, { waitUntil: 'networkidle' });
await page.evaluate(async () => {
  await document.fonts.ready;
  const wrap = (host, id) => { const w = document.createElement('div'); w.id = id; w.className = 'view'; while (host.firstChild) w.appendChild(host.firstChild); host.appendChild(w); return w; };
  const tabs = [...document.querySelectorAll('#proj-tabs [data-tab]')].map((b) => b.dataset.tab);
  wrap(document.getElementById('hero'), 'heroView');
  wrap(document.getElementById('chapters'), 'chaptersView');
  let inner = document.getElementById('projects');
  tabs.forEach((t) => { inner = wrap(inner, `tab-${t}View`); });
  ['catalog', 'repomap', 'roadmap'].forEach((s) => wrap(document.getElementById(s), `${s}View`));
  wrap(document.getElementById('detail'), 'detailView');
  const settle = () => new Promise((r) => setTimeout(r, 500));
  window.SHADDAI = {
    ready: true,
    views: ['hero', 'chapters', ...tabs.map((t) => `tab-${t}`), 'catalog', 'repomap', 'roadmap', 'detail'],
    async showView(name) {
      if (location.hash.startsWith('#/p/')) { location.hash = '#tab=all'; await settle(); }
      if (name.startsWith('tab-')) { document.querySelector(`#proj-tabs [data-tab="${name.slice(4)}"]`).click(); document.getElementById('projects').scrollIntoView(); }
      else if (name === 'detail') { location.hash = '#/p/asimov1-parts'; }
      else document.getElementById(name).scrollIntoView();
      await settle();
      document.querySelectorAll('.reveal').forEach((e) => { e.style.opacity = 1; e.style.transform = 'none'; });
      return { activated: name };
    },
  };
});
await page.evaluate(await readFile(join(HERE, 'dash-visual-lint.js'), 'utf8'));
const report = await page.evaluate(() => window.__dashLint(null, { settleMs: 900 }));
if (pageErrors.length) { report.pageErrors = pageErrors.slice(0, 5); report.findings += 1; }
console.log(JSON.stringify(report, null, 2));
await browser.close();
process.exit(report.contract.ok ? (report.findings ? 1 : 0) : 2);
