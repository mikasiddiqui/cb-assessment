import pytest
from psycopg import OperationalError

from cb_assessment.tools import (
    list_recent_deployments,
    search_incidents,
    search_knowledge_base,
    search_tickets,
)


def _skip_if_db_unavailable(exc: OperationalError) -> None:
    pytest.skip(f"Postgres is not available: {exc}")


def test_seeded_incident_tool_returns_checkout_incident() -> None:
    try:
        rows = search_incidents("checkout errors", "checkout-api")
    except OperationalError as exc:
        _skip_if_db_unavailable(exc)

    assert rows
    assert rows[0]["id"] == "inc-2026-07-02-checkout-errors"


def test_seeded_deployment_tool_returns_checkout_deployment() -> None:
    try:
        rows = list_recent_deployments("checkout-api")
    except OperationalError as exc:
        _skip_if_db_unavailable(exc)

    assert rows
    assert rows[0]["id"] == "dep-2026-07-02-checkout-v2-18-4"


def test_seeded_ticket_tool_returns_customer_ticket() -> None:
    try:
        rows = search_tickets("checkout failures", "checkout-api")
    except OperationalError as exc:
        _skip_if_db_unavailable(exc)

    assert rows
    assert rows[0]["id"] == "tick-1042"


def test_seeded_knowledge_tool_returns_runbook() -> None:
    try:
        rows = search_knowledge_base("checkout 5xx triage", "checkout-api")
    except OperationalError as exc:
        _skip_if_db_unavailable(exc)

    assert rows
    assert rows[0]["id"] == "kb-checkout-5xx-runbook"
