// Runs the SHADDAI design-studio visual linter (tools/dash-visual-lint.js from
// IzzoSol/shaddai-design-studio, vendored here unchanged) against the built hub site.
//
//   npm run build && npx vite preview --port 4173 &
//   node tools/visual-lint.mjs --url http://localhost:4173/ [--mobile] [--chrome /path/to/chrome]
//
// The linter reads only the page contract (window.SHADDAI: ready, views, showView). The site
// itself is not a dashboard, so this runner supplies the contract in the headless page only:
// it maps each `<name>View` to the real routed page container and showView to the site's
// hash routes. Nothing in the shipped site changes.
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
  const cats = ['humanoids', 'quadrupeds', 'arms', 'sim', 'nvidia', 'cad', 'health', 'forest', 'sap'];
  const routes = { home: ['#/', 'view-home'], catalog: ['#/catalog', 'view-catalog'], repomap: ['#/repo-map', 'view-repo-map'], roadmap: ['#/roadmap', 'view-roadmap'], workbench: ['#/workbench', 'view-workbench'], asimov: ['#/asimov-1', 'view-asimov'], sapcenter: ['#/sap-center', 'view-sapcenter'], detail: ['#/p/asimov1-parts', 'detail'] };
  cats.forEach((c) => { routes[`c-${c}`] = [`#/c/${c}`, 'view-cat']; });
  // The linter looks views up as <name>View; point those at the real routed containers.
  const orig = document.getElementById.bind(document);
  document.getElementById = (id) => (id.endsWith('View') && routes[id.slice(0, -4)] ? orig(routes[id.slice(0, -4)][1]) : orig(id));
  const settle = (ms = 1400) => new Promise((r) => setTimeout(r, ms));
  window.SHADDAI = {
    ready: true,
    views: Object.keys(routes),
    async showView(name) {
      location.hash = routes[name][0];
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
