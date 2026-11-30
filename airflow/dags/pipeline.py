"""Codzienny ingest wszystkich źródeł i dbt — odpowiednik .github/workflows/pipeline.yml."""

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG, CronTriggerTimetable

REPO = "/opt/api-ingestion-lab"

with DAG(
    dag_id="pipeline",
    schedule=CronTriggerTimetable("41 1 * * *", timezone="Europe/Warsaw"),
    start_date=pendulum.datetime(2026, 11, 30, tz="Europe/Warsaw"),
    catchup=False,
    max_active_runs=1,
    tags=["ingest", "dbt"],
):
    uv_sync = BashOperator(
        task_id="uv_sync",
        bash_command="uv sync --frozen --group dbt",
        cwd=REPO,
    )
