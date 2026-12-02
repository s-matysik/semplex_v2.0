/* WebAssembly engine test: runs the real public/engine/worker.js with Pyodide in Node
   and compares results against a recording from CPython (tests/fixtures/engine.json).
   Requires a local copy of Pyodide:  node tools/engine-wasm-test.mjs <pyodide_folder>
   (folder with pyodide.mjs, pyodide.asm.wasm, python_stdlib.zip, pyodide-lock.json and numpy/scipy/pandas wheels).
   Version 2 checks (MLR + FIML, invariance ladder) compare with tests/fixtures/wasm_v2.json recorded by tools/record_wasm_v2.py. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PYO = path.resolve(process.argv[2] || path.join(ROOT, '.tmp', 'pyodide'));
const FIX = JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixtures', 'engine.json'), 'utf8'));

const origFetch = globalThis.fetch;
globalThis.fetch = async (u, o) => {
  const s = String(u);
  if (s.startsWith('file:')) {
    const f = fileURLToPath(s.split('?')[0]);
    if (!fs.existsSync(f)) return { ok: false, status: 404, text: async () => '' };
    const buf = fs.readFileSync(f);
    return { ok: true, status: 200, text: async () => buf.toString('utf8'), arrayBuffer: async () => buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength) };
  }
  return origFetch(u, o);
};

const waiters = new Map();
let readyResolve; const ready = new Promise((r) => { readyResolve = r; });
const statuses = [];
globalThis.self = globalThis;
globalThis.postMessage = (m) => {
  if (m.type === 'status') statuses.push(m.text);
  else if (m.type === 'ready') readyResolve(m.versions);
  else if (m.type === 'fatal') { console.error('BŁĄD startu:', m.message); process.exit(2); }
  else if (m.type === 'result') { const w = waiters.get(m.id); waiters.delete(m.id); w(m); }
};
await import(pathToFileURL(path.join(ROOT, 'public', 'engine', 'worker.js')).href);
let seq = 0;
function send(msg) { const id = ++seq; return new Promise((res) => { waiters.set(id, res); self.onmessage({ data: Object.assign({ id }, msg) }); }); }
async function call(fn, args) { const r = await send({ type: 'call', fn, args }); if (!r.ok) throw new Error(`${fn}: ${r.message}\n${r.trace || ''}`); return r.result; }
async function job(kind, params, chunk = 50, xis) {
  const j = await call('job_start', { kind, params });
  while (!(await call('job_step', { id: j.id, chunk })).finished) {}
  const out = xis ? await Promise.all(xis.map((xi) => call('job_result', { id: j.id, xi }))) : await call('job_result', { id: j.id });
  await call('job_drop', { id: j.id });
  return out;
}

const results = [];
const close = (a, b, tol) => Math.abs(a - b) <= tol;
function check(name, ok, detail) { results.push({ name, ok: !!ok, detail }); }

const t0 = Date.now();
self.onmessage({ data: { type: 'init', engineUrl: pathToFileURL(path.join(ROOT, 'public', 'engine')).href + '/', version: 'test', indexURL: pathToFileURL(PYO).href + '/', indexPath: PYO + path.sep } });
const versions = await ready;
const tReady = (Date.now() - t0) / 1000;
check('start silnika', true, JSON.stringify(versions));

const csv = fs.readFileSync(path.join(ROOT, 'public', 'samples', 'lojalnosc_2026.csv'));
const meta = JSON.parse(fs.readFileSync(path.join(ROOT, 'public', 'samples', 'lojalnosc_2026.meta.json'), 'utf8'));
const t1 = Date.now();
const sn = await send({ type: 'file', name: 'lojalnosc_2026.csv', bytes: csv.buffer.slice(csv.byteOffset, csv.byteOffset + csv.byteLength) });
check('sniff', sn.ok && sn.result.n_rows === FIX.sniff.n_rows && sn.result.info.sep === FIX.sniff.info.sep, sn.message);
await call('import_data', { columns: sn.result.columns, missing_codes: sn.result.missing_codes, sample_meta: meta });
const cl = await call('careless', { time_var: 'czas_s' });
check('nieuważni', cl.n_both === FIX.careless.n_both, `${cl.n_both} vs ${FIX.careless.n_both}`);
const flag = cl.rows.filter((r) => r.both).map((r) => r.row);
const sm = await call('set_changes', { changes: [{ kind: 'reverse', var: 'Q6', lo: 1, hi: 5 }, { kind: 'exclude', rows: flag }] });
check('zmiany danych', sm.n === FIX.set_changes.n, `${sm.n}`);
const mi = await call('missing', {});
check('MCAR Little', mi.little && close(mi.little.chi2, FIX.missing.little.chi2, 1e-4), JSON.stringify(mi.little));
const ds = await call('descriptives', { group: 'plec' });
check('Mardia', close(ds.mardia.kurt_z, FIX.descriptives.mardia.kurt_z, 1e-6));
await call('split', { seed: 1, strata: 'plec' });
const rel = await call('reliability', { part: 'all' });
check('ω skal', rel.scales.every((s, i) => close(s.omega, FIX.reliability.scales[i].omega, 1e-4)), rel.scales.map((s) => s.omega.toFixed(4)).join(' '));
const te = Date.now();
const efa = await call('efa_run', { items: Array.from({ length: 18 }, (_, i) => 'Q' + (i + 1)), part: 'efa' });
const tEfa = (Date.now() - te) / 1000;
check('EFA liczba czynników', efa.k === FIX.efa_run.k && efa.nf.consensus === FIX.efa_run.nf.consensus, `${efa.k}`);
check('EFA ładunki', efa.loadings.every((row, i) => row.every((v, j) => close(Math.abs(v), Math.abs(FIX.efa_run.loadings[i][j]), 2e-3))));
const cfa = 'SAT =~ Q1 + Q2 + Q3\nLOY =~ Q4 + Q5 + Q6\nTRU =~ Q7 + Q8 + Q9\nVAL =~ Q10 + Q11 + Q12';
const tc = Date.now();
const fc = await call('fit', { syntax: cfa, estimator: 'MLM', part: 'cfa' });
const tCfa = (Date.now() - tc) / 1000;
check('CFA χ² i CFI', close(fc.fit.chi2, FIX.fit_cfa.fit.chi2, 1e-3) && close(fc.fit.cfi, FIX.fit_cfa.fit.cfi, 1e-5) && close(fc.fit.chi2_scaled, FIX.fit_cfa.fit.chi2_scaled, 1e-3), `${fc.fit.chi2} ${fc.fit.cfi}`);
const fs2 = await call('fit', { syntax: cfa + '\nLOY ~ SAT + TRU + VAL', estimator: 'MLM', part: 'cfa' });
check('SEM ścieżki', fs2.params.filter((p) => p.op === '~').every((p) => close(p.std, FIX.fit_sem.params.find((q) => q.lhs === p.lhs && q.op === p.op && q.rhs === p.rhs).std, 1e-4)));
const mo = await call('moderation', { x: 'SAT', w: 'VAL', y: 'LOY' });
check('moderacja', close(mo.coefs[2].b, FIX.moderation.coefs[2].b, 1e-8));
const tb = Date.now();
const bt = await job('boot', { syntax: cfa, part: 'cfa', R: 30, seed: 1 }, 30);
const tBoot = (Date.now() - tb) / 1000;
check('bootstrap CFA (to samo ziarno)', bt.ok === FIX['job:boot'].ok && close(bt.std_lo[0], FIX['job:boot'].std_lo[0], 1e-4), `${bt.ok}`);
const m4 = await job('med4', { x: 'SAT', m: 'TRU', y: 'LOY', R: 40, seed: 1 }, 40);
check('mediacja 4', close(m4.defined.ind.std, FIX['job:med4'].defined.ind.std, 1e-4));
const m14 = await job('med14', { x: 'SAT', m: 'TRU', y: 'LOY', w: 'VAL', R: 200, seed: 1 }, 200);
check('mediacja 14', close(m14.point.index, FIX['job:med14'].point.index, 1e-8));
const tcm = Date.now();
const cmp = await job('compare', { y: 'LOY', xs: ['SAT', 'TRU'], R: 20 }, 10, [0, 1]);
const tCmp = (Date.now() - tcm) / 1000;
check('porównanie podejść', cmp[0].rows.every((r, i) => close(r.est, FIX['job:compare'][0].rows[i].est, 1e-3)), cmp[0].rows.map((r) => r.id + '=' + r.est.toFixed(3)).join(' '));

// version 2: MLR + FIML and the invariance ladder in WebAssembly against the CPython reference (tools/record_wasm_v2.py)
const V2 = JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixtures', 'wasm_v2.json'), 'utf8'));
const rc = (a, b, tol = 1e-6) => a !== null && a !== undefined && Math.abs(a - b) <= tol * Math.max(1, Math.abs(b));
const KEYS = ['chi2', 'chi2_scaled', 'cfi_scaled', 'tli_scaled', 'rmsea_scaled', 'srmr'];
const tm = Date.now();
const fm = await call('fit', { syntax: cfa, estimator: 'MLR', part: 'cfa', missing: 'fiml' });
const tMlr = (Date.now() - tm) / 1000;
check('v2: MLR + FIML, miary dopasowania', fm.n === V2.fit.n && fm.fit.df === V2.fit.df && KEYS.every((k) => rc(fm.fit[k], V2.fit[k])), KEYS.map((k) => `${k} ${fm.fit[k]} vs ${V2.fit[k]}`).join('; '));
const ld = fm.params.filter((p) => p.op === '=~');
const dEst = Math.max(...ld.map((p, i) => Math.abs(p.est - V2.loadings[i].est) / Math.max(1, Math.abs(V2.loadings[i].est))));
const dSe = Math.max(...ld.map((p, i) => Math.abs(p.se - V2.loadings[i].se) / Math.max(1e-3, Math.abs(V2.loadings[i].se))));
check('v2: MLR + FIML, ładunki i błędy standardowe', ld.length === V2.loadings.length && dEst < 1e-5 && dSe < 1e-4, `${ld.length} ładunków; maks. różnica względna: oszacowania ${dEst.toExponential(2)}, błędy standardowe ${dSe.toExponential(2)}`);
const ti = Date.now();
const iv = await call('invariance', { syntax: cfa, group: 'plec', estimator: 'MLR', missing: 'fiml', proposals: 'flagged' });
const tInv = (Date.now() - ti) / 1000;
check('v2: drabina inwariancji, poziomy', JSON.stringify(iv.levels) === JSON.stringify(V2.inv.levels), JSON.stringify(iv.levels));
check('v2: drabina inwariancji, dopasowanie na poziomach', V2.inv.levels.every((lv) => KEYS.every((k) => rc(iv.fits[lv].fit[k], V2.inv.fits[lv][k], 1e-5)) && iv.fits[lv].fit.npar === V2.inv.fits[lv].npar), '');
check('v2: drabina inwariancji, testy różnic Δχ² i ΔCFI', iv.steps.length === V2.inv.steps.length && iv.steps.every((s, i) => rc(s.dchi2, V2.inv.steps[i].dchi2, 1e-5) && s.ddf === V2.inv.steps[i].ddf && rc(s.p, V2.inv.steps[i].p, 1e-5) && rc(s.dcfi, V2.inv.steps[i].dcfi, 1e-5) && s.flag_cfi === V2.inv.steps[i].flag_cfi), iv.steps.map((s) => `${s.to}: ${s.dchi2}`).join('; '));
check('v2: średnie latentne', iv.latent_means.length === V2.inv.latent_means.length && iv.latent_means.every((r, i) => r.lhs === V2.inv.latent_means[i].lhs && rc(r.est, V2.inv.latent_means[i].est, 1e-5)), `${iv.latent_means.length}`);
const tAll = (Date.now() - t1) / 1000;

for (const r of results) console.log(`${r.ok ? 'OK  ' : 'BŁĄD'} ${r.name}${r.ok ? '' : '  - ' + (r.detail || '')}`);
console.log(`\nv2, maks. różnica WebAssembly - CPython: ładunki ${dEst.toExponential(2)}, błędy standardowe ${dSe.toExponential(2)}`);
console.log(`\nPyodide ${versions.pyodide} · numpy ${versions.numpy} · scipy ${versions.scipy} · pandas ${versions.pandas}`);
console.log(`Czasy [s]: start ${tReady.toFixed(1)} · EFA ${tEfa.toFixed(1)} · CFA ${tCfa.toFixed(2)} · bootstrap 30 ${tBoot.toFixed(1)} · porównanie 20×7 ${tCmp.toFixed(1)} · MLR+FIML CFA ${tMlr.toFixed(1)} · drabina inwariancji 4 poziomy ${tInv.toFixed(1)} · cała ścieżka ${tAll.toFixed(1)}`);
const failed = results.filter((r) => !r.ok).length;
console.log(`${results.length - failed}/${results.length} kontroli przeszło.`);
process.exit(failed ? 1 : 0);
