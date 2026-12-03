[English](README.md) | **Polski**

# SEMplex - analiza ankiet w przeglądarce

SEMplex prowadzi badacza od surowego pliku z ankiety przez rzetelność, EFA i CFA do modelu strukturalnego i gotowej sekcji Wyniki. Wszystko liczy się **w przeglądarce**: silnik w Pythonie (numpy, scipy, pandas) działa w WebAssembly dzięki Pyodide, a dane nie są wysyłane na żaden serwer. Interfejs jest zbudowany z biblioteki `semplex-ui` (system projektowy SEMplex, wersja 18).

Interfejs jest dostępny po polsku i po angielsku: przełącznik **PL / EN** w górnym pasku (także w palecie poleceń Ctrl K). Domyślny język wynika z ustawień przeglądarki, a wybór jest zapamiętywany. Raport ma osobny wybór języka (polski albo APA 7 po angielsku).

Aplikacja jest w pełni statyczna, więc działa na **GitHub Pages** albo na dowolnym hostingu plików (Netlify, Cloudflare Pages, serwer uczelniany).

## Co nowego w wersji 2.0

Wersja 2.0 dotyczy dwóch sytuacji, które w badaniach ankietowych zdarzają się stale: respondentów, którzy pominęli część pozycji, i grup, które trzeba porównać.

| Nowość w 2.0 | Co robi |
|---|---|
| FIML | metoda największej wiarygodności z pełną informacją dla CFA i SEM przy brakach danych: wykorzystuje każdą dostępną odpowiedź każdego respondenta (założenie: braki losowe po uwzględnieniu zmiennych modelu); liczba obserwacji to liczba osób z co najmniej jednym zaobserwowanym wskaźnikiem modelu (w modelu wielogrupowym także ze znaną grupą; wiersze bez wartości grupy są pomijane z ostrzeżeniem) |
| Struktura średnich | wyrazy wolne i średnie latentne w składni lavaan (`x1 ~ 1`, `F ~ 1`); modele ze strukturą średnich działają we wszystkich estymatorach |
| MLR | największa wiarygodność z odpornymi błędami standardowymi Hubera i White'a i skalowaną statystyką testową Yuana i Bentlera (lavaan `estimator = "MLR"`), z brakami danych i bez nich |
| Porównanie grup | ekran, który w v1 był zapowiedzią, uruchamia teraz drabinę inwariancji pomiarowej między wartościami zmiennej grupującej: modele konfiguracyjny, metryczny, skalarny i ścisły dopasowywane kolejno; skalowane testy różnic Satorry i Bentlera (2001); sygnały ΔCFI, ΔRMSEA i ΔSRMR (Cheung i Rensvold, 2002; Chen, 2007); testy punktowe, które porządkują ograniczenia równości możliwe do uwolnienia (inwariancja częściowa, zapisywana w dzienniku decyzji); średnie latentne; kod w Pythonie i lavaan |
| Pakiet Pythona | silnik instaluje się poleceniem `pip install .` i ma wiersz poleceń, `semplex fit` i `semplex invariance`; to ten sam kod, który działa w przeglądarce |

`SEMplex_instruction.pdf` to instrukcja wersji 1.3, zachowana jako dokument archiwalny (moduł Porównanie grup jest tam zapowiedzią); wersja 2.0 jest opisana w tym README, w [krótkim przewodniku](docs/guide-v2.md) (po angielsku) i w `CHANGELOG.md`.

Drabina raportuje, ale nie wybiera poziomu. Progi zmian są umowne i zależą od liczby grup, liczebności grup i modelu (McNeish, 2026), więc ekran pokazuje statystyki zmian obok sygnałów, a decyzję zostawia badaczowi. Liczby są w sekcji Walidacja.

## Moduły

