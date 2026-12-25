from datetime import date
from unittest.mock import MagicMock

import pytest
from google.cloud import bigquery

from common import bigquery as common_bigquery
from common.bigquery import replace_date_range, replace_table

SCHEMA = [bigquery.SchemaField("day", "DATE", mode="REQUIRED")]
ROWS = [{"day": "2026-12-24"}]
TARGET = {"project": "p", "dataset": "raw_x", "table": "t", "schema": SCHEMA}
RANGE = {"date_column": "day", "start": date(2026, 12, 17), "end": date(2026, 12, 24)}


@pytest.fixture
def client(monkeypatch):
    fake = MagicMock()
    monkeypatch.setattr(common_bigquery, "_client_with_dataset", lambda project, dataset: fake)
    return fake


def loaded_staging(client) -> str:
    return client.load_table_from_json.call_args.args[1]


def executed_sql(client) -> str:
    return " ".join(client.query.call_args.args[0].split())


def test_replace_date_range_keeps_rows_outside_range_and_adds_staging(client):
    replace_date_range(ROWS, **TARGET, **RANGE)

    staging = loaded_staging(client)
    assert executed_sql(client) == (
        "CREATE OR REPLACE TABLE `p.raw_x.t` AS SELECT * FROM `p.raw_x.t` "
        f"WHERE day NOT BETWEEN @start AND @end UNION ALL SELECT * FROM `{staging}`"
    )
    parameters = client.query.call_args.kwargs["job_config"].query_parameters
    assert {p.name: p.value for p in parameters} == {"start": RANGE["start"], "end": RANGE["end"]}


def test_replace_date_range_without_rows_only_renews_table(client):
    replace_date_range([], **TARGET, **RANGE)

    client.load_table_from_json.assert_not_called()
    assert executed_sql(client) == "CREATE OR REPLACE TABLE `p.raw_x.t` AS SELECT * FROM `p.raw_x.t`"


def test_replace_table_recreates_target_from_staging(client):
    replace_table(ROWS, **TARGET)

    assert executed_sql(client) == f"CREATE OR REPLACE TABLE `p.raw_x.t` AS SELECT * FROM `{loaded_staging(client)}`"


def test_each_run_has_own_staging(client):
    replace_table(ROWS, **TARGET)
    first = loaded_staging(client)
    replace_table(ROWS, **TARGET)

    assert loaded_staging(client) != first


def test_staging_is_deleted_when_rewrite_fails(client):
    client.query.return_value.result.side_effect = RuntimeError("query failed")

    with pytest.raises(RuntimeError, match="query failed"):
        replace_date_range(ROWS, **TARGET, **RANGE)

    client.delete_table.assert_called_once_with(loaded_staging(client), not_found_ok=True)
