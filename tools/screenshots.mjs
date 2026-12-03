/* Captures screenshots of the version 2 group comparison for the article (English interface, Chromium).

   The synthetic three-group data set tests/fixtures/syn3.csv (planted loading non-invariance of y3 in group 3 and intercept
   non-invariance of z2 in group 2, values missing at random) is imported through the file dialog, the invariance ladder runs
   with MLR and FIML, the first score-test proposal is released, and the panels and the decision log are saved as PNG files.

   Requires:  npm install --no-save playwright && npx playwright install chromium
   Run:       python -m http.server 8080 -d dist &    node tools/screenshots.mjs      (APP_URL, OUT_DIR override the defaults) */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';
import EN from '../src/i18n/en/ui.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const URL = process.env.APP_URL || 'http://127.0.0.1:8080/';
const OUT = process.env.OUT_DIR || path.join(ROOT, 'screenshots');
fs.mkdirSync(OUT, { recursive: true });
const MODEL = 'F1 =~ y1 + y2 + y3 + y4\nF2 =~ z1 + z2 + z3 + z4';
const en = (pl) => EN[pl] || pl;                  // interface label in English (dictionary of the application)
const log = (m) => console.log(m);

const browser = await chromium.launch();
const context = await browser.newContext({ locale: 'en-US', viewport: { width: 820, height: 1000 }, deviceScaleFactor: 2 });
await context.addInitScript(() => { try { localStorage.setItem('sx-lang', 'en'); } catch (e) { /* ignore */ } });
const page = await context.newPage();
const problems = [];
page.on('pageerror', (e) => problems.push('pageerror: ' + e.message));
const state = (fn, arg) => page.evaluate(fn, arg);
const panel = (title) => page.locator('section.sx-panel').filter({ has: page.locator('h3.sx-panel-title', { hasText: title }) }).first();
const shot = async (loc, name) => {
  await loc.scrollIntoViewIfNeeded();
  await loc.screenshot({ path: path.join(OUT, name) });
  log('saved ' + name);
};
// tables: lift the panel out of the layout at its natural width so that no column is cut off by the scroll container
const shotFull = async (loc, name) => {
  await loc.scrollIntoViewIfNeeded();
  const handle = await loc.elementHandle();
  await handle.evaluate((el) => { el.dataset.sxStyle = el.getAttribute('style') || ''; el.style.cssText += ';position:fixed;left:0;top:0;width:max-content;max-width:none;z-index:99999;'; });
  await page.waitForTimeout(200);
  await loc.screenshot({ path: path.join(OUT, name) });
  await handle.evaluate((el) => { el.setAttribute('style', el.dataset.sxStyle); delete el.dataset.sxStyle; });
  log('saved ' + name);
};
let failed = false;
try {
  await page.goto(URL, { waitUntil: 'load' });
  await page.waitForFunction(() => window.__semplex && document.querySelector('main'), null, { timeout: 60000 });
  await page.waitForFunction(() => window.__semplex.getState().engine.status === 'ready', null, { timeout: 300000 });
  log('engine ready');

  await page.setInputFiles('input[type=file]', path.join(ROOT, 'tests', 'fixtures', 'syn3.csv'));
  const importBtn = page.locator('button', { hasText: /^Import \d+ variables/ });
  await importBtn.waitFor({ timeout: 120000 });
  await importBtn.click();
  await page.waitForFunction(() => window.__semplex.getState().data, null, { timeout: 120000 });
  log('data imported');

  await page.evaluate((model) => {
    const s = window.__semplex.getState();
    window.__semplex.setState({ missing: 'fiml', syntax: Object.assign({}, s.syntax, { cfa: model }), groups: { group: 'group', estimator: 'MLR', partial: [] } });
    window.__semplex.go('groups');
  }, MODEL);
  const run = page.locator('button', { hasText: en('Uruchom drabinę inwariancji') });
  await run.waitFor({ timeout: 60000 });
  await page.waitForFunction((label) => [...document.querySelectorAll('button')].some((b) => (b.textContent || '').includes(label) && !b.disabled), en('Uruchom drabinę inwariancji'), { timeout: 60000 });
  const t0 = Date.now();
  await run.click();
  await page.waitForFunction(() => { const g = window.__semplex.getState().results.groups; return g && g.value && g.value.finished; }, null, { timeout: 900000 });
  log(`ladder finished in ${((Date.now() - t0) / 1000).toFixed(1)} s`);
  const first = await state(() => { const v = window.__semplex.getState().results.groups.value; return { estimator: v.estimator, missing: v.missing, steps: v.steps.map((s) => [s.to, +s.dchi2.toFixed(2), s.ddf, +s.p.toFixed(4), s.flag_cfi]), proposals: Object.fromEntries(Object.entries(v.proposals || {}).map(([k, a]) => [k, a.slice(0, 3).map((x) => `${x.lhs} ${x.op} ${x.rhs} LM=${x.lm.toFixed(1)}`)])) }; });
  log(JSON.stringify(first));
  await page.screenshot({ path: path.join(OUT, 'groups-full-before.png'), fullPage: true });

  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: path.join(OUT, 'groups-head.png'), clip: { x: 0, y: 0, width: 820, height: 260 } });
  await shotFull(panel(en('Dopasowanie na poziomach')), 'groups-fit.png');
  await shotFull(panel(en('Zmiany między poziomami')), 'groups-steps.png');
  const props = panel(en('Kandydaci do uwolnienia'));
  await props.waitFor({ timeout: 10000 });
  await shotFull(props, 'groups-proposals.png');
  await shotFull(panel(en('Średnie latentne względem pierwszej grupy')), 'groups-latent-means.png');

  // release the first proposal: the model is refitted and the decision is logged
  await props.locator('button', { hasText: en('Uwolnij i przelicz') }).first().click();
  await page.waitForFunction(() => { const g = window.__semplex.getState().results.groups; return g && g.value && g.value.finished && g.value.partial && g.value.partial.length === 1; }, null, { timeout: 900000 });
  log('first proposal released and ladder refitted');
  await page.waitForTimeout(500);
  await shotFull(panel(en('Zmiany między poziomami')), 'groups-steps-after.png');
  await page.screenshot({ path: path.join(OUT, 'groups-full-after.png'), fullPage: true });

  await page.evaluate(() => window.__semplex.go('log'));
  const tl = page.locator('section.sx-panel').filter({ has: page.locator('.sx-tl') }).first();
  await tl.waitFor({ timeout: 30000 });
  await page.waitForTimeout(300);
  await shot(tl, 'decision-log.png');
} catch (e) {
  failed = true;
  log('FAILED: ' + (e && e.message));
  try { await page.screenshot({ path: path.join(OUT, 'debug-failure.png'), fullPage: true }); } catch (e2) { /* ignore */ }
}
if (problems.length) log('page problems: ' + problems.slice(0, 5).join(' | '));
await browser.close();
process.exit(failed ? 1 : 0);