| Moduł | Co robi |
|---|---|
| Dane i czyszczenie | import CSV/TXT/TSV/XLSX z wykrywaniem kodowania (UTF-8, Windows-1250), separatora i znaku dziesiętnego; kody braków; pomijanie danych osobowych (e-mail, telefon, PESEL, imię i nazwisko); skale Likerta zapisane słowami; propozycje odwrócenia pozycji; nieuważni respondenci (longstring, czas, Mahalanobis); wzorce braków i test MCAR Little’a; definicje skal |
| Opisowe i testy | M, SD, skośność, kurtoza, mini-rozkłady; macierz korelacji Pearsona/Spearmana; test Mardii z wyborem estymatora; test t Welcha z g Hedgesa, ANOVA |
| Rzetelność i trafność | ω McDonalda (z jednoczynnikowej CFA) i α Cronbacha z CI Feldta lub bootstrap; analiza pozycji „bez tej pozycji”; CR, AVE, MSV, Fornell–Larcker, HTMT |
| EFA | korelacje polichoryczne lub Pearsona; KMO, Bartlett; minres, ML, PAF; rotacje oblimin, geomin, promax, varimax, quartimax; konsensus 9 kryteriów liczby czynników (m.in. analiza równoległa, MAP, Hull, BIC); stabilność ładunków z bootstrapu; podział próby EFA/CFA z ziarnem i warstwowaniem; model CFA z rozwiązania jednym przyciskiem |
| CFA | składnia lavaan z kontrolą identyfikowalności i strukturą średnich (`~ 1`); estymatory ML, MLM (Satorra-Bentler) i MLR (błędy standardowe Hubera i White'a, skalowany test Yuana i Bentlera); FIML przy brakach danych (v2.0); χ², CFI, TLI, RMSEA z 90% CI, SRMR z progami i źródłami; ładunki z CI (delta lub bootstrap); przypadki Heywooda; indeksy modyfikacji z propozycją „Dodaj”; porównanie modeli (skalowane Δχ² tylko przy potwierdzonym zagnieżdżeniu, te same zmienne i wiersze; ΔCFI, AIC, BIC); diagram ścieżek (SVG); kod Python i lavaan |
| SEM - edytor modelu | płótno modelu zsynchronizowane ze składnią w obie strony, przeciąganie zmiennych z danych, cofanie/ponawianie; ścieżki, R², efekty zdefiniowane (`:=`) z bootstrapem |
| Mediacja i moderacja | szablony PROCESS 4 (na zmiennych latentnych albo średnich), 7 i 14 (moderowana mediacja, ścieżka a albo b) oraz 1 (moderacja z obszarem Johnsona–Neymana); szablon 58 w wydaniu v1 |
| Porównanie grup (v2.0) | drabina inwariancji pomiarowej (konfiguracyjna, metryczna, skalarna, ścisła) między wartościami zmiennej grupującej, dla modeli CFA i SEM w składni lavaan; ML, MLM albo MLR z usuwaniem niepełnych przypadków lub FIML (MLM wymaga danych kompletnych: przy FIML silnik dopasowuje MLR, a wynik, kod i dziennik to zapisują); skalowane testy różnic χ² (Satorra i Bentler 2001); sygnały ΔCFI, ΔRMSEA, ΔSRMR ze źródłami; propozycje uwolnienia ograniczeń z testów punktowych, stosowane pojedynczo i zapisywane w dzienniku; średnie latentne; tabele dopasowania i parametrów; kod Pythona i lavaan z danymi analitycznymi |
| Porównanie podejść | ten sam efekt w 7 podejściach: średnie pozycji, wyniki czynnikowe, korekta Croona, pojedynczy wskaźnik z korektą α, SAM lokalny, przybliżenie ESEM (rotacja target), SEM łączny; przedziały bootstrap z liczbą odrzuconych losowań; wykres leśny, kolejne różnice (opisowo), sugestia heurystyczna i akapit do Metod (PL/EN) |
| Raport | sekcja Wyniki po polsku albo w APA 7 po angielsku z tabelami; eksport HTML, Word (.doc), druk/PDF |
| Dziennik decyzji | obsługiwane zmiany danych i modelu (odwrócenia, wykluczenia, skale, propozycje EFA, modyfikacje z MI, tryb braków w CFA, uwolnienia ograniczeń równości w drabinie inwariancji, uruchomienia EFA z ziarnem) z uzasadnieniem i skutkiem; notatki badacza; cofanie z listą modułów do przeliczenia; eksport CSV i JSON |

Moduły Moc i wielkość próby, PLS-SEM/IPMA/NCA (v1) i Modele wielopoziomowe (v2) mają w interfejsie ekran zapowiedzi, zgodnie ze specyfikacją wydań.

Wspólne dla wszystkich ekranów: przełącznik Prosty / Zaawansowany / Kod, paleta poleceń (Ctrl K), motyw jasny i ciemny, zadania w tle z postępem i anulowaniem, zapis i odczyt projektu `.sxp` (Ctrl S), inspektor przechodzący w szufladę poniżej 1280 px.

## Pakiet Pythona i wiersz poleceń

Silnik z `public/engine/semplex/` jest zwykłym pakietem Pythona (numpy, scipy, pandas; Python 3.10 lub nowszy), więc analizy z aplikacji można powtórzyć w skryptach i na serwerze:

```bash
pip install .                         # z katalogu głównego repozytorium; ".[xlsx]" dodaje wczytywanie Excela
semplex --version
semplex fit dane.csv --model model.lav --estimator MLR --missing fiml
semplex invariance dane.csv --model model.lav --group szkola --estimator MLR --missing fiml --json drabina.json
```

`model.lav` zawiera model w składni lavaan (`=~`, `~`, `~~`, `:=`, `~ 1`). `semplex invariance` wypisuje dopasowanie na każdym poziomie, statystyki zmian z sygnałami Chena i Cheunga-Rensvolda, kandydatów do uwolnienia z testów punktowych i średnie latentne, a pełny wynik zapisuje do JSON. W Pythonie: `from semplex import lik; res = lik.invariance(model, df, "szkola", estimator="MLR", missing="fiml")`. Pakiet nie jest opublikowany w PyPI; instaluje się go z repozytorium.

## Uruchomienie lokalne

Testowane z Node.js 20 (tak jak w CI). Testy interfejsu (`tools/ui-test.mjs`) nie działają w Node.js 24 z powodu przypisania `globalThis.navigator` w środowisku testowym.

```bash
npm install
npm run build          # → folder dist/
npx serve dist         # albo: python -m http.server 8080 -d dist
```

Otwórz wskazany adres (np. http://localhost:3000). Plik `dist/index.html` otwarty bezpośrednio z dysku (`file://`) nie zadziała, bo przeglądarki blokują wtedy wątki obliczeń - potrzebny jest dowolny serwer plików.

Tryb deweloperski z odświeżaniem: `npm run dev` (Vite).

## Publikacja na GitHub Pages

1. Utwórz repozytorium na GitHubie i wypchnij zawartość tego folderu (gałąź `main`).
2. W repozytorium: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. Każdy `push` do `main` uruchamia `.github/workflows/deploy.yml`: testy silnika (pytest), budowanie, test interfejsu i publikację. Aplikacja będzie pod adresem `https://<użytkownik>.github.io/<repozytorium>/`.

Aplikacja używa ścieżek względnych, więc działa w podfolderze repozytorium bez dodatkowej konfiguracji.

### Inny hosting

Netlify, Cloudflare Pages, Vercel: polecenie budowania `npm run build`, folder publikacji `dist`. Serwer uczelniany: skopiuj zawartość `dist/` do katalogu WWW. Serwer nie wykonuje żadnych obliczeń.

## Architektura

```
przeglądarka
├── interfejs React 18 + semplex-ui        src/ (ekrany w src/screens/)
│     └── klient silnika                   src/engine/client.js - kolejka wywołań, zadania liczone porcjami
└── wątek obliczeń (Web Worker)            public/engine/worker.js
      └── Pyodide 0.29.5 (CPython 3.13 w WebAssembly, z cdn.jsdelivr.net)
            └── silnik SEMplex (Python)    public/engine/semplex/
                  syntax.py    parser składni lavaan (=~, ~, ~~, :=, etykiety, wartości stałe)
                  sem.py       model RAM, ML z gradientem analitycznym, MLM (Satorra–Bentler), dopasowanie, MI, bootstrap
                  lik.py       wersja 2: struktura średnich, FIML, MLR (Yuan-Bentler), modele wielogrupowe, drabina inwariancji, testy punktowe
                  cli.py       wiersz poleceń (`semplex fit`, `semplex invariance`)
                  efa.py       korelacje polichoryczne, ekstrakcja, rotacje GPA, kryteria liczby czynników
                  data.py      import, typy, braki, dane osobowe, nieuważni, MCAR, EM
                  measure.py   opisowe, Mardia, testy grup, ω, α, CR, AVE, HTMT
                  bridge.py    porównanie 7 podejść
                  mediation.py szablony PROCESS 4, 7, 14 i 1
                  api.py       polecenia JSON wywoływane z interfejsu
```

Silnik jest zwykłym pakietem Pythona - ten sam kod można uruchomić poza przeglądarką (`sys.path.insert(0, "public/engine")`, potem `from semplex.sem import fit_model`); tak działa eksport kodu w aplikacji.

Budowanie (`tools/build.mjs`) używa esbuild-wasm w jednym procesie Node, bez binariów zależnych od systemu, więc wynik jest taki sam lokalnie i w GitHub Actions.

## Testy

| Polecenie | Co sprawdza |
|---|---|
| `npm run test:engine` | 58 testów. Wersja 2: zgodność z lavaan 0.7.2 dla FIML, MLR i inwariancji wielogrupowej (jedna grupa, 2 i 3 grupy, z brakami danych i bez), własności niewymagające wzorca (kolejność wierszy, etykiety grup, jednostki pomiaru, zdublowane dane, FIML = ML dla danych kompletnych), czytelne błędy dla danych nie do użycia, wiersz poleceń. Wersja 1: test różnicy χ² Satorry–Bentlera i diagnostyka współliniowości; zgodność z lavaan na zbiorach Holzinger–Swineford (CFA: χ² = 85,306, df = 24, CFI = 0,931, RMSEA = 0,092 [0,071; 0,114], SRMR = 0,065, ładunki i SE) i Political Democracy (SEM z kowariancjami reszt: χ² = 38,125, df = 35, ścieżki i SE); parser składni; EFA; ścieżkę API na danych przykładowych |
| `npm run test:ui` (oraz `SX_LANG=en`) | zbudowaną aplikację w happy-dom, w wersji polskiej albo angielskiej: import przykładu, wszystkie moduły i główne przyciski, szablony mediacji, raport PL/EN, decyzja i jej cofnięcie - na nagranych odpowiedziach silnika (`tests/fixtures/engine.json`) |
| `npm run test:wasm <folder_pyodide>` | prawdziwy `worker.js` z Pyodide w Node: wyniki w WebAssembly porównane z CPython (wymaga lokalnej kopii Pyodide 0.29.5 z kołami numpy, scipy, pandas); kontrole wersji 2 (MLR + FIML, drabina inwariancji, średnie latentne) porównują z `tests/fixtures/wasm_v2.json`, nagranym przez `python tools/record_wasm_v2.py` |
| `node tools/e2e-browser.mjs` (adres serwowanego folderu `dist` w `APP_URL`; zadanie CI `browser`) | zbudowaną aplikację w Chromium (Playwright): Pyodide uruchamia się na stronie, przykład jest importowany, drabina inwariancji z MLR i FIML jest uruchamiana przez interfejs i porównywana z `tests/fixtures/e2e_groups_v2.json`, nagranym przez `python tools/record_e2e_groups.py`; uruchamiane w ciągłej integracji przy każdym pushu; to samo zadanie uruchamia `tools/screenshots.mjs`, który zapisuje angielskie zrzuty ekranu porównania grup (syntetyczne dane trzygrupowe, MLR i FIML) jako artefakt CI |

Czasy w WebAssembly (Node 20, Pyodide 0.29.5 z numpy 2.2.5 i scipy 1.14.1 z plików lokalnych, dane przykładowe N = 512; wersja 2 mierzona na nieobciążonej maszynie z 8 wątkami): drabina inwariancji z MLR i FIML (cztery poziomy, dwie grupy, 12 wskaźników) trwa 21,5 s w WebAssembly i 13,5 s w CPython; jedna CFA z MLR i FIML 1,9 s; wyniki w WebAssembly różnią się od CPython o co najwyżej 5,4·10⁻¹¹ (błędy standardowe) w kontrolach wersji 2. Czasy wersji 1: start silnika ok. 25 s (w przeglądarce dochodzi pierwsze pobranie ok. 25 MB, kolejne uruchomienia korzystają z pamięci podręcznej), CFA 0,1 s, EFA z konsensusem 2,3 s, bootstrap CFA ok. 0,06 s na próbę, porównanie podejść ok. 0,2 s na próbę bootstrap.

## Walidacja (validation)

Folder `validation/` odtwarza wyniki walidacji opisane w artykule o SEMplex.

| Skrypt | Co robi |
|---|---|
| `Rscript validation/lavaan_reference.R` | pobiera dane ECSI (`satisfaction`, N = 250 klientów banku, 27 wskaźników; pakiet cSEM 0.7.1 z CRAN, GPL-3 - dane nie są przechowywane w repozytorium) i liczy wartości referencyjne w lavaan 0.7-2, semTools 0.5-9 i psych 2.6.9 |
| `Rscript validation/lavaan_definitions.R` | wartości referencyjne dla definicji stosowanych w SEMplex (ω z jednoczynnikowej CFA, AVE Fornella–Larckera, HTMT w wersji oryginalnej, analiza równoległa na składowych) oraz test różnicy χ² Satorry–Bentlera (2001) |
| `python validation/semplex_vs_lavaan.py` | porównuje 1988 wielkości (dopasowanie, oszacowania, błędy standardowe, standaryzowane SE i granice 95% CI, MI, R², ładunki EFA, rzetelność, podejścia porównawcze); kończy się błędem, gdy któremuś parametrowi referencyjnemu brak odpowiednika, wartość nie jest skończona albo różnica (dla wartości p - bezwzględna) przekracza 10⁻⁴ → `validation/results/agreement.csv` |
| `python validation/monte_carlo.py 500` | badanie symulacyjne modelu z zarządzania zasobami ludzkimi (autonomia → zaangażowanie → wypalenie → intencja odejścia; pozycje Likerta 1–7; N = 150, 300, 600; 500 replikacji) → `validation/results/monte_carlo_summary.csv` |
| `python validation/ecsi_case_study.py` (oraz `--zero-missing`) | odtwarza wszystkie liczby studium przypadku ECSI z artykułu (z sumą SHA-256 pliku danych i wersjami środowiska w wyniku) oraz analizę wrażliwości z dodatkową kowariancją val2 ~~ val3; wariant `--zero-missing` to analiza wrażliwości, w której odpowiedź 0 traktowana jest jako brak (znaczenie 0 nie jest udokumentowane w cSEM ani plspm) |

Wynik: największa znormalizowana różnica, liczona jako |SEMplex − referencja| / max(1, |referencja|), wynosi 3,3·10⁻⁵; w symulacji obciążenie standaryzowanych ścieżek SEM nie przekracza 6,0% (N = 150), a pokrycie 95% przedziałów Walda mieści się w zakresie 91,8–96,2%.

*English:* `validation/` reproduces the agreement study against lavaan, semTools and psych on the ECSI customer-satisfaction data and the Monte Carlo recovery study reported in the SEMplex software paper.

### Wersja 2.0

| Skrypt | Co robi |
|---|---|
| `Rscript validation/v2/lavaan_reference_v2.R` | wartości referencyjne z lavaan 0.7.2 dla FIML, MLR i modeli wielogrupowych na danych Holzinger-Swineford (dwie szkoły), na tych samych danych z losowo dodanymi brakami i na syntetycznym zbiorze z trzema grupami; zapisuje `tests/fixtures/lavaan_v2.json` (skrypt ładuje semTools 0.5.9, ale żadna wartość referencyjna z niego nie pochodzi) |
| `Rscript validation/v2/lavaan_reference_score_hs.R` | wartości referencyjne `lavTestScore` dla modelu skalarnego Holzinger-Swineford (dane kompletne, ML); zapisuje `tests/fixtures/lavaan_v2_score_hs.json`, używane w 15 porównaniach testów punktowych |
| `python validation/v2/semplex_vs_lavaan_v2.py` | dopasowuje każdy przypadek ponownie i porównuje 8 214 wielkości (miary dopasowania, oszacowania z wyrazami wolnymi i średnimi latentnymi, błędy standardowe, oszacowania standaryzowane, testy różnic χ², testy punktowe) → `validation/v2/results/agreement_v2.json` |
| `python validation/v2/fiml_monte_carlo.py` | FIML wobec usuwania niepełnych przypadków, model dwuczynnikowy ze ścieżką strukturalną (β = 0,40), N = 300, 500 replikacji, MCAR i MAR przy 15% i 40% (porcje liczone jako osobne procesy, patrz nagłówek skryptu) |
| `python validation/v2/ladder_monte_carlo.py run 500 <porcja> <porcje>` i `... merge 500` | błąd I rodzaju i moc kroków drabiny inwariancji oraz wskazywanie różniącego się parametru przez testy punktowe; 7 scenariuszy x 500 replikacji, MLR, dane kompletne |
| `Rscript validation/v2/bfi_example.R`, potem `python validation/v2/bfi_example.py` | inwariancja Neurotyczności i Ugodowości względem płci w `psych::bfi` (N = 2 800, z brakami) z FIML i z usuwaniem niepełnych przypadków; dane są czytane z zainstalowanego pakietu psych i nie są przechowywane w repozytorium |

Wyniki (lavaan 0.7.2): największa znormalizowana różnica w 8 214 wielkościach wynosi 2,8·10⁻⁵ (mediana 1,1·10⁻⁷); porównanie z `lavTestScore` ograniczono do danych kompletnych, ponieważ lavaan liczy test punktowy z informacją oczekiwaną, a SEMplex przy FIML i MLR z informacją obserwowaną. **Monte Carlo dla FIML** (N = 300, 500 replikacji, cztery z ośmiu wskaźników z brakami, docelowy odsetek braków 15% lub 40%; obie metody na tych samych danych z brakami): przy brakach MAR 15% względne obciążenie standaryzowanej ścieżki wynosi -11,7% po usunięciu niepełnych przypadków i -0,7% z FIML (pokrycie przedziału 95%: 92,8% i 94,4%; dane kompletne: -0,7%, 94,0%); przy 40% -21,2% i -0,8% (90,3% i 95,0%). Przy MCAR obciążenie wynosi -0,4% i -0,8% przy 15% oraz -2,5% i -0,8% przy 40%; przy 40% usuwanie niepełnych przypadków zostawia średnio 38,8 respondenta, a odchylenie standardowe oszacowania wynosi 0,183 wobec 0,063. Obciążenie, odchylenie standardowe i pokrycie liczono dla zachowanych dopasowań: wykluczono 16 z 500 dopasowań listwise przy MCAR 40% (1 bez zbieżności, 15 przypadków Heywooda) i 7 z 500 przy MAR 40% (przypadki Heywooda), a dopasowań FIML nie wykluczono żadnego (zapisy replikacji: `validation/v2/results/mc_fiml_raw.json`). **Monte Carlo dla drabiny** (dwie grupy, MLR, dane kompletne, 7 scenariuszy x 500 replikacji): w trzech scenariuszach bez wprowadzonej różnicy skalowany test różnicy χ² odrzucał przy α = 0,05 w 5,6% do 8,6% replikacji (najwyżej, 43 z 500, w kroku ścisłym przy 300 + 100 respondentach; błąd standardowy Monte Carlo wynosi ok. 1 punkt procentowy), a reguła ΔCFI ≤ -0,010 była spełniona w co najwyżej 1,6% przy 200 respondentach w grupie i w 4,8% do 8,2% przy 100. Przy przesunięciu jednego wyrazu wolnego o 0,30 skalowany test odrzucał w 83,0% (200 + 200) i 98,8% (400 + 400) replikacji, a reguła ΔCFI była spełniona w 48,6% i 58,0%; przy obniżeniu jednego ładunku o 0,20 odpowiednio 42,8% i 67,8% (test skalowany) oraz 16,6% i 4,4% (reguła ΔCFI). Testy punktowe stawiały wprowadzone ograniczenie na pierwszym miejscu w 74,2% (ładunek, 200 + 200), 91,0% (ładunek, 400 + 400), 94,8% (wyraz wolny, 200 + 200) i 99,8% (wyraz wolny, 400 + 400) replikacji; kandydaci są porządkowani w każdej replikacji, natomiast aplikacja pokazuje propozycje tylko dla kroków oznaczonych lub istotnych (ładunek, 200 + 200: 214 z 500 kroków, wprowadzony ładunek na pierwszym miejscu w 184 z nich). Wszystkie 3 500 drabin (14 000 dopasowań) zgłosiło zbieżność i żadnego przypadku Heywooda (`validation/v2/results/mc_ladder.json`). **Przykład `psych::bfi`** (N = 2 800, 182 respondentów z brakami, binarna zmienna `gender` ze zbioru): z FIML i z usuwaniem niepełnych przypadków (2 618 respondentów) skalowany test różnicy nie odrzuca kroku metrycznego, odrzuca skalarny i ścisły, a reguła ΔCFI oznacza tylko krok skalarny (ΔCFI = -0,025). Model konfiguracyjny dopasowuje się słabo (skalowane CFI = 0,898, skalowane RMSEA = 0,081), więc przykład pokazuje zgodność liczbową i działanie procedury, a nie merytoryczny dowód o kwestionariuszu BFI; test punktowy w obu analizach stawia na pierwszym miejscu wyraz wolny pozycji N5 w kroku skalarnym.

## Dane przykładowe

`public/samples/lojalnosc_2026.csv` - syntetyczny zbiór „Lojalność klientów 2026” (N = 524, 18 pozycji Likerta, skale SAT, LOY, TRU, VAL, pozycja odwrócona Q6, pozycja z ładunkiem krzyżowym Q16, 12 nieuważnych respondentów, kolumna e-mail do pokazania ochrony danych osobowych). Generator: `python tools/make_sample.py` (ziarno 2026).

## Ograniczenia tego wydania

Względem specyfikacji (`specyfikacja-semplex.md`) świadomie odłożono:

- **Estymatory:** dostępne ML, MLM (Satorra-Bentler) i od wersji 2.0 MLR. WLSMV dla danych porządkowych nie jest zaimplementowane; pozycje Likerta są traktowane jako ilościowe, a zalecany jest MLM albo MLR.
- **Braki danych:** domyślnie przypadki kompletne (listwise); od wersji 2.0 FIML jest dostępny w CFA, SEM i porównaniu grup i zakłada braki losowe po uwzględnieniu zmiennych modelu (nie da się tego sprawdzić na danych i FIML nie pomaga przy brakach nielosowych). Indeksy modyfikacji nie są dostępne przy FIML. Starszy tryb „EM (kowariancja)” w module CFA to nie FIML; błędy standardowe i testy w tym trybie nie zostały zwalidowane, więc traktuj je ostrożnie. Test Little’a pozostaje w module danych.
- **Struktura średnich i ograniczenia:** wyrazy wolne i średnie latentne (`~ 1`) są obsługiwane od wersji 2.0, razem z ograniczeniami równości, które drabina inwariancji nakłada między grupami. Własne ograniczenia równości i nierówności (`==`, `<`, `>`) w składni modelu są nadal pomijane z ostrzeżeniem.
- **Porównanie grup:** drabina porównuje do 12 grup zmiennej grupującej na wskaźnikach ilościowych (Likert traktowany jako ilościowy). Podaje statystyki zmian i propozycje z testów punktowych, ale nie wybiera poziomu inwariancji; sygnały ΔCFI, ΔRMSEA i ΔSRMR są umowne, a wyniki Monte Carlo powyżej pokazują, że sygnał ΔCFI jest znacznie mniej czuły niż skalowany test różnicy χ². Uwalnianie parametrów po obejrzeniu danych ma charakter eksploracyjny. Średnie latentne mają sens dopiero przy inwariancji skalarnej (przynajmniej częściowej). Wskaźniki porządkowe, więcej niż jeden poziom zagnieżdżenia i dane wielopoziomowe są poza zakresem.
- **ESEM** w porównaniu podejść to rotacja target rozwiązania EFA z efektem z macierzy Φ (bez pełnej estymacji błędów ESEM); przedziały daje bootstrap.
- **Pliki SPSS, Stata, SAS** - wydanie v1; zapisz dane jako CSV albo XLSX.
- **Pierwsze uruchomienie** wymaga internetu: przeglądarka pobiera Pyodide i pakiety (ok. 25 MB) z cdn.jsdelivr.net, potem korzysta z pamięci podręcznej. Obsługa XLSX doinstalowuje openpyxl z PyPI przy pierwszym pliku Excel.

## Prywatność

Plik czyta przeglądarka, a silnik liczy w wątku tej samej karty. Sieć służy tylko do pobrania środowiska Python. Kolumny z danymi osobowymi są domyślnie pomijane przy imporcie. Plik projektu `.sxp` domyślnie nie zawiera kolumn pominiętych przy imporcie, ale zawiera pozostałe odpowiedzi - przechowuj go jak same dane.

## Licencja i autor

MIT (implementacja od zera, bez kodu lavaan). Sebastian Matysik, Uniwersytet Szczeciński, Instytut Zarządzania, Szkoła Doktorska · ORCID [0009-0002-7264-0501](https://orcid.org/0009-0002-7264-0501).

React i React DOM - MIT, © Meta Platforms, Inc. Pyodide - MPL 2.0.
