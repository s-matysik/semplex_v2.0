import React, { useState } from 'react';
import { Panel, ResultTable, Interpretation, StatTile, Field, Select, Button, Badge, Progress, Segmented, Verdict, CodeExport, Diagnosis, Tabs, format } from 'semplex-ui';
import { ENGINE_VERSION } from '../engine/client.js';
import { useStore, setState, getState, engine, setResult, runEngineJob, logDecision, toast, markStale, withDependents } from '../store.js';
import { Head, Screen, NeedData, EngineErrorView, useRun, StaleNote } from '../ui.jsx';
import { n2, n3, int, ESTIMATORS, isScaled } from '../lib/fit.js';
import { scaleMap } from '../lib/analysis.js';
import { cfaSyntaxFromScales, groupSnippets, copyText, download, ANALYSIS_FILE } from '../lib/model.js';
import { t, lazy } from '../i18n/index.js';

const LEVELS = ['configural', 'metric', 'scalar', 'strict'];
const LEVEL_LABEL = lazy(() => ({ configural: t("konfiguracyjna"), metric: t("metryczna"), scalar: t("skalarna"), strict: t("ścisła") }));
const MISSING_OPTIONS = lazy(() => ([{ value: 'listwise', label: t("tylko kompletne (listwise)") }, { value: 'fiml', label: t("FIML (pełna informacja)") }]));
const n4 = (v) => (v == null || Number.isNaN(v) ? '-' : format.num(v, 4));
const listJoin = (a, w) => (a.length > 1 ? a.slice(0, -1).join(', ') + ' ' + w + ' ' + a[a.length - 1] : a.join(''));

/* lavaan group.partial string of a released parameter, e.g. 'x3~1', 'F=~y3'. */
export function partialKey(p) {
  if (p.op === '~1') return p.lhs + '~1';
  return p.lhs + p.op + p.rhs;
}

/* Highest level reached without a flag from the change in CFI (Cheung and Rensvold, 2002). */
export function highestSupported(r) {
  if (!r || !r.levels || !r.levels.length) return null;
  let top = r.levels[0];
  for (const s of r.steps) {
    if (s.flag_cfi) break;
    top = s.to;
  }
  return top;
}

export function methodsParagraph(r, lang = 'pl') {
  const f0 = r.fits[r.levels[0]];
  const labels = f0.group_labels.map((g, i) => `${g} (n = ${f0.group_n[i]})`);
  const scaled = f0.scaled;
  const fiml = r.missing === 'fiml';
  const steps = r.steps.map((s) => `${s.from} → ${s.to}: Δχ²(${s.ddf}) = ${format.num(s.dchi2, 2, { decimal: lang === 'en' ? '.' : ',' })}, p ${format.p(s.p, { decimal: lang === 'en' ? '.' : ',' }).startsWith('<') ? format.p(s.p, { decimal: lang === 'en' ? '.' : ',' }) : '= ' + format.p(s.p, { decimal: lang === 'en' ? '.' : ',' })}, ΔCFI = ${format.num(s.dcfi, 3, { decimal: lang === 'en' ? '.' : ',' })}, ΔRMSEA = ${format.num(s.drmsea, 3, { decimal: lang === 'en' ? '.' : ',' })}`);
  const partial = r.partial && r.partial.length ? r.partial : [];
  if (lang === 'en') {
    return `Measurement invariance across ${r.group} (${listJoin(labels, 'and')}) was examined with multigroup confirmatory factor models of increasing equality constraints (${r.levels.join(', ')}), estimated with ${r.estimator}${fiml ? ' and full-information maximum likelihood for incomplete data' : ' on complete cases'}. `
      + `Nested models were compared with ${scaled ? 'scaled (Satorra-Bentler, 2001) ' : ''}chi-square difference tests and changes in CFI, RMSEA and SRMR${scaled ? ' (scaled values)' : ''}: ${steps.join('; ')}. `
      + `A decrease in CFI of .010 or more, with an increase in RMSEA of .015 or more or in SRMR of .030 (metric) or .010 (scalar and strict), was treated as a signal of non-invariance (Chen, 2007; Cheung & Rensvold, 2002); these thresholds are conventions and the procedure selects no level by itself.`
      + (partial.length ? ` Parameters freed after inspecting score tests (exploratory, data-driven): ${partial.join(', ')}.` : '');
  }
  return `Inwariancję pomiarową względem zmiennej ${r.group} (${listJoin(labels, 'i')}) zbadano wielogrupowymi modelami konfirmacyjnej analizy czynnikowej o rosnących ograniczeniach równości (${r.levels.join(', ')}), estymowanymi metodą ${r.estimator}${fiml ? ' z pełną informacją (FIML) przy brakach danych' : ' na kompletnych przypadkach'}. `
    + `Modele zagnieżdżone porównano ${scaled ? 'skalowanymi (Satorra i Bentler, 2001) ' : ''}testami różnicy χ² oraz zmianami CFI, RMSEA i SRMR${scaled ? ' (wartości skalowane)' : ''}: ${steps.join('; ')}. `
    + `Spadek CFI o 0,010 lub więcej, łącznie ze wzrostem RMSEA o 0,015 lub więcej albo SRMR o 0,030 (poziom metryczny) lub 0,010 (skalarny i ścisły), traktowano jako sygnał braku inwariancji (Chen, 2007; Cheung i Rensvold, 2002); progi są umowne, a procedura sama nie wybiera poziomu.`
    + (partial.length ? ` Parametry uwolnione po obejrzeniu testów punktowych (eksploracyjnie, na podstawie danych): ${partial.join(', ')}.` : '');
}

