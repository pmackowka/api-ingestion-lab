# api-ingestion-lab

[![License: MIT](https://img.shields.io/github/license/pmackowka/api-ingestion-lab)](LICENSE)

Pytaj agenta AI w n8n na Slacku o dane z GA4, Search Console, CRM HubSpot i ERP Odoo; dostawaj codzienny raport na Slacku i alarm, gdy pipeline się wysypie. Pipeline'y w Pythonie ładują 7 API (GA4, Search Console, HubSpot, Odoo, NBP, Open-Meteo, Nager.Date) i sitemapę do BigQuery, dbt buduje model lead-to-cash jako gwiazdę Kimballa, MetricFlow liczy z niego metryki zdefiniowane raz w YAML, a całość uruchamia GitHub Actions albo Airflow, do wyboru.

Łańcuch: ruch i wyszukiwanie (GA4, Search Console z artykułami z sitemapy) → lead w CRM → faktura w ERP → przychód w PLN, z kontekstem dnia (kurs NBP, pogoda, święta).

Diagramy: [`uml-diagram.md`](uml-diagram.md) (sekwencja UML),
[`bpmn-diagram.svg`](bpmn-diagram.svg) (proces, BPMN 2.0; źródło do otwarcia
w [demo.bpmn.io](https://demo.bpmn.io): [`bpmn-diagram.bpmn`](bpmn-diagram.bpmn)).
Poza UML: [schemat poglądowy Airflow](#schemat-poglądowy-airflow-lokalnie) na dole.

Demo w 2,5 minuty: od sesji w GA4 do przychodu w PLN i pytania do bota na Slacku (GA4 i Search Console to prawdziwe dane, CRM i ERP syntetyczne, lektor AI, napisy po polsku; materiały do nagrania: [`docs/demo/`](docs/demo/README.md)).

https://github.com/user-attachments/assets/27b6eea9-438b-4e82-8164-394edc486879

## Przykłady w Slacku

Pytanie zwykłym językiem na kanale, odpowiedź z liczbami w wątku po 1–2 minutach ([`slack/`](slack/README.md)).

![Pytanie na Slacku „Który kanał ma najlepszą konwersję sesji na leady?” i odpowiedź bota: Organic Search 11,9% (5 z 42), AI Assistant 33% z 3 sesji wymieniony osobno jako zbyt mała próba](docs/img/slack-konwersja-kanalow-mala-proba.png)

<img src="docs/img/slack-sesje-deszcz-mart.png" alt="Pytanie „Czy w deszczowe dni jest więcej sesji?” i odpowiedź bota: w deszczowe dni 1,66 sesji (123 / 74 dni), w pozostałe 1,73 (194 / 112 dni)" width="49%"> <img src="docs/img/slack-leady-dni-wolne-po-poprawce.png" alt="Pytanie „Czy w weekendy i święta przychodzi mniej leadów?” i odpowiedź bota: weekendy i święta 0,08 leada na dzień, dni robocze 0,13" width="49%">

Weryfikacja odpowiedzi bota ze wzorcami: [`slack/testy-odpowiedzi.md`](slack/testy-odpowiedzi.md).

## Model danych

Model dbt w [`model/`](model/README.md) daje cztery fakty na wspólnych wymiarach `dim_date` i `dim_source`:

- `fct_leads` — jeden wiersz = kontakt (lead) z HubSpota z sumą deali, faktur z Odoo i wpłat w PLN.
- `fct_traffic_daily` — jeden wiersz = dzień × `source / medium`: sesje i kliknięcia w kontakt z GA4.
- `fct_payments` — jeden wiersz = wpłata z Odoo w PLN, w dniu wpłaty, z leadem i jego źródłem; te same pieniądze co `paid_amount` w `fct_leads`, tylko po dacie wpłaty zamiast daty leada.
- `fct_source_daily` — jeden wiersz = dzień × `source / medium` dla każdego dnia i źródła, także z zerami: sesje, leady, wygrane i wpływy zsumowane przed złączeniem. Z niej bot w Slacku liczy pytania o kanały i dni.

Przykładowy wiersz `fct_leads` (dane syntetyczne z konta testowego HubSpot i lokalnego Odoo, wybrane kolumny):

| lead_date | source_medium | won_deals | won_amount | invoiced_amount_net | invoiced_amount_gross | paid_amount |
|---|---|--:|--:|--:|--:|--:|
| 2026-08-10 | fb / organic | 1 | 8000 | 8000 | 9840 | 9840 |

Faktura netto równa się kwocie wygranego deala po przeliczeniu kursem — pilnuje tego test [`assert_odoo_invoices_match_won_deals.sql`](model/tests/assert_odoo_invoices_match_won_deals.sql). Diagram klas z kluczami łączącymi źródła: [`docs/diagramy-uml.md`](docs/diagramy-uml.md).

Opisy kolumn, testy, lineage i metryki każdego modelu: [dbt Docs](https://pmackowka.github.io/api-ingestion-lab/), np. [`fct_source_daily`](https://pmackowka.github.io/api-ingestion-lab/#/details/model.api_ingestion_lab.fct_source_daily/). Strona odświeża się po każdej zmianie w `model/` ([`dbt-docs.yml`](.github/workflows/dbt-docs.yml)).

## Uruchomienie

[![CI](https://github.com/pmackowka/api-ingestion-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/pmackowka/api-ingestion-lab/actions/workflows/ci.yml)

```bash
uv sync --frozen   # zależności z uv.lock
uv run mypy        # kontrola typów kodu źródeł, to samo co CI
uv run pytest      # testy bez sieci i GCP, to samo co CI
```

Pierwszy ingest do BigQuery: [`nbp/README.md`](nbp/README.md#konfiguracja).

## Połączenia

Każdy folder ma własny README z konfiguracją krok po kroku.

| Etap | System i folder | Dane i dostęp | Mechanizm&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp; |
|:-:|---|---|---|
| 1<br>*działa* | [API NBP](https://api.nbp.pl/) — kursy walut, tabela A<br>[`nbp/`](nbp/README.md) | prawdziwe<br>(API otwarte) | • GET i JSON<br>• limit 93 dni → dzielenie zakresu na okna<br>• idempotentny zapis do BigQuery |
| 2<br>*działa* | [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) — pogoda historyczna (archiwum)<br>[`weather/`](weather/README.md) | prawdziwe<br>(API otwarte, użytek niekomercyjny) | • GET bez klucza, wiele lokalizacji w jednym zapytaniu<br>• strefa czasowa i granice doby (`timezone`)<br>• dane korygowane wstecz: reanaliza ERA5 z opóźnieniem 5 dni → lookback<br>• limit 10 000 wywołań dziennie |
| 3<br>*działa* | [GA4 Data API](https://developers.google.com/analytics/devguides/reporting/data/v1) — ruch na pmdata.pl<br>[`ga4/`](ga4/README.md) | prawdziwe<br>(własna usługa GA4) | • konto usługi / ADC z dostępem do usługi GA4<br>• paginacja `limit`/`offset` (maks. 250 000 wierszy na zapytanie)<br>• limity tokenów (`returnPropertyQuota`)<br>• dane dopisywane wstecz → lookback |
| 4<br>*działa* | [Search Console API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query) — wyniki wyszukiwania pmdata.pl<br>[`search_console/`](search_console/README.md) | prawdziwe<br>(własna usługa) | • paginacja `rowLimit`/`startRow` (maks. 25 000 wierszy)<br>• `dataState`: dane wstępne vs ostateczne<br>• opóźnienie danych o kilka dni |
| 5<br>*działa* | [HubSpot CRM API](https://developers.hubspot.com/docs/api-reference/latest/crm/objects/contacts/guide) — kontakty (leady) i deale<br>[`hubspot/`](hubspot/README.md) | syntetyczne<br>(darmowe konto testowe) | • token statyczny aplikacji z projektu HubSpot CLI<br>• generator: kliknięcia w kontakt z GA4 → leady → deale, `batch/upsert` po e-mailu i własnej unikalnej właściwości, stały seed<br>• powiązania deal → kontakt<br>• paginacja kursorem (`after`)<br>• pełna migawka zamiast przyrostu: rekordy zmienialne, sandbox bez `MERGE`<br>• limit zapytań → 429 i ponowienia |
| 6<br>*działa* | [Odoo](https://www.odoo.com/documentation/19.0/developer/reference/external_api.html) (ERP, Community) — faktury i płatności<br>[`odoo/`](odoo/README.md) | syntetyczne<br>(open source lokalnie) | • Docker: Odoo 20 + PostgreSQL w osobnym projekcie compose<br>• JSON-2 API z kluczem API (XML-RPC wycofane)<br>• generator: faktura do każdego wygranego deala (`deal_key` w `ref`) i płatność po 3–45 dniach<br>• pełna migawka: status płatności zmienia się po wystawieniu |
| 7<br>*działa* | Model w dbt na BigQuery<br>[`model/`](model/README.md) | z etapów 1–6, 8 i 9 | • warstwy staging → intermediate → marty<br>• lead-to-cash na agregatach `data × źródło`: sesje → kliknięcia w kontakt → leady → deale → faktury<br>• waluta (kurs NBP), pogoda jako wymiar dnia, strefa czasowa, testy dbt |
| 8<br>*działa* | [Nager.Date](https://nagerholidays.com/Api) — święta państwowe w Polsce<br>[`holidays/`](holidays/README.md) | prawdziwe<br>(API otwarte, użytek niekomercyjny) | • GET po roku, bez klucza; Cloudflare odrzuca domyślny User-Agent Pythona (403)<br>• zakres rozszerzany do pełnych lat → podmiana zakresu jak w innych źródłach<br>• zmiana wersji API: v3 (`date.nager.at`) i v4 (`nagerholidays.com`) z innymi nazwami pól<br>• `is_holiday` w `dim_date`, dni robocze NBP |
| 9<br>*działa* | [Sitemap pmdata.pl](https://pmdata.pl/sitemap-index.xml) — artykuły i daty zmian<br>[`sitemap/`](sitemap/README.md) | prawdziwe<br>(własna usługa) | • XML zamiast JSON: indeks sitemap → sitemapy, przestrzenie nazw<br>• `lastmod` ≠ data publikacji: to `dateModified` (bez niej `datePublished`) → daty z JSON-LD strony<br>• pełna migawka: adresy znikają ze strony<br>• artykuł do `search_pages_daily` po adresie kanonicznym (http, `www`, końcowy `/`, przekierowania 301) |
| 10<br>*działa* | [Apache Airflow](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html) 3.4 — orkiestracja lokalnie w Dockerze<br>[`airflow/`](airflow/README.md) | etapy 1–9<br>(lokalnie, obok `pipeline.yml`) | • DAG `pipeline` = `pipeline.yml`: 6 ingestów → generator HubSpot → ingest HubSpot → `dbt build` → `dbt source freshness`<br>• operator, zadanie, zależności `>>`, `trigger_rule` (`ALL_DONE`, `ONE_FAILED`)<br>• montowanie repo i ADC, Variable szyfrowana kluczem Fernet<br>• stan przebiegu z zadań końcowych → zadanie `watcher` |
| 11<br>*działa* | [n8n](https://docs.n8n.io/) + Slack — pytania o dane w języku naturalnym<br>[`slack/`](slack/README.md) | marty `dw_prod`<br>(n8n lokalnie w Dockerze, darmowy model z OpenRouter) | • AI Agent pisze SQL na 5 martach, opisy kolumn z `persist_docs` dbt w prompcie<br>• odczyt tylko `dw_prod`: osobne konto usługi i lista dostępu datasetu zamiast reguł w prompcie<br>• polling Slacka co minutę zamiast webhooka (n8n bez publicznego adresu), znacznik ostatniej wiadomości w static data<br>• testy odpowiedzi ze wzorcem z MetricFlow i SQL: ziarno tabel jako główne źródło błędów modelu<br>• raport dnia i alarm o nieudanym pipeline: job `alert` w `pipeline.yml`, Incoming Webhook |

**Dane i dostęp:**

- *prawdziwe (API otwarte)* — produkcyjne dane bez klucza; Open-Meteo i Nager.Date za darmo tylko do użytku niekomercyjnego.
- *prawdziwe (własna usługa)* — ruch z pmdata.pl; strona nie jest sklepem, więc „konwersją” jest kontakt.
- *syntetyczne (darmowe konto testowe)* — prawdziwe API HubSpot na [koncie testowym dewelopera](https://developers.hubspot.com/docs/getting-started/account-types); dane wgrywa nasz skrypt.
- *syntetyczne (open source lokalnie)* — Odoo z fakturami wystawianymi przez nasz skrypt; SAP i polskie ERP nie mają darmowego środowiska z API, a Odoo daje te same typy danych i PostgreSQL do ćwiczenia CDC.

## Warstwy danych

Bronze ładują skrypty `<system>/ingest.py`; silver i gold buduje dbt w [`model/`](model/). Foldery `model/models/` to konwencja dbt, bronze/silver/gold to te same warstwy w nazewnictwie architektury medalionowej.

| Warstwa | Gdzie | Prefiks | Materializacja | Dataset | Co robi | Przykład |
|---|---|---|---|---|---|---|
| Bronze | `<system>/ingest.py`; w dbt jako `sources` w `model/models/staging/<system>/_<system>__sources.yml` | `raw_` | tabela (ingest) | `raw_nbp`, `raw_weather`, `raw_ga4`, `raw_search_console`, `raw_hubspot`, `raw_odoo`, `raw_holidays`, `raw_sitemap` | kopia źródła 1:1, cała historia; schowek `_staging_*` tylko dla ingestu | `raw_odoo.invoices` |
| Silver | `model/models/staging/` | `stg_` | widok | `dw_prod` (lokalnie `dw_dev`) | jeden model na tabelę `raw_*`: nazwy, typy, strefa czasowa, flagi; bez złączeń | `stg_hubspot__contacts` (`is_test_lead`) |
| Silver | `model/models/intermediate/` | `int_` | widok | `dw_prod` (lokalnie `dw_dev`) | złączenia między źródłami i przeliczenia, których nie czyta raport | `int_deal_revenue` (deal → faktura → wpłaty) |
| Gold | `model/models/marts/` | `dim_`, `fct_` | tabela | `dw_prod` (lokalnie `dw_dev`) | gwiazda Kimballa: wspólne wymiary i fakty dla raportów | `dim_date`, `fct_leads` |

Materializacje: [`model/dbt_project.yml`](model/dbt_project.yml). Klucze łączące źródła i diagram klas: [`docs/diagramy-uml.md`](docs/diagramy-uml.md).

## Jak dane trafiają do BigQuery

Pobranie i spłaszczenie są w `<system>/ingest.py`, zapis we wspólnych funkcjach `replace_date_range` (staging + podmiana zakresu) i `replace_table` (pełne przeładowanie) w [`common/bigquery.py`](common/bigquery.py), interfejs CLI w [`common/cli.py`](common/cli.py).

Przykład jednego uruchomienia krok po kroku (NBP): [`nbp/README.md`](nbp/README.md#jedno-uruchomienie-krok-po-kroku).

### Strategie ładowania

Strategia mówi, co zrobić z wierszami już obecnymi w tabeli. Musi być **idempotentna**: ponowne uruchomienie dla tego samego zakresu daje ten sam stan, bez duplikatów. Kolumna „Sandbox BigQuery (60 dni)” — czy strategia działa w [sandboxie](https://docs.cloud.google.com/bigquery/docs/sandbox), czyli projekcie bez billingu: tabele i partycje wygasają po 60 dniach, DML niedostępny. Sprawdzone na żywo, listopad 2026.

| Strategia | Mechanizm w BigQuery | Idempotentna | Koszt uruchomienia | Sandbox BigQuery (60 dni) | Kiedy | Gdzie w tym repo |
|---|---|---|---|---|---|---|
| Pełne przeładowanie | load całej historii do stagingu, `CREATE OR REPLACE TABLE` | tak | całe źródło | działa | małe tabele, słowniki, źródło usuwa rekordy | `hubspot/`, `odoo/`, `sitemap/` (`replace_table`); marty dbt (`materialized: table`) |
| Append | load, `WRITE_APPEND` | **nie** | nowe dane | działa | niezmienne zdarzenia + deduplikacja niżej (`QUALIFY ROW_NUMBER()` w dbt) | — |
| Przepisanie z podmianą zakresu | `CREATE OR REPLACE TABLE` z `SELECT` spoza zakresu `UNION ALL` staging | tak | cała tabela | działa | małe tabele bez dostępu do DML | `nbp/`, `weather/`, `ga4/`, `search_console/`, `holidays/` (`replace_date_range`) |
| Nadpisanie partycji | job do `tabela$YYYYMMDD`, `WRITE_TRUNCATE`; dbt: `insert_overwrite` | tak | nadpisane partycje | działa, z pułapką (niżej) | dane dzienne poprawiane wstecz | — |
| `MERGE` | staging + `MERGE` po kluczu; dbt: `merge` + `unique_key` | tak | skan celu albo partycji | **nie** (403) | rekordy z kluczem zmieniane w dowolnym miejscu historii: CRM, CDC | — |
| `DELETE` + `INSERT` w transakcji | `BEGIN TRANSACTION … COMMIT TRANSACTION` | tak | zakres + zapis | **nie** (DML) | podmiana zakresu niezgodnego z partycjami | — |

#### Przepisanie z podmianą zakresu — na czym polega i dlaczego tutaj

Każde uruchomienie buduje tabelę z wierszy **spoza** `[start, end]` i świeżych wierszy z API **za** ten zakres, w jednym query jobie. Gwarancje: idempotencja (stare wiersze z zakresu odfiltrowane), atomowość (błąd zostawia poprzednią wersję), usunięcia ze źródła znikają też z tabeli. To ta sama idea co dbt `insert_overwrite`, tylko na całej tabeli zamiast partycji.

Dlaczego tutaj:
1. Sandbox odrzuca DML (`MERGE`, `DELETE`, `INSERT`) błędem 403; `CREATE OR REPLACE TABLE … AS SELECT` to DDL, nie DML.
2. Partycje odpadają: w sandboxie partycja wygasa 60 dni po **swojej dacie**, więc historia znika od razu po zapisie.
3. Pełne przeładowanie pobierałoby z API całą historię przy każdym uruchomieniu; przepisanie pobiera tylko zakres.
4. W sandboxie tabela wygasa 60 dni od **utworzenia**: `WRITE_TRUNCATE`, `WRITE_TRUNCATE_DATA` i kopiowanie tabeli nie przesuwają tej daty, a jej zmiana przez API kończy się błędem 403. `CREATE OR REPLACE TABLE` tworzy tabelę od nowa, więc codzienny zapis odnawia 60 dni (sprawdzone 2026-12-25).
5. Skala na to pozwala: największa tabela (NBP) ma ok. 8 tys. wierszy rocznie, uruchomienie trwa ok. 7 s.

Ograniczenia: koszt rośnie z całą tabelą, nie z zakresem, a dwa równoległe uruchomienia nadpisałyby się nawzajem. Z billingiem: partycje miesięczne + `MERGE` albo nadpisanie partycji.

## Schemat poglądowy: Airflow lokalnie

Gdzie co leży, gdy DAG `pipeline` biegnie w Dockerze na Macu. Jak biegnie jedno zadanie: [`docs/diagramy-uml.md`](docs/diagramy-uml.md#diagram-sekwencji-uml-airflow-lokalnie-macbook--docker--api--bigquery).

```mermaid
flowchart LR
    subgraph MAC["MacBook (host)"]
        U(["Użytkownik: Cursor, terminal, przeglądarka"])
        REPO["repo api-ingestion-lab<br/>ingesty, common/, model/, uv.lock"]
        DAGS["airflow/dags/pipeline.py"]
        LOGS["airflow/logs/"]
        AENV["airflow/.env<br/>AIRFLOW_UID, FERNET_KEY"]
        ADC["~/.config/gcloud-api-ingestion-lab/<br/>application_default_credentials.json"]
    end
    subgraph DOCKER["Docker: projekt compose airflow"]
        API_SRV["airflow-apiserver<br/>localhost:8080"]
        PROC["airflow-dag-processor"]
        SCHED["airflow-scheduler"]
        REDIS[("redis<br/>kolejka zadań")]
        WORKER["airflow-worker<br/>BashOperator → uv run<br/>venv: /home/airflow/venv"]
        PG[("postgres<br/>stan DAG-ów, Variables")]
    end
    subgraph EXT["Internet"]
        IAM["Google IAM Credentials<br/>token ingest-runner"]
        APIS["API źródeł<br/>NBP, Open-Meteo, GA4, Search Console, HubSpot…"]
        BQ[("BigQuery<br/>raw_*")]
    end
    U -->|"zapis DAG-a"| DAGS
    U -->|"interfejs, Variables"| API_SRV
    DAGS -.->|"montowanie /opt/airflow/dags"| PROC
    REPO -.->|"montowanie /opt/api-ingestion-lab"| WORKER
    ADC -.->|"montowanie tylko do odczytu"| WORKER
    AENV -.->|"env_file: klucz szyfrowania"| PG
    WORKER -.->|"logi zadań"| LOGS
    PROC --> PG
    SCHED --> PG
    SCHED --> REDIS
    REDIS --> WORKER
    WORKER --> PG
    API_SRV --> PG
    WORKER --> IAM
    WORKER --> APIS
    WORKER --> BQ
```

Linie przerywane to montowania plików z Maca do kontenerów (`volumes`, `env_file` w `airflow/docker-compose.yaml`), ciągłe — ruch sieciowy. Klucz Fernet trafia do wszystkich usług Airflow, a szyfruje Variables zapisywane w `postgres`.
