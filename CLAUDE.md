# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.
`AGENTS.md` to symlink do tego pliku (dla Codexa) — edytuj wyłącznie `CLAUDE.md`.

## Czym jest ten projekt

Projekt inżynierii danych: pobieranie danych z API (głównie REST) w Pythonie i ładowanie ich
do BigQuery. Każde źródło to osobny, niezależny pipeline we własnym folderze.

Cel: mechanizmy ingestu na realnych i realistycznych źródłach — limity API, paginacja,
uwierzytelnianie, ponowienia, idempotentny zapis. Kod bez komentarzy, docstring jednozdaniowy;
mechanizm i powody decyzji opisują README folderów i `docs/`.

Kierunek: dane analityka internetowego połączone z danymi biznesowymi (lead-to-cash): pogoda z Open-Meteo,
GA4 i Search Console z pmdata.pl (prawdziwe), CRM HubSpot (konto testowe, dane syntetyczne), ERP Odoo (lokalnie w Dockerze,
dane syntetyczne), model w dbt. Repo może stać się publiczne:
żadnych określeń charakteru projektu (nauka, hobby), odniesień do szukania pracy, ogłoszeń ani nazw firm w plikach repo.
Google Ads API i wątek ad-tech (GAM, SSP, Prebid) — świadomie poza zakresem.
Złączenie GA4 z CRM jest na agregatach `data × źródło` (Data API nie ma użytkowników, strona nie ma formularza);
syntetyczne leady dostają źródło według proporcji źródeł z GA4 i wolumen z kliknięć w kontakt.

## Plan i stan

