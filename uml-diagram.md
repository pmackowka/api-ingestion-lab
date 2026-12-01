# Diagram klas UML: model danych i klucze łączące źródła

Tabele `raw_*`, modele dbt w warstwie gold i klucze, którymi się łączą. CRM i ERP łączą się kluczami rekordów (krotności 1:N i 1:1), NBP z fakturami — walutą i datą (kurs z ostatniego dnia notowań przed fakturą), Search Console z sitemapą — adresem strony, a GA4, Search Console, pogoda i święta z resztą — tylko wspólnymi wymiarami `dim_date` i `dim_source` (modele dbt). Objaśnienia: [niżej](#klucze-łączące-źródła).

```mermaid
classDiagram
    direction LR

    class contacts["raw_hubspot.contacts"] {
        contact_id PK
        email
        lead_source
        lead_date
    }
    class deals["raw_hubspot.deals"] {
        deal_id PK
        deal_key UQ
        contact_id FK
        dealstage
        amount
        closedate
    }
    class invoices["raw_odoo.invoices"] {
        invoice_id PK
        deal_key UQ, pole ref
        partner_id
        invoice_date
        amount_total
        currency
    }
    class payments["raw_odoo.payments"] {
        payment_id PK
        invoice_id FK
        payment_date
        amount
    }

    class dim_source {
        <<wymiar dbt>>
        source_medium PK
        source_clean
        channel
    }
    class dim_date {
        <<wymiar dbt>>
        date_day PK
        is_weekend
        is_holiday
        is_rainy_day
        temperature_band
    }
    class fct_traffic_daily {
        <<fakt dbt>>
        date_day FK
        source_medium FK
        sessions
        engaged_sessions
        contact_clicks
    }
    class int_invoices_converted_to_pln {
        <<model pośredni dbt>>
        invoice_id PK
        currency
        exchange_rate
        exchange_rate_date
        amount_untaxed_pln
        amount_total_pln
    }
    class int_deal_revenue {
        <<model pośredni dbt>>
        deal_id PK
        contact_id
        is_won
        amount
        invoiced_amount_net
        invoiced_amount_gross
        paid_amount
    }
    class fct_leads {
        <<fakt dbt>>
        contact_id PK
        lead_date FK
        source_medium FK
        is_test_lead
        deals
        won_deals
        won_amount
        invoiced_amount_net
        invoiced_amount_gross
        paid_amount
    }

    class ga4["raw_ga4.traffic_daily, contact_events_daily"] {
        report_date
        session_source
        session_medium
    }
    class search_console["raw_search_console.search_daily, search_pages_daily"] {
        report_date
        page
    }
    class sitemap["raw_sitemap.pages"] {
        url PK
        headline
        date_published
    }
    class int_search_pages_with_articles {
        <<model pośredni dbt>>
        report_date
        page
        canonical_page
        is_article
        days_since_published
    }
    class weather["raw_weather.daily_weather"] {
        weather_date
        location_id
    }
    class holidays["raw_holidays.public_holidays"] {
        holiday_date
        is_national
    }
    class nbp["raw_nbp.exchange_rates_a"] {
        effective_date
        currency_code
    }

    contacts "1" <-- "0..*" deals : contact_id
    deals "1" <-- "0..1" invoices : deal_key
    invoices "1" <-- "0..*" payments : invoice_id

    contacts ..> dim_source : lead_source
    ga4 ..> dim_source : session_source / session_medium
    contacts ..> dim_date : lead_date
    deals ..> dim_date : closedate
    invoices ..> dim_date : invoice_date
    payments ..> dim_date : payment_date
    ga4 ..> dim_date : report_date
    search_console ..> dim_date : report_date
    weather ..> dim_date : średnia z 5 miast na dzień
    holidays ..> dim_date : holiday_date → is_holiday
    nbp ..> dim_date : effective_date

    dim_date "1" <-- "0..*" fct_traffic_daily : date_day
    dim_source "1" <-- "0..*" fct_traffic_daily : source_medium
    ga4 ..> fct_traffic_daily : dzień × source / medium

    invoices ..> int_invoices_converted_to_pln : invoice_id
    nbp ..> int_invoices_converted_to_pln : currency + ostatni effective_date przed invoice_date
    search_console ..> int_search_pages_with_articles : page → canonical_page
    sitemap ..> int_search_pages_with_articles : url = canonical_page
    int_invoices_converted_to_pln ..> int_deal_revenue : kwoty w PLN
    deals ..> int_deal_revenue : deal + faktura + suma wpłat
    dim_date "1" <-- "0..*" fct_leads : lead_date
    dim_source "1" <-- "0..*" fct_leads : source_medium
    contacts ..> fct_leads : kontakt = lead
    int_deal_revenue ..> fct_leads : suma po contact_id
```

| Linia | Znaczenie |
|---|---|
| ciągła, z krotnością | klucz rekordu: łączy konkretne wiersze |
| przerywana | wspólny wymiar: łączy agregaty `data × źródło`, bez użytkowników |

## Klucze łączące źródła

GA4 Data API zwraca agregaty, nie użytkowników, a pmdata.pl nie ma formularza — tylko kliknięcia w e-mail, telefon i LinkedIn. Syntetyczne leady dostają źródło według proporcji źródeł z GA4 w kliknięciach w kontakt, a ich liczba to kliknięcia × założony współczynnik. Dlatego CRM i ERP łączą się kluczami rekordów, a GA4 z resztą — tylko wspólnymi wymiarami `data × źródło`.

- Klucze rekordów: `contact_id`, `deal_key` (unikalna właściwość w HubSpot, w Odoo pole `ref` faktury) i `invoice_id`.
- Źródło faktury wynika z łańcucha faktura → deal → kontakt; ruch dochodzi dopiero do sumy `data leada × źródło`, nie do pojedynczej faktury.
- Search Console nie ma wymiaru źródła — w całości to `google / organic`. Z sitemapą łączy się adresem strony po normalizacji do postaci kanonicznej (`https` bez `www`, `/blog/` → `/artykuly/`, końcowy `/`), bo Google raportuje też warianty sprzed przekierowań 301.
- Pogoda i święta łączą się tylko datą; święta są ogólnopolskie, więc nie potrzebują wymiaru regionu. NBP łączy się z fakturą walutą i datą: kurs z ostatniego dnia notowań przed `invoice_date` (art. 31a ustawy o VAT), bo NBP nie publikuje kursów w weekendy i święta; tabela A nie zawiera PLN, więc PLN ma kurs 1.
- `invoices.partner_id` to klient w Odoo bez e-maila — z kontaktem łączy go `deal_key`, nie partner.

# Diagram sekwencji UML: od API do raportu (bronze → silver → gold)

Kolejność w jednym nocnym przebiegu na przykładzie ruchu z GA4. Kroki 1–5 to ingest (`ga4/ingest.py`), kroki 6–10 — etap 7 (dbt).

```mermaid
sequenceDiagram
    autonumber
    participant GH as GitHub Actions (pipeline.yml)
    participant I as ga4/ingest.py
    participant API as GA4 Data API
    box transparent Bronze — dane surowe (raw_*)
        participant S as raw_ga4._staging_traffic_daily
        participant R as raw_ga4.traffic_daily
    end
    participant D as dbt build
    box transparent Silver — dw_prod: widoki stg_*, int_*
        participant STG as dw_prod.stg_ga4__traffic_daily
        participant INT as dw_prod.int_deal_revenue (złączenia)
    end
    box transparent Gold — dw_prod: tabele dim_*, fct_*
        participant M as dw_prod.dim_date, dw_prod.dim_source, dw_prod.fct_traffic_daily, dw_prod.fct_leads
    end
    actor A as Analityk / dashboard

    GH->>I: cron 1:41, --lookback-days 7
    I->>API: runReport (7 dni)
    API-->>I: wiersze dzień × source × medium
    I->>S: load ostatnich 7 dni (WRITE_TRUNCATE)
    I->>R: tabela bez 7 dni + schowek (WRITE_TRUNCATE_DATA)
    Note over S: schowek tylko dla ingestu — dbt go nie czyta
    GH->>D: job dbt po ingeście (needs: ingest)
    D->>STG: widok na raw_ga4.traffic_daily: nazwy, typy, strefa czasowa
    D->>INT: widok ze złączeń modeli stg_*
    D->>M: tabele wymiarów i faktów z int_* i stg_*
    Note over D,M: testy danych po każdym modelu, błąd testu → modele niżej SKIP, zostaje poprzednia wersja tabeli
    A->>M: SELECT … GROUP BY dzień, źródło
```

| Krok | Po co |
|---|---|
| 4–5 | bronze: kopia źródła 1:1, cała historia; schowek `_staging_*` służy tylko do podmiany zakresu |
| 7 | silver: jeden model `stg_*` na jedną tabelę `raw_*`, bez złączeń i agregacji; wszystkie modele dbt w jednym datasecie `dw_prod` (lokalnie `dw_dev`), warstwę wskazuje prefiks |
| 8 | silver: złączenia między źródłami, np. faktura → deal → kontakt |
| 9 | gold: gwiazda Kimballa — wymiary wspólne dla wszystkich faktów |
| 10 | raporty czytają tylko gold, nigdy `raw_*` |

Kiedy powstaje dziura: `--lookback-days 7` pobiera ostatnie 7 dni od dziś, więc przerwa w harmonogramie dłuższa niż 7 dni zostawia w `raw_*` dni bez danych — trzeba wtedy uruchomić ingest ręcznie z `--start`. dbt tej dziury nie załata: modele czytają tylko to, co jest w `raw_*`.

# Diagram sekwencji UML: model semantyczny dbt (metryki → SQL → raport)

Model semantyczny (`semantic_model` i `metrics` w `model/models/marts/_marts__models.yml`) to słownik nad martami: tabele zostają, a MetricFlow z pytania „metryka × wymiar” generuje SQL regułami, bez AI — to samo pytanie daje zawsze ten sam SQL. Dwa warianty: z planem płatnym dbt (Starter i wyżej) i bez niego — tak działa ten projekt.

## Z planem płatnym: Semantic Layer w dbt i Power BI

```mermaid
sequenceDiagram
    autonumber
    actor A as Analityk
    participant Y as _marts__models.yml
    participant J as Job dbt w dbt (plan Starter+)
    participant SL as Semantic Layer (MetricFlow + API)
    participant BQ as BigQuery: dw_prod.fct_leads, dim_date
    participant PBI as Power BI (konektor dbt Semantic Layer)
    actor O as Użytkownik raportu

    A->>Y: definicja raz: leads = count(contact_id), wymiary, czas
    J->>BQ: dbt build: marty (tabele)
    J->>SL: semantic_manifest.json z produkcji
    O->>PBI: wybiera z listy: leads × miesiąc × źródło
    PBI->>SL: zapytanie o metrykę (ODBC, DirectQuery)
    SL->>SL: plan: tabela, agregacja, złączenia po encjach, daty
    SL->>BQ: wygenerowany SELECT … GROUP BY
    BQ-->>SL: wiersze
    SL-->>PBI: wynik
    PBI-->>O: wykres, ta sama liczba co w każdym innym narzędziu
```

## Bez planu płatnego: ten projekt (dbt-oss + `mf` lokalnie)

```mermaid
sequenceDiagram
    autonumber
    actor A as Analityk
    participant Y as _marts__models.yml
    participant P as dbt parse (dbt-oss)
    participant MF as mf w terminalu (MetricFlow)
    participant BQ as BigQuery: dw_dev.fct_leads, dim_date
    participant PBI as Power BI (konektor BigQuery)
    actor O as Użytkownik raportu

    A->>Y: definicja metryk w YAML
    A->>P: dbt parse
    P-->>MF: target/semantic_manifest.json (plik lokalny)
    A->>MF: mf query --metrics leads --group-by metric_time__month
    MF->>BQ: wygenerowany SELECT … GROUP BY
    BQ-->>MF: wiersze
    MF-->>A: tabela w terminalu
    Note over MF,PBI: brak API — Power BI nie widzi metryk
    O->>PBI: raport
    PBI->>BQ: odczyt tabel martów wprost
    Note over PBI: leads trzeba odtworzyć jako miarę DAX — druga definicja, która może się rozjechać z YAML
```

| # | Z planem płatnym | Bez planu płatnego |
|:-:|---|---|
| 1 | Analityk dopisuje metryki (`leads`, `won_amount` itd.) do `_marts__models.yml`. To jedyne miejsce, gdzie metryka jest zdefiniowana. | Jak krok 1 z planem płatnym. |
| 2 | Job w dbt uruchamia `dbt build` i buduje marty w `dw_prod`. To te same tabele co bez planu płatnego. | Analityk uruchamia `dbt parse`. dbt czyta YAML i sprawdza składnię, ale nie łączy się z BigQuery i niczego nie buduje. |
| 3 | Ten sam job przekazuje `semantic_manifest.json` z produkcji do serwisu Semantic Layer. Od teraz serwis zna aktualne definicje metryk, bez ręcznego `dbt parse`. | `dbt parse` zapisuje definicje do `target/semantic_manifest.json`. `mf` czyta tylko ten plik, więc bez ponownego `dbt parse` nie widzi zmian w YAML. |
| 4 | Użytkownik raportu wybiera w Power BI metrykę i wymiary z listy. Nie pisze DAX ani SQL. | Analityk wpisuje w terminalu `mf query` z nazwą metryki i wymiaru. Podaje tylko nazwy, bez SQL. |
| 5 | Power BI wysyła pytanie o metrykę przez konektor dbt (ODBC, tryb DirectQuery). Każde kliknięcie w raporcie to nowe zapytanie. | MetricFlow składa z manifestu `SELECT … GROUP BY` według reguł, bez AI, i wysyła go do `dw_dev`. To samo `mf query` zawsze daje ten sam SQL. |
| 6 | MetricFlow planuje zapytanie: którą tabelę czytać, jak agregować, co złączyć po encjach i do jakiej daty przyciąć. Plan powstaje według reguł, bez AI. | Jak krok 8 z planem płatnym, tylko w `dw_dev`. |
| 7 | Serwis wysyła wygenerowany `SELECT … GROUP BY` do BigQuery. Zapytanie jest takie, jakie napisałby analityk, tylko składa je maszyna. | `mf` wyświetla wynik jako tabelę w terminalu. Tu kończy się to, co daje warstwa semantyczna bez planu płatnego. |
| 8 | BigQuery wykonuje zapytanie na martach i zwraca wiersze. Kosztuje tyle samo co zapytanie pisane ręcznie. | Użytkownik otwiera raport w Power BI. Power BI nie widzi metryk, bo bez planu płatnego nie ma API Semantic Layer. |
| 9 | Serwis Semantic Layer oddaje wynik do Power BI. Power BI nie liczy niczego sam, tylko wyświetla. | Power BI czyta tabele martów wprost przez konektor BigQuery. Metrykę `leads` trzeba odtworzyć jako miarę DAX: to druga definicja, która może się rozjechać z YAML. |
| 10 | Użytkownik widzi wykres. Ta sama metryka w Tableau, Google Sheets czy przez API da tę samą liczbę, bo pochodzi z jednej definicji. | — |

| | Z planem płatnym | Bez planu (ten projekt) |
|---|---|---|
| Gdzie powstaje SQL metryki | serwis Semantic Layer w dbt | `mf` na komputerze analityka |
| Kto korzysta z metryk | każde narzędzie z konektorem (Power BI, Tableau, Google Sheets, API) | tylko terminal |
| Power BI | lista metryk i wymiarów, DirectQuery przez konektor dbt | tabele martów, miary w DAX |
| Co daje model semantyczny | jedna definicja dla wszystkich narzędzi | walidacja definicji i szybkie zapytania analityka |

Marty zostają w obu wariantach: ich SQL czyści i łączy źródła w tabele, a MetricFlow generuje tylko zapytanie agregujące na gotowych tabelach. Konektor Power BI wymaga planu Starter lub wyższego, Power BI Desktop (Windows) i trybu DirectQuery; w Power BI Service — bramy On-premises Data Gateway ([dokumentacja](https://docs.getdbt.com/docs/platform-integrations/semantic-layer/power-bi)).

# Diagram sekwencji UML: agent AI pyta o metryki

Pytanie przykładowe: „ile leadów i jaka kwota wygranych deali z organic w październiku?”. Agent w obu wariantach nie pisze SQL — wybiera nazwy metryk i wymiarów, a SQL składa MetricFlow.

## Bez planu płatnego: Claude Code i terminal (działa w tym repo)

```mermaid
sequenceDiagram
    autonumber
    actor U as Użytkownik
    participant CC as Claude Code (lokalnie, w repo)
    participant T as Terminal (Bash)
    participant MF as mf (MetricFlow lokalnie)
    participant BQ as BigQuery: dw_dev
    U->>CC: pytanie w języku naturalnym
    CC->>T: dbt parse
    T-->>MF: target/semantic_manifest.json
    CC->>T: mf list metrics
    T-->>CC: nazwy, opisy i wymiary metryk
    CC->>T: mf query --metrics leads,won_amount --group-by metric_time__month,lead__source_medium
    T->>MF: zapytanie o metryki
    MF->>BQ: wygenerowany SELECT … GROUP BY (poświadczenia ADC użytkownika)
    BQ-->>MF: wiersze
    MF-->>CC: tabela w terminalu
    CC-->>U: odpowiedź z liczbami
    Note over CC,BQ: działa tylko na komputerze z repo, dbt i dostępem do GCP
```

## Z planem płatnym: dowolny agent przez `dbt-mcp` i Semantic Layer API

```mermaid
sequenceDiagram
    autonumber
    actor U as Użytkownik
    participant AG as Agent (Claude Code, Claude Desktop, Slack)
    participant MCP as dbt-mcp (lokalny serwer MCP)
    participant SL as Semantic Layer API (dbt, plan Starter+)
    participant BQ as BigQuery: dw_prod
    U->>AG: pytanie w języku naturalnym
    AG->>MCP: list_metrics
    MCP->>SL: metadane metryk (token)
    SL-->>AG: nazwy, etykiety i opisy
    AG->>MCP: get_dimensions(leads, won_amount)
    MCP-->>AG: lead__source_medium, lead__is_test_lead, metric_time
    AG->>MCP: query_metrics(metryki, grupowanie, filtr)
    MCP->>SL: zapytanie o metryki
    SL->>BQ: wygenerowany SELECT … GROUP BY (konto usługi z dbt)
    BQ-->>SL: wiersze
    SL-->>AG: wynik jako dane
    AG-->>U: odpowiedź z liczbami
    Note over AG,SL: agent nie potrzebuje repo, dbt ani dostępu do GCP, tylko tokenu dbt
```

| # | Bez planu płatnego | Z planem płatnym |
|:-:|---|---|
| 1 | Użytkownik zadaje pytanie w Claude Code uruchomionym w folderze repo. Agent ma dostęp do terminala i plików projektu. | Użytkownik pyta agenta, np. w Claude Desktop albo w Slacku. Nie musi mieć repo ani terminala. |
| 2 | Agent uruchamia `dbt parse`, żeby manifest odpowiadał aktualnemu YAML. Bez tego `mf` widziałby stare definicje. | Agent woła narzędzie MCP `list_metrics`. Serwer `dbt-mcp` działa lokalnie i ma token dbt w zmiennych środowiskowych. |
| 3 | `dbt parse` zapisuje `target/semantic_manifest.json`. To jedyne źródło definicji dla `mf`. | `dbt-mcp` pyta API Semantic Layer o metadane z tokenem. Zapytania o metadane nie liczą się do limitu metryk. |
| 4 | Agent uruchamia `mf list metrics`. To odpowiednik narzędzia `list_metrics` z MCP, tylko przez Bash. | Agent dostaje nazwy, etykiety i opisy metryk z produkcji. Definicje pochodzą z ostatniego udanego joba, a nie z lokalnego YAML. |
| 5 | Agent dostaje nazwy, opisy i wymiary metryk. Po opisach wybiera `leads` i `won_amount`. | Agent woła `get_dimensions` dla wybranych metryk. Dowiaduje się, po czym może grupować i filtrować. |
| 6 | Agent wpisuje `mf query` z metrykami, wymiarami i filtrem. Podaje nazwy, nie SQL. | Agent dostaje listę wymiarów. To te same nazwy co w `mf list metrics`. |
| 7 | Terminal uruchamia MetricFlow na tym samym komputerze. Żaden serwis dbt nie bierze udziału. | Agent woła `query_metrics` z metrykami, grupowaniem i filtrem. Dalej podaje nazwy, nie SQL. |
| 8 | MetricFlow składa SQL i wysyła go do `dw_dev` z poświadczeniami ADC użytkownika. Dostęp do danych jest taki jak jego konta. | `dbt-mcp` przekazuje zapytanie do API. Każda metryka w zapytaniu liczy się do limitu 5 000 miesięcznie w planie Starter. |
| 9 | BigQuery zwraca wiersze. Koszt jak przy zapytaniu pisanym ręcznie. | Serwis dbt generuje SQL w MetricFlow i wykonuje go w `dw_prod` kontem usługi z połączenia dbt. Dostęp do danych zależy od uprawnień tokenu, nie użytkownika. |
| 10 | `mf` wypisuje tabelę, którą agent czyta z wyjścia terminala. Długie wyniki trzeba ograniczać (`--limit`). | Jak krok 9 bez planu płatnego, tylko w `dw_prod`. |
| 11 | Agent odpowiada liczbami. Może dopytać, powtarzając kroki 6–10. | Agent dostaje wynik jako dane strukturalne, nie tekst z terminala. |
| 12 | — | Agent odpowiada liczbami. Te same metryki widzą w tym czasie Power BI, arkusze i API. |

# Diagram wdrożenia i sekwencji UML: Airflow lokalnie (MacBook → Docker → API → BigQuery)

Gdzie co leży i jak biegnie jedno zadanie DAG-a `pipeline` (`airflow/dags/pipeline.py`) uruchomione w Dockerze na Macu. Odpowiednik nocnego `pipeline.yml` z GitHub Actions — tam kod przychodzi z `checkout`, a poświadczenia z WIF.

## Gdzie co leży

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

## Jak biegnie jedno zadanie (przykład: `ga4`)

```mermaid
sequenceDiagram
    autonumber
    actor U as Użytkownik
    box transparent MacBook
        participant F as airflow/dags, repo, ADC
    end
    box transparent Docker: projekt airflow
        participant P as dag-processor
        participant S as scheduler
        participant DB as postgres
        participant Q as redis
        participant W as worker
    end
    participant G as Google: IAM i GA4 Data API
    participant BQ as BigQuery: raw_ga4
    U->>F: zapis pipeline.py w Cursorze
    P->>F: odczyt /opt/airflow/dags (montowanie)
    P->>DB: zserializowany DAG: zadania i harmonogram
    S->>DB: o 1:41 Europe/Warsaw (albo Trigger w UI) nowy przebieg DAG-a
    S->>Q: zadanie ga4 w kolejce
    Q-->>W: worker bierze zadanie
    W->>F: uv run python -m ga4.ingest w /opt/api-ingestion-lab, ADC z montowania
    W->>G: token konta ingest-runner (impersonation), potem runReport
    G-->>W: wiersze dzień × source × medium
    W->>BQ: load i podmiana 7 dni (jak w GitHub Actions)
    W->>DB: stan zadania: success albo failed
    W->>F: log zadania w airflow/logs
    U->>DB: localhost:8080 przez apiserver: stan i log przebiegu
    Note over W,DB: zadanie hubspot dodatkowo czyta Variable HUBSPOT_ACCESS_TOKEN z postgres (odszyfrowaną kluczem Fernet) i dostaje ją jako zmienną środowiskową
```

| # | Co się dzieje |
|:-:|---|
| 1 | Użytkownik zapisuje DAG na Macu. Folder `airflow/dags` jest zamontowany w kontenerach, więc nic nie trzeba kopiować ani budować. |
| 2–3 | `dag-processor` co chwilę czyta folder DAG-ów i zapisuje w `postgres` strukturę grafu. Błąd składni ląduje w `airflow dags list-import-errors`. |
| 4 | `scheduler` tworzy przebieg o 1:41 (`CronTriggerTimetable`) albo po kliknięciu Trigger. DAG musi być odpauzowany. |
| 5–6 | Zadanie trafia do kolejki w `redis` (CeleryExecutor), a wolny `worker` je pobiera. Przy kilku workerach zadania biegną równolegle. |
| 7 | `BashOperator` uruchamia to samo polecenie co krok macierzy w `pipeline.yml`. Kod pochodzi z zamontowanego repo, zależności z `/home/airflow/venv` w kontenerze, a nie z `.venv` na Macu. |
| 8 | Biblioteka Google czyta zamontowane ADC i wymienia je w IAM na godzinny token `ingest-runner` z zakresami GA4, Search Console i BigQuery. |
| 9–10 | Ingest zapisuje dane jak przy uruchomieniu z terminala: schowek `_staging_*` i podmiana zakresu w `raw_*`. |
| 11–12 | Stan zadania trafia do `postgres`, log do `airflow/logs` na Macu (w `.gitignore`). |
| 13 | Interfejs (`apiserver`) pokazuje graf, stany i logi z `postgres` i `airflow/logs`. |

# Diagram sekwencji UML: pytania o dane w Slacku (n8n lokalnie, polling)

Projekt etapu 11 — stan 2026-12-01, przed budową; diagram zmieniamy razem z każdą zmianą w workflow. n8n co minutę sam pyta Slacka o nowe wiadomości, więc Slack nie musi widzieć Maca (bez tunelu). Agent pisze SQL tylko na martach `dw_prod` jako konto tylko do odczytu.

## Jak biegnie jedno pytanie

```mermaid
sequenceDiagram
    autonumber
    actor U as Użytkownik
    participant SL as Slack: kanał + bot
    box transparent n8n (Docker na Macu)
        participant T as Schedule Trigger
        participant H as Slack: History
        participant A as AI Agent
        participant Q as BigQuery: Execute Query
    end
    participant L as model LLM
    participant BQ as BigQuery: dw_prod
    U->>SL: pytanie w języku naturalnym
    T->>H: co minutę: nowe wiadomości?
    H->>SL: conversations.history od ostatniego znacznika czasu
    SL-->>H: nowe pytanie
    H->>A: treść pytania
    A->>L: pytanie + opis martów (tabele, kolumny)
    L-->>A: SELECT … FROM dw_prod.…
    A->>Q: SQL przez $fromAI()
    Q->>BQ: zapytanie jako slack-reader (tylko odczyt)
    BQ-->>Q: wiersze
    Q-->>A: wynik
    A->>L: wynik do podsumowania
    L-->>A: odpowiedź po polsku
    A->>SL: chat.postMessage w wątku pytania
    SL-->>U: odpowiedź z liczbami
    Note over T,H: opóźnienie odpowiedzi do 1 minuty — cena za brak publicznego adresu
```

| # | Co się dzieje |
|:-:|---|
| 1 | Użytkownik pisze pytanie na dedykowanym kanale, na którym jest bot. |
| 2–4 | n8n co minutę pyta Slacka o wiadomości nowsze od ostatnio przeczytanej; Slack nic nie wysyła do Maca. Limit `conversations.history` dla aplikacji wewnętrznej z zapasem mieści jedno zapytanie na minutę. |
| 5–7 | AI Agent przekazuje modelowi pytanie i opis martów; model zwraca SQL. Opisy tabel i kolumn pochodzą z `persist_docs` dbt. |
| 8–11 | Node BigQuery wykonuje SQL jako `slack-reader`. Bezpieczeństwo daje IAM, nie prompt: konto widzi tylko `dw_prod` i nie może niczego zmienić. |
| 12–15 | Model zamienia wiersze na zdanie z liczbami; n8n odpowiada w wątku pytania. |

Alerty (np. poranne porównanie metryk z tym samym dniem tydzień wcześniej) dojdą później jako osobny workflow z tym samym kontem `slack-reader`.

### Polling (krok 3) a webhook przez tunel ngrok

Polling to krok 3: n8n sam pobiera nowe wiadomości (`conversations.history`). Webhook działa odwrotnie — Slack wysyła każdą wiadomość na publiczny adres n8n, który na Macu daje tunel ngrok (tak działają już workflowy z webhookami w `n8n-runtime`, np. agent głosowy ElevenLabs).

| Kryterium | Polling co minutę | Webhook przez tunel ngrok |
|---|---|---|
| Czas odpowiedzi | do 1 min + kilka s (LLM, BigQuery) | kilka s, jak na czacie |
| Po restarcie Maca albo ngrok | nic do robienia | nowy adres → `WEBHOOK_URL` w n8n i nowy „Request URL” w aplikacji Slack |
| Ekspozycja na internet | żadna, Mac tylko wysyła zapytania | publiczny adres do wszystkich webhooków n8n, dopóki tunel działa |
| Pytanie wysłane przy wyłączonym Macu | odczytane przy następnym pobraniu | może przepaść |
| Złożoność workflow | znacznik ostatniej wiadomości, pomijanie wiadomości bota | Slack Trigger podaje gotową wiadomość |
| Koszt | 0 zł | 0 zł; stały adres w płatnym planie ngrok |

Podsumowanie: webhook daje rozmowę na żywo, ale wymaga pilnowania tunelu i adresu przy każdym restarcie. Polling odpowiada z opóźnieniem do minuty, za to działa bez obsługi i niczego nie wystawia do internetu — dlatego ten etap używa pollingu.