export default function GroupsScreen() {
  const data = useStore((s) => s.data);
  const res = useStore((s) => s.results.groups);
  const gs = useStore((s) => s.groups);
  const missingMode = useStore((s) => s.missing);
  const cfaSyntax = useStore((s) => s.syntax.cfa);
  const efaSkip = useStore((s) => s.efaSkip);
  const mode = useStore((s) => s.mode);
  const [preview, setPreview] = useState(null);
  const [level, setLevel] = useState('scalar');
  const [lang, setLang] = useState('pl');
  const { running, error, setError, run } = useRun();

  if (!data) return <Screen><NeedData what={t("Porównanie grup liczy na danych z projektu i na zmiennej grupującej.")} /></Screen>;
  const syntax = (cfaSyntax && cfaSyntax.trim()) || cfaSyntaxFromScales(scaleMap(), efaSkip);
  const miss = missingMode === 'fiml' ? 'fiml' : 'listwise';
  const itemSet = new Set(data.scales.flatMap((x) => x.items));
  const rank = (v) => (v.type === 'binary' || v.type === 'nominal' ? 0 : v.type === 'ordinal' ? 1 : 2);
  const cands = data.variables.filter((v) => !itemSet.has(v.name)).sort((a, b) => rank(a) - rank(b));
  const groupOptions = [{ value: '', label: t("wybierz zmienną grupującą") }].concat(cands.map((v) => ({ value: v.name, label: v.label ? `${v.name} · ${v.label}` : v.name })));
  const setG = (patch) => setState((s) => ({ groups: Object.assign({}, s.groups, patch) }));

  async function compute(partialOverride) {
    const g = getState().groups;
    const partial = partialOverride || g.partial;
    await run(async () => {
      setPreview(null);
      const out = await runEngineJob({ label: t("Inwariancja pomiarowa wg {0}", { 0: g.group }), module: t("Porównanie grup"), icon: 'split', kind: 'invariance',
        params: { syntax, group: g.group, estimator: g.estimator, missing: miss, partial, part: 'all' }, chunk: 1, previewEvery: 1, onPreview: setPreview });
      if (!out.cancelled) {
        setResult('groups', Object.assign({}, out.result, { syntax, group: g.group }));
        logDecision({ module: t("Porównanie grup"), moduleIcon: 'split', kind: 'run', origin: 'manual',
          action: t("Sprawdzono inwariancję pomiarową wg {0}", { 0: g.group }), reason: t("Estymator {0}, braki danych: {1}.", { 0: (miss === 'fiml' && g.estimator === 'MLM') ? 'MLR' : g.estimator, 1: miss === 'fiml' ? 'FIML' : 'listwise' }) });
      }
    });
  }

  function release(row) {
    const g = getState().groups;
    const key = partialKey(row);
    if (g.partial.includes(key)) return;
    const before = g.partial.slice();
    const next = before.concat([key]);
    setG({ partial: next });
    logDecision({ module: t("Porównanie grup"), moduleIcon: 'split', kind: 'change', origin: 'proposal',
      action: t("Uwolniono parametr {0} między grupami", { 0: key }),
      reason: t("Propozycja z testu punktowego (LM = {0}); decyzja eksploracyjna, oparta na danych.", { 0: n2(row.lm) }), undo: { type: 'groupsPartial', before } });
    toast(t("Uwolniono {0}. Przeliczam model.", { 0: key }));
    compute(next);
  }

  function dropPartial(key) {
    const g = getState().groups;
    const next = g.partial.filter((x) => x !== key);
    setG({ partial: next });
    markStale(['groups']);
  }

  const full = res && res.value;
  const r = full || preview;
  const partialRun = !full || (preview && running);
  const levels = r && r.levels ? r.levels : [];
  const hasFits = levels.length > 0;
  const scaled = hasFits && r.fits[levels[0]].scaled;
  const fv = (f, k) => (scaled && f['chi2_scaled'] != null && f[k + '_scaled'] != null ? f[k + '_scaled'] : f[k]);
  const top = full ? highestSupported(full) : null;
  const canRun = !!gs.group && !!syntax.trim();
  const group0 = hasFits ? r.fits[levels[0]] : null;

  const fitRows = levels.map((lv) => {
    const f = r.fits[lv].fit;
    return { level: LEVEL_LABEL[lv], chi: scaled ? f.chi2_scaled : f.chi2, df: f.df, cfi: fv(f, 'cfi'), tli: fv(f, 'tli'), rmsea: fv(f, 'rmsea'), srmr: f.srmr, npar: r.fits[lv].npar, flag: r.fits[lv].converged ? undefined : 'poor' };
  });
  const stepRows = (r ? r.steps : []).map((s) => ({ step: `${LEVEL_LABEL[s.from]} → ${LEVEL_LABEL[s.to]}`, dchi: s.dchi2, ddf: s.ddf, p: s.p, dcfi: s.dcfi, drmsea: s.drmsea, dsrmr: s.dsrmr, cfi: s.flag_cfi, chen: s.flag_chen }));
  const proposalLevels = r && r.proposals ? Object.keys(r.proposals).filter((lv) => r.proposals[lv].length) : [];
  const paramLevels = levels.filter((lv) => r.params && r.params[lv]);
  const lvShown = paramLevels.includes(level) ? level : paramLevels[paramLevels.length - 1];
  const paramRows = (() => {
    if (!lvShown) return { columns: [], rows: [] };
    const labels = r.fits[lvShown].group_labels;
    const byKey = new Map();
    r.params[lvShown].filter((p) => p.op === '=~' || (p.op === '~1' && p.free)).forEach((p) => {
      const key = `${p.lhs}${p.op}${p.rhs}`;
      if (!byKey.has(key)) byKey.set(key, { par: p.op === '=~' ? `${p.lhs} =~ ${p.rhs}` : p.op === '~1' ? t("{0} (wyraz wolny lub średnia)", { 0: p.lhs }) : key, op: p.op, eq: p.shared });
      byKey.get(key)['g' + p.group] = p.est;
    });
    const columns = [{ key: 'par', label: t("Parametr"), type: 'text' }].concat(labels.map((l, i) => ({ key: 'g' + i, label: String(l), type: 'num', digits: 3 })))
      .concat([{ key: 'eq', label: t("Ograniczenie"), type: 'text', render: (v) => (v ? <Badge tone="neutral">{t("równe")}</Badge> : <Badge tone="brand">{t("swobodne")}</Badge>) }]);
    return { columns, rows: Array.from(byKey.values()) };
  })();
  const meanRows = r && r.latent_means ? r.latent_means.map((m) => ({ group: m.group_label, factor: m.lhs, est: m.est, se: m.se, p: m.p, d: m.d })) : [];
  const snippets = full ? groupSnippets(full.syntax, { group: full.group, estimator: full.estimator, missing: full.missing, partial: full.partial, version: ENGINE_VERSION }) : null;

  return (
    <Screen>
      <Head eyebrow={t("Inwariancja pomiarowa")} title={t("Czy skale mierzą to samo w grupach")}
        meta={hasFits ? [<Badge key="g">{group0.group_labels.map((l, i) => `${l}: ${group0.group_n[i]}`).join(' · ')}</Badge>, <Badge key="e">{r.estimator}{r.missing === 'fiml' ? ' · FIML' : ' · listwise'}</Badge>,
          partialRun ? <Badge key="p" tone="ok" icon="refresh">{t("wynik częściowy")}</Badge> : null].filter(Boolean) : [<Badge key="new" tone="brand">{t("nowe w wersji 2.0")}</Badge>]}>
        <Button variant="primary" icon="play" loading={running} disabled={!canRun} onClick={() => compute()}>{t("Uruchom drabinę inwariancji")}</Button>
      </Head>
      <div className="editor">
        <Panel title={t("Ustawienia")} subtitle={t("Model z modułu CFA, ta sama składnia lavaan")}>
          <div className="stack">
            <Field label={t("Zmienna grupująca")} hint={t("Grupy to wartości tej zmiennej; potrzebne co najmniej dwie, najlepiej po kilkadziesiąt osób.")}>
              <Select value={gs.group} aria-label={t("Zmienna grupująca")} onChange={(e) => { setG({ group: e.target.value, partial: [] }); markStale(['groups']); }} options={groupOptions} />
            </Field>
            <Field label={t("Estymator")} hint={(ESTIMATORS.find((e) => e.value === gs.estimator) || {}).hint}>
              <Select value={gs.estimator} onChange={(e) => { setG({ estimator: e.target.value }); markStale(['groups']); }} options={ESTIMATORS} />
            </Field>
            <Field label={t("Braki danych")} hint={miss === 'fiml' ? (gs.estimator === 'MLM' ? t("FIML wymaga estymatora ML lub MLR: zamiast MLM zostanie użyty MLR.") : t("FIML wykorzystuje wszystkie dostępne odpowiedzi; zakłada MAR.")) : t("Usuwa respondentów z jakimkolwiek brakiem w pozycjach modelu.")}>
              <Select value={miss} onChange={(e) => { setState({ missing: e.target.value }); markStale(withDependents(['cfa', 'sem', 'groups'])); }} options={MISSING_OPTIONS} />
            </Field>
            {gs.partial.length ? (
              <div className="stack">
                <span className="subtle">{t("Uwolnione parametry (eksploracyjnie):")}</span>
                <div className="row">{gs.partial.map((k) => <Button key={k} size="sm" variant="secondary" iconRight="x" onClick={() => dropPartial(k)}>{k}</Button>)}</div>
              </div>
            ) : null}
          </div>
        </Panel>
        <Panel title={t("Model")} subtitle={t("Zmiana w module CFA")}>
          <pre className="mono" style={{ margin: 0, whiteSpace: 'pre-wrap' }}>{syntax.trim()}</pre>
        </Panel>
      </div>
      <EngineErrorView error={error} onClose={() => setError(null)} />
      <StaleNote stale={res && res.stale} onRun={() => compute()} running={running} />
      {running && !hasFits ? <Progress indeterminate label={t("Dopasowanie modelu konfiguracyjnego")} detail={t("Cztery poziomy ograniczeń, każdy dopasowywany osobno")} /> : null}
      {running && hasFits ? <Progress value={levels.length} max={r.all_levels ? r.all_levels.length : 4} label={t("Dopasowano poziom {0}", { 0: LEVEL_LABEL[levels[levels.length - 1]] })} valueText={`${levels.length} / ${r.all_levels ? r.all_levels.length : 4}`} /> : null}
      {!hasFits && !running ? (
        <Interpretation tone="brand" icon="split" title={t("Czy to samo narzędzie mierzy to samo w każdej grupie")}>
          {t("Inwariancja pomiarowa sprawdza, czy skala ma tę samą strukturę (konfiguracyjną), te same ładunki (metryczną), te same wyrazy wolne (skalarną) i te same wariancje reszt (ścisłą) w grupach. Dopiero poziom skalarny uprawnia do porównywania średnich skal między grupami. Wybierz zmienną grupującą i uruchom drabinę; wynik nie wybiera za Ciebie poziomu.")}
        </Interpretation>
      ) : null}
      {r && r.small_groups && r.small_groups.length ? (
        <Diagnosis level="warn" title={t("Bardzo małe grupy")} what={t("Grupy z mniej niż 30 osobami: {0}.", { 0: r.small_groups.join(', ') })}
          effect={t("Przy tak małych grupach estymacja wielogrupowa jest niestabilna, a progi zmian dopasowania nie mają zastosowania.")} fixes={[{ title: t("Połącz sąsiednie grupy albo wybierz inną zmienną grupującą"), recommended: true }]} />
      ) : null}
      {hasFits ? (
        <>
          {levels.some((lv) => !r.fits[lv].converged) ? (
            <Diagnosis level="poor" title={t("Brak zbieżności w części modeli")} what={levels.filter((lv) => !r.fits[lv].converged).map((lv) => LEVEL_LABEL[lv]).join(', ')}
              effect={t("Wyniki tych poziomów nie nadają się do interpretacji.")} fixes={[{ title: t("Uprość model albo połącz małe grupy"), recommended: true }]} />
          ) : null}
          <div className="tiles">
            <StatTile label={t("Najwyższy poziom bez sygnału")} value={top ? LEVEL_LABEL[top] : '-'} icon="check" tone={top === 'scalar' || top === 'strict' ? 'good' : 'ok'} note={t("wg ΔCFI > −0,010 (Cheung i Rensvold, 2002)")} />
            <StatTile label={t("Liczba grup")} value={String(group0.group_labels.length)} icon="split" note={group0.group_n.join(' + ') + ' = ' + int(group0.group_n.reduce((a, b) => a + b, 0))} />
            <StatTile label={t("Dopasowane poziomy")} value={`${levels.length} / ${r.all_levels ? r.all_levels.length : 4}`} icon="reliability" note={scaled ? t("wartości skalowane") : t("wartości zwykłe")} />
          </div>
          <Interpretation tone="info" title={t("Zmiany dopasowania między poziomami")} icon="info" source={t("Chen (2007); Cheung i Rensvold (2002). Progi są umowne i zależą od liczby grup oraz wielkości prób, więc SEMplex nie wybiera poziomu.")}
            actions={full ? <><Button size="sm" variant="ghost" icon="copy" onClick={() => copyText(methodsParagraph(full, lang)).then(() => toast(t("Skopiowano akapit do Metod.")))}>{t("Kopiuj akapit")}</Button>
              <Segmented size="sm" label={t("Język akapitu")} value={lang} onChange={setLang} options={[{ value: 'pl', label: 'PL' }, { value: 'en', label: 'EN' }]} /></> : null}>
            {r.steps.length ? r.steps.map((s) => t("{0} → {1}: Δχ²({2}) = {3}, p = {4}; ΔCFI = {5}, ΔRMSEA = {6}.", { 0: LEVEL_LABEL[s.from], 1: LEVEL_LABEL[s.to], 2: s.ddf, 3: n2(s.dchi2), 4: format.p(s.p), 5: n3(s.dcfi), 6: n3(s.drmsea) })).join(' ') : t("Potrzebne są co najmniej dwa dopasowane poziomy.")}
          </Interpretation>
          <div className="cols">
            <Panel flush title={t("Dopasowanie na poziomach")} subtitle={scaled ? t("wartości skalowane (CFI, TLI, RMSEA)") : t("wartości zwykłe")}>
              <div className="pad scroll-x">
                <ResultTable dense columns={[{ key: 'level', label: t("Poziom"), type: 'text' }, { key: 'chi', label: 'χ²', type: 'num', digits: 2 }, { key: 'df', label: 'df', type: 'num', digits: 0 }, { key: 'cfi', label: 'CFI', type: 'num', digits: 3 }, { key: 'tli', label: 'TLI', type: 'num', digits: 3 }, { key: 'rmsea', label: 'RMSEA', type: 'num', digits: 3 }, { key: 'srmr', label: 'SRMR', type: 'num', digits: 3 }, { key: 'npar', label: t("Parametry"), type: 'num', digits: 0 }]}
                  rows={fitRows} note={t("Wartości CFI, TLI i RMSEA są skalowane przy MLM i MLR; df i liczba parametrów dotyczą całego modelu wielogrupowego.")} />
              </div>
            </Panel>
            <Panel flush title={t("Zmiany między poziomami")} subtitle={t("Δχ² skalowane (Satorra i Bentler, 2001) przy MLM i MLR")}>
              <div className="pad scroll-x">
                <ResultTable dense columns={[{ key: 'step', label: t("Przejście"), type: 'text' }, { key: 'dchi', label: 'Δχ²', type: 'num', digits: 2 }, { key: 'ddf', label: 'Δdf', type: 'num', digits: 0 }, { key: 'p', label: 'p', type: 'p' }, { key: 'dcfi', label: 'ΔCFI', type: 'num', digits: 3 }, { key: 'drmsea', label: 'ΔRMSEA', type: 'num', digits: 3 }, { key: 'dsrmr', label: 'ΔSRMR', type: 'num', digits: 3 },
                  { key: 'cfi', label: t("Sygnał"), type: 'text', render: (v, row) => (row.chen ? <Verdict level="poor">{t("ΔCFI i RMSEA/SRMR")}</Verdict> : v ? <Verdict level="ok">{t("tylko ΔCFI")}</Verdict> : <Verdict level="good">{t("brak")}</Verdict>) }]}
                  rows={stepRows} note={t("Sygnał: ΔCFI ≤ −0,010; w drugim wariancie dodatkowo ΔRMSEA ≥ 0,015 lub ΔSRMR ≥ 0,030 (metryczny) albo 0,010 (pozostałe).")} />
              </div>
            </Panel>
          </div>
          {proposalLevels.length ? (
            <Panel flush title={t("Kandydaci do uwolnienia")} subtitle={t("Testy punktowe (mnożnik Lagrange'a) dla ograniczeń równości; program niczego nie uwalnia sam")}>
              <div className="pad scroll-x stack">
                {proposalLevels.map((lv) => (
                  <ResultTable key={lv} dense caption={t("Poziom {0}", { 0: LEVEL_LABEL[lv] })}
                    columns={[{ key: 'par', label: t("Parametr"), type: 'text' }, { key: 'lm', label: 'LM', type: 'num', digits: 2 }, { key: 'df', label: 'df', type: 'num', digits: 0 }, { key: 'p', label: 'p', type: 'p' }, { key: 'epc', label: t("Zmiana szacowana"), type: 'num', digits: 3 },
                      { key: 'act', label: '', type: 'text', render: (v, row) => <Button size="sm" variant="secondary" icon="plus" disabled={getState().groups.partial.includes(partialKey(row.raw))} onClick={() => release(Object.assign({}, row.raw, { lm: row.lm }))}>{t("Uwolnij i przelicz")}</Button> }]}
                    rows={r.proposals[lv].map((x) => ({ par: x.op === '~1' ? `${x.lhs} ~ 1` : `${x.lhs} ${x.op} ${x.rhs}`, lm: x.lm, df: x.df, p: x.p, epc: x.per_group && x.per_group.length ? x.per_group[0].epc : undefined, raw: x }))}
                    note={t("Uwolnienie jest decyzją eksploracyjną opartą na danych; trafia do dziennika decyzji i do akapitu Metod.")} />
                ))}
              </div>
            </Panel>
          ) : null}
          {paramLevels.length ? (
            <Panel flush title={t("Ładunki i wyrazy wolne w grupach")} subtitle={t("Oszacowania niestandaryzowane; równe = ograniczone do tej samej wartości we wszystkich grupach")}>
              <div className="pad-x"><Tabs value={lvShown} onChange={setLevel} tabs={paramLevels.map((lv) => ({ id: lv, label: LEVEL_LABEL[lv] }))} /></div>
              <div className="pad scroll-x"><ResultTable dense columns={paramRows.columns} rows={paramRows.rows} /></div>
            </Panel>
          ) : null}
          {meanRows.length ? (
            <Panel flush title={t("Średnie latentne względem pierwszej grupy")} subtitle={t("Poziom {0}; grupa odniesienia ma średnią 0", { 0: LEVEL_LABEL[r.latent_means_level] || '' })}>
              <div className="pad scroll-x">
                <ResultTable dense columns={[{ key: 'group', label: t("Grupa"), type: 'text' }, { key: 'factor', label: t("Czynnik"), type: 'var' }, { key: 'est', label: t("Różnica"), type: 'est' }, { key: 'se', label: 'SE', type: 'num', digits: 3 }, { key: 'p', label: 'p', type: 'p' }, { key: 'd', label: 'd', type: 'num', digits: 2 }]}
                  rows={meanRows} note={t("d - różnica średnich w jednostkach odchylenia standardowego czynnika w grupie odniesienia. Porównanie ma sens dopiero przy inwariancji skalarnej (co najmniej częściowej).")} />
              </div>
            </Panel>
          ) : null}
          {mode !== 'simple' && snippets ? (
            <>
              <div className="row"><Button size="sm" variant="secondary" icon="download" onClick={async () => { const a = await engine.call('analysis_csv', { syntax: full.syntax, part: 'all', missing: full.missing, group: full.group }); download(ANALYSIS_FILE, a.csv, 'text/csv;charset=utf-8'); toast(t("Pobrano dane analityczne: N = {0}, {1} zmiennych{2}.", { 0: a.n, 1: a.vars.length, 2: '' })); }}>{t("Dane analityczne (CSV) do kodu")}</Button></div>
              <CodeExport snippets={snippets} defaultLang={mode === 'code' ? 'lavaan' : 'python'} meta={t("SEMplex {0} · {1}", { 0: ENGINE_VERSION, 1: full.estimator })} />
            </>
          ) : null}
        </>
      ) : null}
    </Screen>
  );
}
