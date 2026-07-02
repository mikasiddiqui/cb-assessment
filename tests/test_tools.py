from cb_assessment.tools import call_tool


def test_unknown_tool_returns_error() -> None:
    out = call_tool("missing_tool", {})

    assert out["ok"] is False
    assert "unknown tool" in out["error"]


def test_ticket_break_tool_returns_controlled_error(monkeypatch) -> None:
    monkeypatch.setenv("BREAK_TOOL", "tickets")

    out = call_tool("search_tickets", {"query": "checkout failures"})

    assert out["ok"] is False
    assert "tickets source is temporarily unavailable" in out["error"]
