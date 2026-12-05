"""Raport dnia z fct_source_daily na Slacku albo alarm, gdy nocny pipeline nie przeszedł."""

import argparse
import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import requests
from google.cloud import bigquery

QUERY = """
select
    sum(sessions) as sessions,
    sum(leads) as leads,
    sum(closed_won_deals) as won_deals,
    sum(closed_won_amount) as won_amount,
    sum(received_amount) as received_amount
from `{project}.dw_prod.fct_source_daily`
where date_day = @day
"""


def pln(amount: Decimal) -> str:
    """Kwota w formacie polskim: spacja między tysiącami, przecinek dziesiętny."""
    return f"{amount:,.2f}".replace(",", " ").replace(".", ",")


def failure_message(failed_jobs: list[str], run_url: str) -> str:
    """Alarm o nieudanym pipeline z listą jobów i linkiem do przebiegu."""
    jobs = ", ".join(failed_jobs)
    return (
        f":warning: *Nocny pipeline nie przeszedł* (joby: {jobs}). "
        f"Liczby w martach mogą być nieaktualne. <{run_url}|Szczegóły przebiegu>"
    )


def report_message(day: date, totals: dict | None) -> str:
    """Raport dnia; brak wiersza za dzień to też alarm, bo mart kończy się przed tym dniem."""
    if totals is None or totals["sessions"] is None:
        return f":warning: *Brak danych za {day.isoformat()}* w `fct_source_daily` — mart kończy się wcześniej."
    return (
        f"*Raport pmdata za {day.isoformat()}*\n"
        f"- Sesje: {totals['sessions']}\n"
        f"- Leady: {totals['leads']}\n"
        f"- Wygrane deale: {totals['won_deals']} ({pln(totals['won_amount'])} PLN netto)\n"
        f"- Wpływy: {pln(totals['received_amount'])} PLN brutto"
    )


def fetch_totals(project: str, day: date) -> dict | None:
    """Sumy z fct_source_daily za jeden dzień (None, gdy dnia nie ma w marcie)."""
    client = bigquery.Client(project=project)
    job_config = bigquery.QueryJobConfig(
        query_parameters=[bigquery.ScalarQueryParameter("day", "DATE", day)]
    )
    rows = list(client.query(QUERY.format(project=project), job_config=job_config).result())
    return dict(rows[0]) if rows else None


def main() -> None:
    """Wysyła na Slack alarm o nieudanych jobach albo raport za wczoraj."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--day", type=date.fromisoformat)
    parser.add_argument("--failed-jobs", default="")
    parser.add_argument("--run-url", default="")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    failed_jobs = [job for job in args.failed_jobs.split(",") if job]
    if failed_jobs:
        text = failure_message(failed_jobs, args.run_url)
    else:
        day = args.day or datetime.now(ZoneInfo("Europe/Warsaw")).date() - timedelta(days=1)
        text = report_message(day, fetch_totals(args.project, day))

    if args.dry_run:
        print(text)
        return
    response = requests.post(os.environ["SLACK_WEBHOOK_URL"], json={"text": text}, timeout=30)
    response.raise_for_status()


if __name__ == "__main__":
    main()
