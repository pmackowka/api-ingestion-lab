"""Codzienny ingest wszystkich źródeł i dbt — odpowiednik .github/workflows/pipeline.yml."""

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, CronTriggerTimetable, TriggerRule, task

REPO = "/opt/api-ingestion-lab"
PROJECT = "api-ingestion-lab-bq"
LOOKBACK_DAYS = 7
DBT = "uv run --frozen --group dbt dbt"
DBT_PATHS = "--target-path /tmp/dbt/target --log-path /tmp/dbt/logs"
# Backfill bez dziur: okno 7 dni liczone od daty logicznej przebiegu (ds), a nie od dziś.
# Zastąpiłoby --lookback-days w ingestach z oknem dat (nbp, weather, ga4, search_console, holidays).
# WINDOW = "--start {{ macros.ds_add(ds, -6) }} --end {{ ds }}"

with DAG(
    dag_id="pipeline",
    schedule=CronTriggerTimetable("41 1 * * *", timezone="Europe/Warsaw"),
    start_date=pendulum.datetime(2026, 11, 30, tz="Europe/Warsaw"),
    catchup=False,
    # catchup=True: po ponownym włączeniu Dockera Airflow sam utworzy przebiegi za dni, w których nie działał.
    max_active_runs=1,
    tags=["ingest", "dbt"],
):
    uv_sync = BashOperator(
        task_id="uv_sync",
        bash_command="uv sync --frozen --group dbt",
        cwd=REPO,
    )

    nbp = BashOperator(
        task_id="nbp",
        bash_command=f"uv run --frozen python -m nbp.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
    )

    weather = BashOperator(
        task_id="weather",
        bash_command=f"uv run --frozen python -m weather.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
    )

    ga4 = BashOperator(
        task_id="ga4",
        bash_command=f"uv run --frozen python -m ga4.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS} --property 539646739",
        cwd=REPO,
    )

    search_console = BashOperator(
        task_id="search_console",
        bash_command=f"uv run --frozen python -m search_console.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS} --site sc-domain:pmdata.pl",
        cwd=REPO,
    )

    hubspot = BashOperator(
        task_id="hubspot",
        bash_command=f"uv run --frozen python -m hubspot.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
        env={"HUBSPOT_ACCESS_TOKEN": "{{ var.value.HUBSPOT_ACCESS_TOKEN }}"},
        append_env=True,
        trigger_rule=TriggerRule.ALL_DONE,
    )

    holidays = BashOperator(
        task_id="holidays",
        bash_command=f"uv run --frozen python -m holidays.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
    )

    sitemap = BashOperator(
        task_id="sitemap",
        bash_command=f"uv run --frozen python -m sitemap.ingest --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
    )

    generate_leads = BashOperator(
        task_id="generate_leads",
        bash_command=f"uv run --frozen python -m hubspot.generate --project {PROJECT} --lookback-days {LOOKBACK_DAYS}",
        cwd=REPO,
        env={"HUBSPOT_ACCESS_TOKEN": "{{ var.value.HUBSPOT_ACCESS_TOKEN }}"},
        append_env=True,
        trigger_rule=TriggerRule.ALL_DONE,
    )

    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"{DBT} deps && {DBT} build --target prod {DBT_PATHS}",
        cwd=f"{REPO}/model",
    )

    dbt_source_freshness = BashOperator(
        task_id="dbt_source_freshness",
        bash_command=f"{DBT} source freshness --target prod {DBT_PATHS}",
        cwd=f"{REPO}/model",
        trigger_rule=TriggerRule.ALL_DONE,
    )

    ingest = [nbp, weather, ga4, search_console, holidays, sitemap]
    uv_sync >> ingest
    ingest >> generate_leads >> hubspot
    [*ingest, hubspot] >> dbt_build >> dbt_source_freshness

    watcher = BashOperator(
        task_id="watcher",
        bash_command="echo 'Co najmniej jedno zadanie padło' && exit 1",
        trigger_rule=TriggerRule.ONE_FAILED,
    )
    [uv_sync, *ingest, generate_leads, hubspot, dbt_build, dbt_source_freshness] >> watcher

    @task.bash(
        trigger_rule=TriggerRule.ALL_DONE,
        cwd=REPO,
        env={"SLACK_WEBHOOK_URL": "{{ var.value.SLACK_WEBHOOK_URL }}"},
        append_env=True,
    )
    def alert(ti, dag_run):
        """Raport dnia albo alarm z nazwami zadań, które nie skończyły się sukcesem."""
        states = ti.get_task_states(dag_id=ti.dag_id, run_ids=[dag_run.run_id])[dag_run.run_id]
        failed = ",".join(sorted(t for t in ti.task.upstream_task_ids if states.get(t) != "success"))
        return f'uv run --frozen python -m slack.alert --project {PROJECT} --failed-jobs "{failed}" --run-url "{ti.log_url}"'

    [uv_sync, *ingest, generate_leads, hubspot, dbt_build, dbt_source_freshness] >> alert()