**WSTRZYMANY od 2026-12-25 — to pauza, nie zamknięcie.** Repo zostaje publiczne i będzie rozbudowywane. Wyłączone celowo: workflowy `pipeline.yml`, `ci.yml` i `dbt-docs.yml`,
alerty Dependabota, Issues, konto usługi `slack-reader`, workflow 030 w n8n, kontenery Airflow i Odoo. Puste albo brakujące tabele w BigQuery i wygasłe konto testowe HubSpot to oczekiwany skutek pauzy:
nie naprawiaj ich i niczego nie włączaj bez prośby Piotra. „Przywróć projekt” = sekcja [„Przywrócenie”](#przywrócenie) od początku do końca. Praca nad kodem i dokumentacją nie wymaga przywracania;
po pushu nic się nie uruchamia, więc `uv run mypy` i `uv run pytest` odpal lokalnie, a zmiana w `model/` trafi na dbt Docs dopiero po włączeniu `dbt-docs.yml`.

Źródłem prawdy jest tabela „Połączenia” w `README.md` (etap ze statusem, system z folderem, dane i dostęp, mechanizm).
Stan na 2026-12-11: etapy 1 (`nbp/`), 2 (`weather/`), 3 (`ga4/`, usługa 539646739), 4 (`search_console/`, `sc-domain:pmdata.pl`), 5 (`hubspot/`, konto testowe HubSpot: kontakty i deale), 6 (`odoo/`, Odoo 20 lokalnie w Dockerze: faktury i płatności), 7 (`model/`, dbt: staging → intermediate → marty), 8 (`holidays/`, Nager.Date v4: święta w Polsce → `is_holiday` w `dim_date`) 9 (`sitemap/`, sitemapa pmdata.pl + daty z JSON-LD stron) 10 (`airflow/`, Airflow 3.4 lokalnie w Dockerze: DAG `pipeline` = `pipeline.yml`) i 11 (`slack/`, n8n + Slack: AI Agent pisze SQL na martach `dw_prod`, model `openai/gpt-oss-120b` z OpenRouter; pytania o kanały i dni liczy z `fct_source_daily`; workflow wyłączony poza pokazem, wyniki w `slack/testy-odpowiedzi.md`) działają.
Etap 7 ma `fct_leads`, `fct_traffic_daily`, `fct_payments` (wpłata po dniu wpłaty, metryka `received_amount`; suma zgodna z `fct_leads.paid_amount`) i `fct_source_daily` (dzień × źródło z zerami w dniach bez zdarzeń, bez leadów testowych; wygrane po dniu leada `won_*` i po dniu zamknięcia `closed_won_*` — te drugie w raporcie dnia; czyta go bot w Slacku i alerty) na wspólnych `dim_date` (z pogodą) i `dim_source`; faktury w EUR przelicza na PLN `int_invoices_converted_to_pln` (kurs NBP z ostatniego dnia notowań przed fakturą); `int_search_pages_with_articles` łączy `search_pages_daily` z sitemapą po adresie kanonicznym.
Kolejność dalszych etapów (decyzja 2026-11-27): model semantyczny dbt (lokalnie) — zrobiony 2026-11-29 (metryki, encje `lead` i `source`, ratio; komendy `mf` w `model/README.md`; `fct_payments` i `saved_queries` dodane 2026-12-02) → orkiestracja w Airflow (Docker na Macu) — zrobiona 2026-12-01 → powrót do GitHub Actions → pytania o dane przez Slack + n8n — zrobione 2026-12-02 → alerty w Slacku — zrobione 2026-12-03 (job `alert` w `pipeline.yml`: raport dnia z `fct_source_daily` albo alarm o nieudanych jobach, Incoming Webhook, `slack/alert.py`; 2026-12-04 to samo jako zadanie `alert` w DAG-u Airflow, Variable `SLACK_WEBHOOK_URL`). dbt Cloud odrzucony — uzasadnienie w `docs/orkiestracja.md`.
Kontrola typów (decyzja 2026-12-08): `mypy` bez `--strict` w jobie `tests` (konfiguracja w `pyproject.toml`, bez testów), bo żaden test nie woła `main()` i błędna sygnatura `replace_date_range` wychodziłaby dopiero w nocnym `pipeline.yml`. `--strict` odrzucony: 64 uwagi formalne (`list[dict]` → `dict[str, Any]`) przy tych samych 5 realnych błędach; ewentualnie per moduł (`common/`) przez `[[tool.mypy.overrides]]`. Pydantic odrzucony: zły typ w JSON-ie z API zatrzymuje load job do BigQuery (`max_bad_records` = 0) przed przepisaniem tabeli docelowej, a pola nullable łapią `REQUIRED` i testy `not_null` w dbt; wróci, gdy trzeba będzie odrzucać pojedyncze rekordy zamiast padać całym ingestem.
Ingest Odoo działa tylko lokalnie — poza `pipeline.yml`. Znana luka w `nbp/`: `--lookback-days` nie sprawdza
`MAX(effective_date)`, więc po przerwie dłuższej niż lookback trzeba podać `--start`.
Automatyzacja: workflow `.github/workflows/pipeline.yml` (cron 1:41 Europe/Warsaw + `workflow_dispatch`, osobno od `ci.yml`),
ingesty jako `strategy.matrix` z `fail-fast: false`, HubSpot osobnym jobem `hubspot` po `generate-leads` (wczorajsze leady w tym samym przebiegu); job `dbt` (`needs: [ingest, hubspot]`) robi `dbt build --target prod` i `dbt source freshness`; job `alert` (po wszystkich, `!cancelled()`) wysyła raport albo alarm na Slack. Uzasadnienie wariantu
w `docs/orkiestracja.md` (matrix / osobny job na źródło / jeden job z krokami / osobny workflow na źródło / Airflow). Warunek matrix: każdy `<system>/ingest.py`
ma wspólny interfejs CLI z `common/cli.py` (`--project`, `--start`/`--lookback-days`, `--end`, `--dataset`).

Sprzątanie po zakończeniu projektu (konto HubSpot jest tymczasowe) — przypomnij Piotrowi:
1. `npm uninstall -g @hubspot/cli` i usunięcie `~/.hscli/` (osobisty klucz dostępu CLI).
2. Usunięcie `.env` z tokenem, sekretu `HUBSPOT_ACCESS_TOKEN` w GitHub, konta testowego, projektu aplikacji i klucza osobistego w HubSpot.
3. Usunięcie reguły `Bash(uv run --env-file .env --env-file gcp.env python -m hubspot.*)` z `.claude/settings.local.json` — przywraca blokadę
   uruchamiania przez Claude Code kodu, który czyta tokeny z `.env`.
4. Odoo: `docker compose -f odoo/docker-compose.yml down -v` (tylko projekt `api-ingestion-lab-odoo`, n8n w Dockerze zostaje), usunięcie `ODOO_API_KEY` z `.env`
   i reguły `Bash(uv run --env-file .env --env-file gcp.env python -m odoo.*)` z `.claude/settings.local.json`.
5. Airflow: `docker compose down -v --rmi all` z folderu `airflow/` (projekt `api-ingestion-lab-airflow`), usunięcie `airflow/.env` i katalogu ADC
   `~/.config/gcloud-api-ingestion-lab` (oraz `gcp.env`), gdy repo nie będzie już uruchamiane.
6. Slack + n8n — tylko na wyraźną decyzję Piotra (decyzja 2026-12-02: zostaje do pokazu na żywo, kroki w `slack/README.md`): usunięcie workflowu 030 i credentiali „Slack lab bot”, „BigQuery slack-reader”, „OpenRouter account” w n8n, konta usługi `slack-reader`
   (z wpisem `READER` w liście dostępu `dw_prod`), aplikacji „Dane pmdata” w Slacku (z Incoming Webhookiem) i klucza OpenRouter, sekretu `SLACK_WEBHOOK_URL` w GitHub, joba `alert` w `pipeline.yml` i zadania `alert` w `airflow/dags/pipeline.py`.

Docker Airflow i Odoo przed końcem projektu (zwolnienie dysku, decyzja Piotra 2026-12-01 — prowadź go krok po kroku, robi to pierwszy raz):
- `docker compose stop` w folderze `airflow/` albo `docker compose -f odoo/docker-compose.yml stop` — zwalnia RAM, dane i obrazy zostają; `start` przywraca stan.
- `down --rmi all` bez `-v` — usuwa kontenery i obrazy (Airflow ~4,1 GB, Odoo ~4,3 GB), zostawia wolumeny z bazami (~0,3 GB): po `up` Docker pobiera obrazy, a token HubSpot i webhook Slacka w Variables, klucz API i faktury Odoo zostają.
- `down -v --rmi all` — usuwa też bazy: przy powrocie Variables `HUBSPOT_ACCESS_TOKEN` i `SLACK_WEBHOOK_URL` w Airflow i klucz API Odoo trzeba utworzyć od nowa (dane w BigQuery zostają).
- Nigdy `docker system prune` ani komend na wszystkie kontenery — obok działa n8n (`n8n-runtime`).

Lokalne środowiska (uruchamiane tylko, gdy potrzebne), wszystkie tylko na `127.0.0.1`:
1. Docker Desktop włączony.
2. n8n: `cd /Users/p/Documents/dev/n8n-runtime && docker compose up -d` → http://localhost:5678; workflow 030 (bot Slack) włącza **Publish**, wyłącza **Unpublish** — pełny przebieg pokazu w `slack/README.md` („Pokaz na żywo”).
3. Airflow: `cd /Users/p/Documents/dev/api-ingestion-lab/airflow && docker compose up -d` → http://localhost:8080 (konto `airflow` / `airflow`); DAG `pipeline` zapauzowany — przebieg przyciskiem **Trigger** (ok. 2 min, na końcu raport na `#dane`). Odpauzowanie dubluje nocny raport z `pipeline.yml`.
4. Odoo (tylko do ingestu faktur): `cd /Users/p/Documents/dev/api-ingestion-lab && docker compose -f odoo/docker-compose.yml up -d` → http://localhost:8069 (`odoo/README.md`).
5. Po pracy: `docker compose stop` w `airflow/` i `docker compose -f odoo/docker-compose.yml stop` (n8n: `docker compose stop` w `n8n-runtime`) — dane i obrazy zostają.

## Przywrócenie

Kolejność ma znaczenie: harmonogram włączasz na końcu, bo przebieg na pustych tabelach pada i wysyła mail. Komendy z korzenia repo. Ingesty są idempotentne, więc krok można powtórzyć.
Terminy: `raw_odoo` wygasa 2027-01-18, pozostałe główne tabele 2027-02-23, konto testowe HubSpot ok. 2027-03-25 (90 dni bez wywołań API).

1. **Kod:** `uv sync --frozen && uv run mypy && uv run pytest` → bez błędów (2026-12-25: 49 testów).
2. **Poświadczenia GCP:** `CLOUDSDK_CONFIG=~/.config/gcloud-api-ingestion-lab gcloud auth application-default print-access-token > /dev/null && echo OK`.
   Błąd → Piotr loguje się wg kroku 7 w `docs/konfiguracja.md` (przeglądarka). WIF dla GitHub Actions nie wymaga odnowienia.
3. **Źródła bez tokenów, pełny zakres** (sprawdzone 2026-12-25 na osobnym datasecie, każde poniżej 1,5 minuty; można równolegle):
   ```bash
   uv run --env-file gcp.env python -m nbp.ingest --project api-ingestion-lab-bq --start 2025-01-01                                   # 16 251 wierszy
   uv run --env-file gcp.env python -m weather.ingest --project api-ingestion-lab-bq --start 2025-01-01                               # 3 620
   uv run --env-file gcp.env python -m holidays.ingest --project api-ingestion-lab-bq --start 2025-01-01                              # 28
   uv run --env-file gcp.env python -m ga4.ingest --project api-ingestion-lab-bq --start 2025-01-01 --property 539646739              # 224 i 57
   uv run --env-file gcp.env python -m search_console.ingest --project api-ingestion-lab-bq --start 2025-01-01 --site sc-domain:pmdata.pl  # 466 i 1 141
   uv run --env-file gcp.env python -m sitemap.ingest --project api-ingestion-lab-bq --lookback-days 7                 # 145
   ```
   Liczby to stan z 2026-12-25; później mają być większe, poza Search Console (API trzyma 16 miesięcy, starsze dni przepadają).
4. **HubSpot** (po kroku 3, generator czyta `raw_ga4`): `uv run --env-file .env --env-file gcp.env python -m hubspot.generate --project api-ingestion-lab-bq --start 2025-01-01`,
   potem `hubspot.ingest` z `--lookback-days 7`. Błąd 401 albo wygasłe konto → Piotr zakłada nowe konto testowe i wpisuje token do `.env` i sekretu GitHub (`hubspot/README.md`, kroki 1–6).
   Przybędzie leadów: pełny backfill GA4 dodaje 14 wierszy zdarzenia `chat_open` od 2026-09-09, których nie było w `raw_ga4` przed pauzą. Liczby w README, filmie i `slack/testy-odpowiedzi.md` są sprzed tej zmiany.
5. **Odoo** (po kroku 4, faktury powstają z wygranych deali): `docker compose -f odoo/docker-compose.yml up -d`, potem z obydwoma `--env-file` jak wyżej `odoo.generate --start 2025-01-01` i `odoo.ingest --lookback-days 7`.
   Bez wolumenu (po `down -v`) najpierw kroki 2–3 z `odoo/README.md`; klucz API wpisuje Piotr.
6. **Model:** `cd model && uv run --env-file ../gcp.env --group dbt dbt deps && uv run --env-file ../gcp.env --group dbt dbt build` → bez błędów (158 testów i modeli 2026-12-23), zapis do `dw_dev`.
7. **Workflowy:** `gh workflow enable ci.yml && gh workflow enable dbt-docs.yml && gh workflow enable pipeline.yml && gh workflow run pipeline.yml`, potem `gh run list --workflow pipeline.yml`
   → `success` i raport na `#dane`. Brak raportu → nowy Incoming Webhook i sekret `SLACK_WEBHOOK_URL` (`slack/README.md`, „Alerty”). Od tej chwili działa harmonogram i maile o awariach.
8. **Reszta, jeśli potrzebna:** alerty Dependabota `gh api -X PUT repos/pmackowka/api-ingestion-lab/vulnerability-alerts`; Issues `gh repo edit --enable-issues`;
   bot: `gcloud iam service-accounts enable slack-reader@api-ingestion-lab-bq.iam.gserviceaccount.com --project=api-ingestion-lab-bq` i `slack/README.md` („Pokaz na żywo”).
9. **Dokumentacja:** usuń akapit „WSTRZYMANY” wyżej i zdania o wstrzymanym harmonogramie w `README.md`, `docs/konfiguracja.md` i `slack/README.md`.

Ponowna pauza: `gh workflow disable` dla trzech workflowów i `gcloud iam service-accounts disable` dla `slack-reader`.

## Struktura

- `README.md` — indeks połączeń, warstwy danych (bronze/silver/gold → datasety i foldery dbt), wspólny przepływ zapisu (strategie ładowania).
  Zasada: to, co dotyczy wszystkich źródeł, idzie do głównego README; to, co specyficzne dla źródła — do README folderu.
- `<system>/` — jeden folder na źródło, będący pakietem: `__init__.py`, `ingest.py`, `test_ingest.py`, `README.md`.
  Testy importują `from <system>.ingest import ...` — bez `__init__.py` dwa pliki `test_ingest.py`
  w różnych folderach wywracają pytest (`import file mismatch`).
- `<system>/README.md` — przykładowe uruchomienia, źródło i jego sprawdzone zachowanie,
  jak działa jedno uruchomienie (diagram), schemat tabeli docelowej, strategia ładowania i jej uzasadnienie.
- `common/` — kod wspólny dla źródeł: `bigquery.py` (zapis z podmianą zakresu), `cli.py` (interfejs CLI),
  `http.py` (sesja z tokenem z ADC i ponowieniami dla API Google).
  Wydzielony przy trzecim źródle. Dlatego skrypty uruchamia się jako moduły: `python -m <system>.ingest`
  (`python <system>/ingest.py` nie widzi pakietu `common`).
- `.github/workflows/pipeline.yml` — codzienny ingest wszystkich źródeł; poświadczenia przez Workload Identity Federation
  (pula `github`, dostawca `api-ingestion-lab` wpuszcza tylko to repo) → konto `ingest-runner`. Konfiguracja w `docs/konfiguracja.md`.
- `airflow/` — Airflow lokalnie (projekt compose `api-ingestion-lab-airflow` z `name:` w pliku, osobno od n8n i Odoo): `docker-compose.yaml` z montowaniem repo i ADC, `dags/pipeline.py`; uruchomienie i porównanie z `pipeline.yml` w `airflow/README.md`.
- `slack/` — bot Slack w n8n (instancja z repo `n8n-runtime`) i alerty z GitHub Actions i Airflow: `alert.py` + `test_alert.py` (raport dnia i alarm pipeline przez Incoming Webhook), `workflow.json` (eksport bez identyfikatorów), `README.md` (konfiguracja i uruchomienie), `testy-odpowiedzi.md` (pytania, wzorce, wyniki przed i po zmianach promptu).
- `docs/` — dokumenty przekrojowe: `konfiguracja.md` (wspólne środowisko GCP i WIF dla GitHub Actions), `orkiestracja.md` (porównanie wariantów orkiestracji i platform do uruchamiania ingestu), `warstwa-semantyczna.md` (dbt Semantic Layer a Apache Ossie). `diagramy-uml.md` (diagram klas z kluczami łączącymi źródła i szczegółowe diagramy sekwencji). W korzeniu `uml-diagram.md` (jeden diagram sekwencji całego projektu, tylko notacja UML) i `bpmn-diagram.bpmn` z podglądem `bpmn-diagram.svg`; diagramy spoza UML na dole `README.md`.
- `pyproject.toml` + `uv.lock` — jedno środowisko dla wszystkich folderów (świadomie, bez osobnych projektów).
- `.github/workflows/ci.yml` — job `tests`: `uv sync --frozen` + `uv run mypy` + `uv run pytest`, bez dostępu do GCP; job `dbt-unit-tests`: WIF jak w `pipeline.yml`, `dbt deps` + puste modele-rodzice (`dbt run --select "+test_type:unit" --empty`) i unit testy dbt (`--select "test_type:unit"`) na targecie `ci` (dataset `dw_ci`), bo wykonują się w BigQuery.
- `.github/workflows/dbt-docs.yml` — po pushu zmieniającym `model/**` (i `workflow_dispatch`): `dbt docs generate --target prod --no-send-anonymous-usage-stats --output-dir site` bez dostępu do GCP → GitHub Pages (https://pmackowka.github.io/api-ingestion-lab/). dbt 2.0 generuje katalog (`index.html`, `assets/`, parquet w `info_schema/`), nie `static_index.html` jak 1.x; flaga wyłącza telemetrię w przeglądarkach odwiedzających. Strona startowa: blok `__overview__` w `model/models/overview.md`; zepsuty blok daje tylko ostrzeżenie, a strona wraca do domyślnego „Welcome!”.

## Komendy

```bash
uv sync                                                            # zależności
uv run mypy                                                        # kontrola typów (to samo co CI)
uv run pytest                                                      # wszystkie testy (to samo co CI)
uv run pytest nbp                                                  # testy jednego folderu
uv run --env-file gcp.env python -m nbp.ingest --project api-ingestion-lab-bq --start 2025-01-01   # backfill NBP
uv run --env-file gcp.env python -m nbp.ingest --project api-ingestion-lab-bq --lookback-days 7     # przyrost NBP
uv run --env-file gcp.env python -m weather.ingest --project api-ingestion-lab-bq --lookback-days 7 # przyrost pogody
```

Zmiana zależności → commit razem z `uv.lock` (CI leci na `--frozen`).

## Środowisko GCP

- Projekt: `api-ingestion-lab-bq`, **sandbox BigQuery bez billingu**. Konsekwencje:
  - brak DML (`MERGE`, `INSERT`, `UPDATE`, `DELETE`) — idempotencję robimy, przepisując tabelę
    docelową przez `CREATE OR REPLACE TABLE … AS SELECT` (`common/bigquery.py`);
  - tabele wygasają 60 dni od utworzenia; odnawia je tylko `CREATE OR REPLACE TABLE`, nie `WRITE_TRUNCATE*` (sprawdzone 2026-12-25) — po wygaśnięciu ingest uruchamia się ponownie z pełnym zakresem.
- Poświadczenia: ADC z podszywaniem się pod konto usługi `ingest-runner` (bez pliku z kluczem), zakresy
  `cloud-platform` + `analytics.readonly` + `webmasters.readonly`; konfiguracja w `docs/konfiguracja.md`.
  Konto usługi ma w projekcie tylko `bigquery.dataEditor`, `bigquery.jobUser` i `bigquery.readSessionUser` (dbt v2), w GA4 rolę Widz, w Search Console uprawnienie Ograniczone.
- Datasety surowe mają prefiks `raw_` (np. `raw_nbp`) i lokalizację **EU** (`LOCATION` w `common/bigquery.py`) — polityka
  prywatności pmdata.pl obiecuje przechowywanie w UE. Lokalizacji nie da się zmienić: zła = usunąć dataset i backfill.

## Konwencje

- Kod i nazwy po angielsku, docstringi (jedno zdanie) i README po polsku. Bez komentarzy w kodzie i YAML — wyjątki: każdy test dbt ma jedną linię komentarza z typem testu (generic wbudowany, generic z paczki, singular, unit), a każdy blok warstwy semantycznej w YAML (`time_spine`, `semantic_model`, `entity`, `dimension`, `granularity`, `metrics`, `saved_queries`) — linię `# warstwa semantyczna`; `model/models/marts/_marts__saved_queries.yml` ma na górze komentarz, czym są zapisane zapytania (decyzja Piotra 2026-12-02); własne testy generic — z paczki (`dbt_utils`), nie z własnych makr.
- Fakty o API (limity, kody błędów, format odpowiedzi) sprawdzaj na żywo albo w dokumentacji
  i zapisuj w README folderu z datą sprawdzenia — nie z pamięci.
- Wzorzec ingestu (z `nbp/`): okna/paginacja → pobranie → spłaszczenie do wierszy → load do
  tabeli `_staging_*` (`WRITE_TRUNCATE`) → idempotentne przepisanie tabeli docelowej.
- Kwoty i kursy: `Decimal` w Pythonie, `NUMERIC` w BigQuery — nigdy float.
- Nowa logika z pętlą/rozgałęzieniem/parserem → mały test pytest w `<system>/test_ingest.py`.
  Testy nie łączą się z siecią ani z GCP.
- Nowy etap = nowy folder + README folderu + aktualizacja wiersza w tabeli „Połączenia”.
- Dane syntetyczne trafiają do prawdziwych systemów (konto testowe HubSpot, lokalne Odoo), a nie do
  atrap — ingest zawsze rozmawia z prawdziwym API. Generator danych ma stały `seed` (powtarzalność).
- Opis repo na GitHubie (`gh repo edit --description`) po angielsku; aktualizuj go, gdy dochodzi nowe źródło.
- Commity: prefiks Conventional Commits (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `ci:`, `build:`, `chore:`, `perf:`, `revert:`) + opis po polsku w trybie rozkazującym, ≤ 72 znaki (od 2026-11-26; wcześniejsza historia jest po angielsku), bezpośrednio na `main`.

## Tryb pracy krok po kroku

1. Jeden krok = jeden plik (od 2026-11-26), w kolejności zależności: source YAML → model SQL → YAML z testami → test singular.
   Każdy plik osobno: zapis, `dbt build`/`pytest`, przegląd, commit. Wyjątek: zmiana, która nie działa bez drugiego pliku
   (np. kolumna w modelu i jej opis w dokumentacji) — wtedy nazwij oba pliki w podsumowaniu. Proponuj tylko jeden następny krok.
2. Zmianę zapisuj od razu w plikach i zostaw niezacommitowaną — Piotr przegląda ją w Cursorze jako „Modified”.
   Kod commitowany przed przeglądem znika z widoku zmian w Cursorze.
3. W terminalu podsumowanie: co i dlaczego, wynik `dbt build`/`pytest` i weryfikacja „na czerwono”
   (na chwilę psujesz model albo kod, pokazujesz padający test, przywracasz). Bez wklejania kodu.
4. „Dalej” = Piotr przejrzał zmianę. Najpierw commit + push tej jednej zmiany, potem następny krok. Nie zbieraj
   kilku zmian w jeden push.
5. Przed commitem: grep staged diffu po `~/.config/git/forbidden-patterns.txt`; autor
   `git -c user.name=Piotr -c user.email=pmackowka@gmail.com`; bez stopek Claude'a.
6. Komentarze do nauki: na prośbę Piotra dopisz w kodzie komentarz po polsku pod każdą linią (wyjaśnienie
   dla dewelopera Pythona/SQL). To wyjątek od zakazu komentarzy, tylko do czytania w Cursorze: nigdy ich nie
   commituj. Przed commitem innej zmiany w tym samym pliku usuń je (`git diff` bez linii z komentarzami).

### Format odpowiedzi w kroku pracy

Wspólny dla `api-ingestion-lab` i `dbt-bigquery` (uzgodniony 2026-11-30) — zmiana tylko w obu repo naraz.

```
<Wynik kroku w jednym zdaniu, z liczbami>. Commit `<hash>` (`<plik>`) jest wypchnięty.

**Krok: <etap> — `<ścieżka/pliku>`** (niezacommitowany[; drugi plik, jeśli jeden bez drugiego nie działa])
- **Co:** <jedno zdanie: co powstało albo się zmieniło>
- **Po co:** <jedno zdanie: jaki problem rozwiązuje>
- **Dlaczego <decyzja>:** <po jednym punkcie na każdą nieoczywistą decyzję albo poprawkę>
- **Weryfikacja:** <wynik z liczbami>. Na czerwono: <co zepsułem → co padło>, potem przywróciłem.

**Komendy do tego kroku:**
- `cd /Users/p/Documents/dev/<repo>[/<podfolder>] && <komenda>`: <co sprawdza, jedno zdanie>.

Sprawdź: diff w Cursorze; po „Dalej” commit `<prefiks>: <opis po polsku>`, potem `<następny krok>`.
```

- Kolejność sekcji stała: wynik + commit → krok (co / po co / dlaczego / weryfikacja) → komendy → „Sprawdź: …”. Blok specyficzny dla repo (np. SQL z `dbt compile` w `dbt-bigquery`) — tylko pod linią „Sprawdź”.
- Punkty: pogrubiona etykieta + dwukropek + jedno zdanie (~20 słów); bez nagłówków `#` i akapitów spinających.
- Komendy: 2–4, takie, które Piotr wpisze sam bez Claude Code; każda zaczyna się od `cd` z pełną ścieżką, bo Piotr bywa w różnych katalogach.
- Gdy nie ma commita (pierwszy krok, odpowiedź bez zmiany w repo) — pierwsza linia to sam wynik.
- Długość: zwykle 150–250 słów. Pytanie zamknięte → pierwsze słowo „Tak”/„Nie”, maks. 3 punkty, bez szablonu kroku.
- Pytania do Piotra w sprawach wspólnych dla obu repo zadaje sesja `api-ingestion-lab` (tryb pytań); odpowiedzi przekazuje do `dbt-bigquery` przez Herdr.
