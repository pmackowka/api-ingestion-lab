# Orkiestracja w GitHub Actions — porównanie wariantów

Dotyczy [`.github/workflows/pipeline.yml`](../.github/workflows/pipeline.yml): jak ułożyć codzienny ingest kilku niezależnych źródeł (NBP, pogoda, GA4, Search Console, HubSpot, święta, sitemapa), a potem transformację w dbt, która potrzebuje ich wszystkich. Gdzie w ogóle uruchamiać ingest (GitHub Actions, Cloud Run, Airflow…) — [sekcja niżej](#gdzie-uruchamiać-ingest), dlaczego nie dbt Cloud — [sekcja dbt Cloud](#dbt-cloud-zamiast-joba-dbt), a jak uruchomić Airflow lokalnie — [ostatnia sekcja](#airflow-lokalnie--jak-uruchomić).

## Warianty

| Wariant | Jak wygląda | Awaria jednego źródła | Ponowienie jednego źródła | Krok po wszystkich (dbt) | Nowe źródło |
|---|---|---|---|---|---|
| **1. Macierz** (`strategy.matrix`) — wybrany | jeden job `ingest`, GitHub tworzy z niego kopię na każde źródło | pozostałe lecą dalej (przy `fail-fast: false`) | „Re-run failed jobs” powtarza tylko nieudane | `needs: ingest` czeka na całą macierz | jeden wpis w `matrix.include` |
| 2. Osobny job na źródło | siedem prawie identycznych jobów w jednym pliku | pozostałe lecą dalej | jak wyżej | `needs: [nbp, weather, ga4, search_console, hubspot, holidays, sitemap]` | kopiowanie ~20 linii YAML |
| 3. Jeden job z krokami | jeden runner, ingesty po kolei jako kroki | kolejne kroki się nie wykonają (chyba że `continue-on-error`) | tylko cały job | kolejny krok w tym samym jobie | jeden krok |
| 4. Osobny workflow na źródło | siedem plików, każdy z własnym cronem | niezależne | per workflow | trudne: `workflow_run` reaguje na **jeden** z wymienionych workflowów, nie czeka na wszystkie | nowy plik |
| 5. Airflow (Cloud Composer) | DAG: zadania ingestu → `dbt build` | stan `upstream_failed` w zależnych | „Clear” zadania i zależnych | natywnie (zależności w DAG-u) | nowe zadanie w DAG-u |

## Dlaczego macierz

- **Wszystkie ingesty mają ten sam interfejs** (`common/cli.py`: `--project`, `--lookback-days`, …), więc różnią się tylko nazwą modułu i dodatkowymi argumentami (`--property`, `--site`). To dokładnie przypadek, do którego jest macierz: ten sam przepis, inne parametry. Warianty 2 i 4 powielałyby kopie, które z czasem się rozjeżdżają.
- **Izolacja awarii bez dodatkowej logiki.** Timeout API NBP nie zatrzymuje GA4. Domyślnie `fail-fast` jest `true` i anulowałby pozostałe źródła, stąd jawne `false`. W wariancie 3 trzeba by to obchodzić `continue-on-error` na każdym kroku.
- **Ponowienie tylko tego, co padło.** Każde źródło to osobny job, więc `gh run rerun <id> --failed` powtarza jedno źródło; zapis z podmianą zakresu jest idempotentny, więc powtórka jest bezpieczna.
- **Bramka przed dbt.** Job `dbt` ma `needs: [ingest, hubspot]`. Gdy którekolwiek źródło padnie, dbt zostaje pominięty — model nie liczy się na niepełnych danych. To świadomy wybór: lepiej brak świeżego raportu niż raport z dziurą po jednym źródle.
- **Dlaczego nie Airflow:** daje stan per zadanie, datę logiczną przebiegu i backfill jednym poleceniem, ale wymaga billingu i stale działającego środowiska. Przy siedmiu skryptach i jednym kroku dbt to przerost; `needs:` + „Re-run failed jobs” wystarczają. Kiedy Airflow się opłaca: wiersz 6 tabeli w sekcji [„Gdzie uruchamiać ingest”](#gdzie-uruchamiać-ingest).

Koszt macierzy: każdy job osobno instaluje uv i zależności (z cache) i w prywatnym repo jest rozliczany osobno, zaokrąglany w górę do pełnej minuty. Siedem jobów po kilkadziesiąt sekund = ok. 7 minut dziennie zamiast 1–2 w wariancie 3. Przy tej skali bez znaczenia.

## Elementy workflowu i ich powód

| Element | Po co |
|---|---|
| `schedule` 1:41 z `timezone: Europe/Warsaw` | czas polski bez przeliczania na UTC (także po zmianie czasu); noc, bo w dzień runnery są obciążone i przebiegi z harmonogramu bywają opóźnione albo pomijane; minuta inna niż :00, bo szczyt przypada na początek godziny; nie 2:xx, bo przy zmianie czasu ta godzina raz w roku nie istnieje, a raz występuje dwukrotnie |
| `workflow_dispatch` | ręczny przebieg: test po zmianie, nadrobienie dnia |
| `permissions: id-token: write` | job może poprosić GitHuba o token OIDC — bez tego WIF nie zadziała |
| `concurrency` bez anulowania | dwa przebiegi naraz pisałyby do tych samych tabel; drugi czeka |
| `--lookback-days 7` | ostatnie dni pogody, GA4 i Search Console są wstępne; tydzień przerwy nie zostawia luki |
| job `generate-leads`: `needs: ingest` + `if: ${{ !cancelled() }}` | generator HubSpot (leady i deale z kliknięć GA4) po ingeście, także gdy padło inne źródło — potrzebuje tylko GA4, a upsert jest idempotentny |
| job `hubspot` poza macierzą: `needs: generate-leads` + `if: ${{ !cancelled() }}` | ingest HubSpota po generatorze, więc wczorajsze leady trafiają do `raw_hubspot` i martów w tym samym przebiegu — w macierzy biegł przed generatorem i raport dnia pokazywał zero leadów. Biegnie także po awarii generatora, bo pobiera migawkę z API; token `HUBSPOT_ACCESS_TOKEN` dostaje tylko ten job |
| `dbt source freshness` z `if: ${{ !cancelled() }}` | świeżość źródeł sprawdzana także wtedy, gdy `dbt build` padł — stare dane to częsta przyczyna padających testów |
| `google-github-actions/auth` z kontem usługi | Python czyta poświadczenia przez `google.auth.default()` jak lokalnie; GA4 i Search Console widzą znajome konto `ingest-runner` |

Ograniczenia GitHub Actions do pamiętania: przebiegi z harmonogramu bywają opóźnione, a przy dużym obciążeniu część może przepaść; w publicznym repo harmonogram wyłącza się po 60 dniach bez aktywności. Etap 6 (Odoo) działa lokalnie w Dockerze, więc runner GitHuba się do niego nie dostanie — ingest i generator faktur Odoo są poza workflowem i uruchamiane lokalnie; alternatywa to self-hosted runner.

Źródła (sprawdzone 2026-11-18): [składnia: `strategy.fail-fast`, `on.schedule`](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax), [zdarzenia: `schedule`, `workflow_run`](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows), [`needs`](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-jobs), [ponowienie nieudanych jobów](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/re-run-workflows-and-jobs), [czas rozliczany per job](https://docs.github.com/en/actions/how-tos/monitor-workflows/view-job-execution-time), [google-github-actions/auth](https://github.com/google-github-actions/auth).

## Gdzie uruchamiać ingest

Wdrożony jest wiersz 1: [`.github/workflows/pipeline.yml`](../.github/workflows/pipeline.yml), konfiguracja w [`konfiguracja.md`](konfiguracja.md#github-actions); pozostałe są do porównania.

| # | Rozwiązanie | Koszt | Uwierzytelnianie do BigQuery | Kiedy wybrać / ograniczenia |
|:-:|---|---|---|---|
| 1 | **GitHub Actions** (cron) | 0 zł: publiczne repo za darmo, prywatne w limicie GitHub Free | token OIDC → WIF → krótkotrwały token konta usługi, zero kluczy | małe joby, zespół na GitHubie. Cron bywa opóźniony; w publicznym repo wyłącza się po 60 dniach bez aktywności |
| 2 | **Cloud Run job + Cloud Scheduler** | billing; 180 000 vCPU-s miesięcznie i 3 harmonogramy gratis | konto usługi przypięte do joba | standard GCP dla joba wsadowego; brak zależności między jobami |
| 3 | **AWS: ECS Fargate + EventBridge Scheduler** | konto AWS, płacisz za czas zadania | rola IAM → WIF z dostawcą AWS | organizacja na AWS; Lambda tylko do 15 min |
| 4 | **Azure: Container Apps job** | subskrypcja Azure, płacisz za czas | managed identity → WIF z Entra ID | organizacja na Azure; wbudowane ponowienia |
| 5 | **Databricks: Lakeflow Jobs** | workspace Databricks | WIF (dostawca AWS albo Entra ID) | lakehouse na Databricks — tam hurtownią zwykle jest sam Databricks |
| 6 | **Airflow: Cloud Composer** | billing, środowisko płatne także bez uruchomień | konto usługi środowiska | wiele zależnych kroków, backfill zakresu dat, stan całego potoku. Dla kilku skryptów przerost |

## dbt Cloud zamiast joba `dbt`

dbt Cloud uruchamia tylko dbt, nie ingest w Pythonie — mógłby zastąpić wyłącznie job `dbt` z `pipeline.yml`. Sprawdzone 2026-11-29 na planie Developer (darmowy) i odrzucone:

| Wymaganie | Developer (0 zł) | Starter (100 USD za użytkownika miesięcznie) |
|---|---|---|
| `dbt build` po ingestach | tylko z harmonogramu w dbt Cloud — bez Admin API GitHub Actions nie uruchomi joba po zakończeniu ingestów, więc zostaje zgadywanie godziny | Admin API: krok w `pipeline.yml` uruchamia job po `needs: ingest` |
| Uwierzytelnianie do BigQuery | klucz JSON konta usługi wgrany do dbt Cloud (repo nie używa kluczy, WIF ich unika) | jak w Developer |
| Warstwa semantyczna | metryki tylko zdefiniowane, bez API Semantic Layer | API Semantic Layer, 5000 zapytanych metryk miesięcznie |
| Limit | 3000 zbudowanych modeli miesięcznie (projekt: 19 modeli × 30 dni ≈ 570) | 15 000 modeli miesięcznie |

Wniosek: na darmowym planie dbt Cloud dokłada klucz JSON i rozjeżdża zależność ingest → dbt, a niczego nie daje w zamian, bo `dbt build` w GitHub Actions działa już na WIF. Warstwa semantyczna działa lokalnie przez `mf` ([`model/README.md`](../model/README.md#warstwa-semantyczna)).

Źródła: [plany i limity](https://docs.getdbt.com/docs/platform/billing/plans-and-billing), [cennik](https://www.getdbt.com/pricing), [Admin API](https://github.com/dbt-labs/docs.getdbt.com/blob/current/website/docs/docs/dbt-apis/admin-api.md).

## Airflow lokalnie — jak uruchomić

Airflow w tym repo działa lokalnie na Macu, bez płatnego Cloud Composer. Sprawdzone 2026-11-30:

1. **Oficjalny `docker-compose.yaml`** — plik od projektu Apache Airflow stawia osobne kontenery: scheduler, dag-processor, api-server, worker, triggerer, Postgres i Redis (CeleryExecutor). Dokumentacja zastrzega, że to wariant do nauki; na produkcję poleca Kubernetes z Helm chartem.
2. **Astro CLI** — otwartoźródłowe narzędzie firmy Astronomer (komercyjny dostawca Airflow): `astro dev init` i `astro dev start` generują projekt i uruchamiają go w kontenerach z obrazu Astro Runtime, czyli dystrybucji Airflow od Astronomera. To nakładka na Dockera albo Podmana, ułatwiająca też wdrożenie do płatnej chmury Astro.
3. **`airflow standalone`** — `uvx apache-airflow standalone` uruchamia cały Airflow jednym poleceniem bez Dockera, z bazą SQLite i wygenerowanym hasłem administratora. Konfiguracja jest ta sama, ale komponenty nie działają jako osobne usługi, więc wariant najmniej przypomina produkcję.

| | Oficjalny compose — wybrany | Astro CLI | Standalone |
|---|---|---|---|
| Kto utrzymuje | Apache Airflow | Astronomer | Apache Airflow |
| Airflow | czysty Apache Airflow | Astro Runtime | czysty, z PyPI |
| Wymaga | Docker z co najmniej 4 GB RAM (zalecane 8) | Docker albo Podman, `brew install astro` | tylko `uv` |
| Podobieństwo do produkcji | wysokie: osobne usługi, Postgres | wysokie | niskie: jeden proces, SQLite |

Dlaczego compose: czysty Airflow (ten sam co w Cloud Composer), osobne usługi jak na produkcji i osobny projekt compose (`name: api-ingestion-lab-airflow` w pliku), odizolowany od n8n i Odoo. Koszt: 7 kontenerów — przy 8 GB dla Dockera Odoo lepiej na ten czas zatrzymać.

Źródła: [Running Airflow in Docker](https://airflow.apache.org/docs/apache-airflow/stable/howto/docker-compose/index.html), [instalacja i standalone](https://airflow.apache.org/docs/apache-airflow/stable/installation/index.html), [Astro CLI](https://www.astronomer.io/docs/astro/astro-architecture).

## Airflow a GitHub Actions — wnioski z praktyki

Ten sam potok w obu narzędziach: [`pipeline.yml`](../.github/workflows/pipeline.yml) i DAG [`airflow/dags/pipeline.py`](../airflow/dags/pipeline.py) (porównanie linia po linii w [`airflow/README.md`](../airflow/README.md#dag-pipeline-a-pipelineyml)). Stan 2026-12-01, po zbudowaniu i przetestowaniu obu.

| Obszar | GitHub Actions | Airflow (lokalnie) |
|---|---|---|
| Status przebiegu | czerwony, gdy padnie dowolny job | liczony z zadań końcowych — z `ALL_DONE` na końcu awaria ingestu dawała `success`; potrzebne zadanie `watcher` (`ONE_FAILED`) |
| Warunki uruchomienia | `needs` + `if: ${{ !cancelled() }}` | `>>` + `trigger_rule`; reguła działa per zadanie, więc `dbt_source_freshness` rusza nawet przy `upstream_failed` buildu |
| Sekrety | `secrets.*` w ustawieniach repo | Variable szyfrowana kluczem Fernet, maskowana w logach i szablonach |
| Poświadczenia GCP | WIF: token OIDC → konto `ingest-runner`, bez kluczy | zamontowane ADC z Maca; na produkcji konto usługi środowiska |
| Środowisko zadań | świeży runner na każdy job, `uv sync` za każdym razem | wspólny kontener workera; venv znika przy odtworzeniu kontenera |
| Ponowienie jednego kroku | „Re-run failed jobs” | „Clear” zadania i zadań zależnych, bez ponawiania reszty |
| Backfill | ręcznie: ingest z `--start` | `catchup` i backfill po datach logicznych — ale nasze zadania liczą okno od dziś (`--lookback-days`), więc backfill powtórzyłby to samo okno |
| Logi | przy przebiegu w GitHubie | na dysku workera; po zniknięciu kontenera przepadają bez remote logging |
| Widok potoku | lista jobów | graf zależności, siatka przebiegów × zadań, czasy zadań |
| Koszt i dostępność | 0 zł (publiczne repo), działa bez komputera | lokalnie: Mac i Docker muszą działać; Cloud Composer płatny także bez uruchomień |

Wniosek: dla 7 niezależnych ingestów i jednego builda dbt GitHub Actions wystarcza i zostaje produkcyjnym harmonogramem. Airflow zaczyna się opłacać, gdy zadania używają daty logicznej (`{{ ds }}` zamiast okna od dziś) — wtedy backfill i ponowienie konkretnego dnia działają bez zmian w kodzie — albo gdy zależności przestają mieścić się w `needs`. Z Airflow do `pipeline.yml` nie trzeba nic przenosić: GitHub już oznacza przebieg jako nieudany i ma jedną definicję warunków na job.
