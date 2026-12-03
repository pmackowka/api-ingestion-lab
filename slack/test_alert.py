from datetime import date
from decimal import Decimal

from slack.alert import failure_message, pln, report_message


def test_pln_uses_space_thousands_and_comma_decimals():
    assert pln(Decimal("33947.99")) == "33 947,99"
    assert pln(Decimal("0")) == "0,00"


def test_report_message_lists_day_totals():
    totals = {
        "sessions": 7,
        "leads": 1,
        "won_deals": 1,
        "won_amount": Decimal("9600"),
        "received_amount": Decimal("12299.99"),
    }

    assert report_message(date(2026, 11, 23), totals) == (
        "*Raport pmdata za 2026-11-23*\n"
        "- Sesje: 7\n"
        "- Leady: 1\n"
        "- Wygrane deale: 1 (9 600,00 PLN netto)\n"
        "- Wpływy: 12 299,99 PLN brutto"
    )


def test_report_message_warns_when_day_is_missing_from_mart():
    empty = {"sessions": None, "leads": None, "won_deals": None, "won_amount": None, "received_amount": None}

    assert report_message(date(2030, 1, 1), empty).startswith(":warning: *Brak danych za 2030-01-01*")


def test_failure_message_names_jobs_and_links_run():
    message = failure_message(["ingest", "dbt"], "https://example.invalid/run")

    assert "joby: ingest, dbt" in message
    assert "<https://example.invalid/run|" in message
