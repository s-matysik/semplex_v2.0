/* End-to-end test in a real browser (Chromium): the built application is served over http, the Python engine starts in Pyodide
   (WebAssembly, downloaded from the CDN), the bundled sample is imported, and the invariance ladder (MLR + FIML, grouping variable
   "plec") runs in the browser. The result is compared with the CPython reference recorded in tests/fixtures/wasm_v2.json.

   Requires:  npm install --no-save playwright && npx playwright install chromium
   Run:       python -m http.server 8080 -d dist &    node tools/e2e-browser.mjs     (APP_URL overrides the address) */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REF = JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixtures', 'wasm_v2.json'), 'utf8'));
const URL = process.env.APP_URL || 'http://127.0.0.1:8080/';
const results = [];
const check = (name, ok, detail) => { results.push({ name, ok: !!ok, detail }); console.log(`${ok ? 'OK  ' : 'FAIL'} ${name}${ok || !detail ? '' : '  - ' + String(detail).slice(0, 300)}`); };

const browser = await chromium.launch();
const context = await browser.newContext({ locale: 'pl-PL', viewport: { width: 1400, height: 900 } });
await context.addInitScript(() => { try { localStorage.setItem('sx-lang', 'pl'); } catch (e) { /* ignore */ } });
const page = await context.newPage();
const problems = [];
page.on('pageerror', (e) => problems.push('pageerror: ' + e.message));
page.on('console', (m) => { if (m.type() === 'error') problems.push('console: ' + m.text()); });

const clickText = (label) => page.evaluate((l) => {
  const all = [...document.querySelectorAll('button, [role=tab], [role=radio]')].filter((b) => !b.disabled);
  const el = all.find((b) => (b.textContent || '').trim() === l) || all.find((b) => (b.textContent || '').trim().includes(l));
  if (!el) return false;
  el.click();
  return true;
}, label);
const state = (fn) => page.evaluate(fn);

try {
  await page.goto(URL, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__semplex && document.querySelector('main'), null, { timeout: 60000 });
  check('application shell loaded', true);
  const t0 = Date.now();
  await page.waitForFunction(() => window.__semplex.getState().engine.status === 'ready', null, { timeout: 300000 });
  const versions = await state(() => window.__semplex.getState().engine.versions);
  check('engine started in the browser (Pyodide)', versions && versions.pyodide, JSON.stringify(versions));
  console.log(`     engine start ${((Date.now() - t0) / 1000).toFixed(1)} s; versions ${JSON.stringify(versions)}`);
  check('engine version is 2.x', versions && /^2\./.test(versions.semplex), versions && versions.semplex);

  await page.evaluate(() => window.__semplex.setState({ wantSample: Date.now() }));
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some((b) => (b.textContent || '').includes('Importuj')), null, { timeout: 60000 });
  await clickText('Importuj');
  await page.waitForFunction(() => window.__semplex.getState().data, null, { timeout: 120000 });
  check('sample imported', true);

  await page.evaluate(() => window.__semplex.setState({ missing: 'fiml', groups: { group: 'plec', estimator: 'MLR', partial: [] } }));
  await page.evaluate(() => window.__semplex.go('groups'));
  await page.waitForFunction(() => [...document.querySelectorAll('button')].some((b) => (b.textContent || '').includes('Uruchom drabinę inwariancji') && !b.disabled), null, { timeout: 60000 });
  const t1 = Date.now();
  await clickText('Uruchom drabinę inwariancji');
  await page.waitForFunction(() => { const g = window.__semplex.getState().results.groups; return g && g.value && g.value.finished; }, null, { timeout: 600000 });
  const secs = (Date.now() - t1) / 1000;
  const res = await state(() => JSON.parse(JSON.stringify(window.__semplex.getState().results.groups.value)));
  console.log(`     ladder (4 levels, MLR + FIML) ${secs.toFixed(1)} s in the browser`);
  check('four levels fitted and converged', res.levels.length === 4 && res.levels.every((lv) => res.fits[lv].converged), JSON.stringify(res.levels));
  check('estimator is MLR with FIML', res.estimator === 'MLR' && res.missing === 'fiml', `${res.estimator} ${res.missing}`);
  const rc = (a, b, tol) => a !== null && a !== undefined && Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));
  check('difference tests match CPython', res.steps.length === REF.inv.steps.length && res.steps.every((s, i) => rc(s.dchi2, REF.inv.steps[i].dchi2, 1e-5) && s.ddf === REF.inv.steps[i].ddf && rc(s.p, REF.inv.steps[i].p, 1e-5) && rc(s.dcfi, REF.inv.steps[i].dcfi, 1e-5)),
    res.steps.map((s) => `${s.to}:${s.dchi2}`).join(' '));
  check('latent means match CPython', res.latent_means.length === REF.inv.latent_means.length && res.latent_means.every((r, i) => rc(r.est, REF.inv.latent_means[i].est, 1e-5)));
  const body = await page.evaluate(() => document.body.innerText);
  check('results are shown on the screen', body.includes('Zmiany między poziomami') && body.includes('Dopasowanie na poziomach'));
  await page.screenshot({ path: path.join(ROOT, 'e2e-groups.png'), fullPage: true });
} catch (e) {
  check('test run', false, e && e.message);
}
check('no page errors', problems.length === 0, problems.slice(0, 5).join(' | '));
await browser.close();
const failed = results.filter((r) => !r.ok).length;
console.log(`\n${results.length - failed}/${results.length} checks passed.`);
process.exit(failed ? 1 : 0);
