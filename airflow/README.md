# airflow — orkiestracja w Airflow lokalnie (Docker na Macu)

DAG `pipeline` robi to samo co [`pipeline.yml`](../.github/workflows/pipeline.yml) w GitHub Actions: 6 ingestów → generator HubSpot → ingest HubSpot → `dbt build` → `dbt source freshness` → raport dnia albo alarm na Slacku ([`slack/alert.py`](../slack/alert.py)). Wariant do nauki orkiestracji bez płatnego Cloud Composer; dlaczego oficjalny `docker-compose.yaml`, a nie Astro CLI czy `airflow standalone` — [`docs/orkiestracja.md`](../docs/orkiestracja.md#airflow-lokalnie--jak-uruchomić). Gdzie co leży i jak biegnie jedno zadanie: [schemat poglądowy](../README.md#schemat-poglądowy-airflow-lokalnie) i [diagram sekwencji](../docs/diagramy-uml.md#diagram-sekwencji-uml-airflow-lokalnie-macbook--docker--api--bigquery).

![DAG pipeline w widoku Graph: uv_sync → 6 ingestów → generate_leads → hubspot → dbt_build → dbt_source_freshness, alert i watcher za wszystkimi zadaniami](../docs/img/airflow-pipeline-graph.png)

Widok Graph w interfejsie Airflow: `alert` i `watcher` zależą od wszystkich zadań, bo reguły wyzwalania patrzą tylko na bezpośrednich poprzedników.

## Struktura

✍️ = plik piszesz ręcznie · ⚙️ = powstaje sam po komendzie (w nawiasie której) · numer = kolejność tworzenia

```
1. docker-compose.yaml   ✍️ oficjalny plik Airflow 3.4.0 + porty na 127.0.0.1, bez przykładów, montowanie repo i ADC, UV_PROJECT_ENVIRONMENT
2. .env                  ✍️ AIRFLOW_UID i FERNET_KEY, poza repo
3. config/airflow.cfg    ⚙️ (docker compose up airflow-init) domyślna konfiguracja, poza repo
4. logs/                 ⚙️ (każde zadanie) logi zadań i dag-processora, poza repo
5. dags/pipeline.py      ✍️ DAG pipeline
```

## Uruchomienie

Wymaga Dockera z co najmniej 4 GB RAM (zalecane 8) i ADC repo z [`docs/konfiguracja.md`](../docs/konfiguracja.md#wspólne-środowisko) (punkty 7–9).

```bash
cd airflow
printf 'AIRFLOW_UID=%s\nFERNET_KEY=%s\n' "$(id -u)" "$(python3 -c 'import base64,os;print(base64.urlsafe_b64encode(os.urandom(32)).decode())')" > .env
mkdir -p dags logs plugins config
docker compose up airflow-init      # baza metadanych i konto airflow/airflow
docker compose up -d                # usługi w tle; interfejs: http://localhost:8080
docker compose exec airflow-worker airflow dags list-import-errors   # "No data found" = DAG wczytany
docker compose exec airflow-worker airflow tasks test pipeline nbp   # jedno zadanie poza harmonogramem
docker compose exec airflow-worker airflow dags test pipeline        # cały DAG w kolejności z grafu
docker compose down                 # zatrzymanie; -v usuwa też bazę metadanych
```

Token HubSpot: Admin → Variables → `HUBSPOT_ACCESS_TOKEN` (wartość z głównego `.env`). Webhook Slacka: Variable `SLACK_WEBHOOK_URL` (adres z aplikacji „Dane pmdata” → Incoming Webhooks, ten sam co sekret w GitHub). Nazwa projektu `api-ingestion-lab-airflow` jest w pliku (`name:`), więc komendy bez `-p` — osobny projekt compose, odizolowany od n8n i Odoo.

## DAG `pipeline` a `pipeline.yml`

| `pipeline.yml` | `dags/pipeline.py` |
|---|---|
| `cron: '41 1 * * *'` + `timezone: Europe/Warsaw` | `CronTriggerTimetable("41 1 * * *", timezone="Europe/Warsaw")` — uruchomienie o 1:41, a nie na końcu przedziału danych |
| `concurrency` bez anulowania | `max_active_runs=1` |
| `actions/checkout` | repo zamontowane w `/opt/api-ingestion-lab` |
| WIF → konto `ingest-runner` | zamontowane ADC repo (impersonation `ingest-runner`) |
| `uv sync --frozen` w każdym jobie | zadanie `uv_sync` raz na przebieg, venv w `/home/airflow/venv` |
| job `ingest` z `strategy.matrix` (6 źródeł) | 6 zadań `BashOperator` z tym samym poleceniem |
| job `hubspot`: `needs: generate-leads` | `generate_leads >> hubspot` |
| `secrets.HUBSPOT_ACCESS_TOKEN` | Variable `HUBSPOT_ACCESS_TOKEN` (szyfrowana kluczem Fernet, maskowana w logach) |
| `needs: ingest`, `needs: [ingest, hubspot]` | `ingest >> generate_leads`, `[*ingest, hubspot] >> dbt_build` |
| `if: ${{ !cancelled() }}` | `trigger_rule=TriggerRule.ALL_DONE` |
| przebieg czerwony, gdy padnie dowolny job | zadanie `watcher` z `TriggerRule.ONE_FAILED` |
| job `alert`: nieudane joby z `toJSON(needs)` + `jq` | zadanie `alert` (`@task.bash`): nieudane zadania z `ti.get_task_states` |
| `secrets.SLACK_WEBHOOK_URL` | Variable `SLACK_WEBHOOK_URL` |

## Decyzje

- **`UV_PROJECT_ENVIRONMENT=/home/airflow/venv`:** bez niej `uv sync` w kontenerze nadpisałby `.venv` z Maca (Python dla macOS) zamontowany razem z repo. Obraz `apache/airflow:3.4.0` ma już `uv`, więc własny `Dockerfile` nie jest potrzebny.
- **`--target-path /tmp/dbt/target`:** `model/` jest zamontowany z Maca — bez tego build z `--target prod` nadpisałby lokalny `target/` z dev i `mf` zacząłby czytać `dw_prod`.
- **`watcher`:** Airflow ustala stan przebiegu po zadaniach końcowych. `generate_leads`, `hubspot`, `dbt_source_freshness` i `alert` mają `ALL_DONE`, więc bez strażnika przebieg z padniętym ingestem był `success` (sprawdzone 2026-12-01).
- **`ti.get_task_states` w zadaniu `alert`:** Airflow 3 nie pozwala kodowi zadania czytać bazy metadanych; stany zadań przebiegu daje Task Execution API (`{run_id: {task_id: stan}}`, sprawdzone w obrazie 3.4.0 2026-12-04). Lista zadań to `upstream_task_ids`, więc nowe zadanie podpięte pod `alert` samo trafia do alarmu.
- **`--lookback-days` i `catchup=False` zamiast okna z daty logicznej:** polecenia są te same co w `pipeline.yml`. Backfill bez dziur dałoby okno liczone od daty logicznej przebiegu, a nie od dziś — `--start {{ macros.ds_add(ds, -6) }} --end {{ ds }}` w ingestach z oknem dat (`nbp`, `weather`, `ga4`, `search_console`, `holidays`) — razem z `catchup=True`, przy którym po ponownym włączeniu Dockera Airflow sam tworzy przebiegi za dni, w których nie działał.
- **Bez Celery-specyficznych zmian:** compose zostaje przy CeleryExecutor (redis + worker) jak w oficjalnym pliku; dokumentacja Airflow zastrzega, że zmiany w nim wymagają wiedzy o Dockerze.

## Ograniczenia

- Venv zadań żyje w kontenerze — po `docker compose up` z odtworzeniem kontenera pierwsze zadanie instaluje zależności od nowa.
- Repo z głównym `.env` (tokeny HubSpot i Odoo) jest widoczne w kontenerze jako plik; do zmiennych środowiskowych trafia tylko Variable z tokenem HubSpot.
- `dbt_source_freshness` uruchamia się także wtedy, gdy `dbt_build` nie ruszył (`upstream_failed`); w GitHub Actions cały job `dbt` byłby wtedy pominięty.
- Tylko lokalnie: harmonogram działa, gdy Mac i Docker są włączone, a DAG odpauzowany. Nocny przebieg produkcyjny nadal robi `pipeline.yml` — przy odpauzowanym DAG-u na `#dane` przychodzą dwa raporty, a link w alarmie z Airflow (`localhost:8080`) otwiera się tylko na Macu.
