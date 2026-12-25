"""Wspólny zapis do BigQuery: podmiana zakresu dat albo całej tabeli docelowej."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from uuid import uuid4

from google.cloud import bigquery

LOCATION = "EU"


def _client_with_dataset(project: str, dataset: str) -> bigquery.Client:
    """Klient BigQuery + dataset w EU (tworzony przy pierwszym uruchomieniu)."""
    client = bigquery.Client(project=project, location=LOCATION)

    dataset_ref = bigquery.Dataset(f"{project}.{dataset}")
    dataset_ref.location = LOCATION
    existing = client.create_dataset(dataset_ref, exists_ok=True)
    if existing.location != LOCATION:
        raise RuntimeError(
            f"Dataset {project}.{dataset} jest w {existing.location}, oczekiwano {LOCATION}. "
            "Lokalizacji nie da się zmienić: usuń dataset (bq rm -r -f) i uruchom backfill od nowa."
        )
    return client


@contextmanager
def _staging_table(
    client: bigquery.Client, rows: list[dict], *, target: str, schema: list[bigquery.SchemaField]
) -> Iterator[str]:
    """Tabela pomocnicza z `rows` o nazwie unikalnej dla uruchomienia, usuwana po zapisie."""
    dataset, table = target.rsplit(".", 1)
    staging = f"{dataset}._staging_{table}_{uuid4().hex}"
    load_config = bigquery.LoadJobConfig(
        schema=schema,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )
    try:
        client.load_table_from_json(rows, staging, job_config=load_config).result()
        yield staging
    finally:
        client.delete_table(staging, not_found_ok=True)


def replace_table(
    rows: list[dict],
    *,
    project: str,
    dataset: str,
    table: str,
    schema: list[bigquery.SchemaField],
) -> None:
    """Pełne przeładowanie: tabela po zapisie zawiera dokładnie `rows` — migawkę źródła z tej chwili."""
    client = _client_with_dataset(project, dataset)
    target = f"{project}.{dataset}.{table}"
    with _staging_table(client, rows, target=target, schema=schema) as staging:
        client.query(f"CREATE OR REPLACE TABLE `{target}` AS SELECT * FROM `{staging}`").result()


def replace_date_range(
    rows: list[dict],
    *,
    project: str,
    dataset: str,
    table: str,
    schema: list[bigquery.SchemaField],
    date_column: str,
    start: date,
    end: date,
) -> None:
    """Podmienia w tabeli docelowej cały zakres [start, end]; puste `rows` nie usuwają danych, tylko odnawiają tabelę."""
    client = _client_with_dataset(project, dataset)
    target = f"{project}.{dataset}.{table}"
    client.create_table(bigquery.Table(target, schema=schema), exists_ok=True)

    if not rows:
        client.query(f"CREATE OR REPLACE TABLE `{target}` AS SELECT * FROM `{target}`").result()
        return

    query_config = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("start", "DATE", start),
            bigquery.ScalarQueryParameter("end", "DATE", end),
        ],
    )
    with _staging_table(client, rows, target=target, schema=schema) as staging:
        rewrite_sql = f"""
            CREATE OR REPLACE TABLE `{target}` AS
            SELECT * FROM `{target}`
            WHERE {date_column} NOT BETWEEN @start AND @end
            UNION ALL
            SELECT * FROM `{staging}`
        """
        client.query(rewrite_sql, job_config=query_config).result()
