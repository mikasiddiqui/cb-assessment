from __future__ import annotations

from typing import Any

from cb_assessment.config import load_settings
from cb_assessment.db import execute, fetch_all, first


class ToolUnavailableError(RuntimeError):
    """Raised when a demo tool is deliberately unavailable."""


def _limit(value: int, default: int = 5, maximum: int = 10) -> int:
    if value <= 0:
        return default
    return min(value, maximum)


def _break_if_configured(tool_name: str) -> None:
    if load_settings().break_tool == tool_name:
        raise ToolUnavailableError(f"{tool_name} source is temporarily unavailable")


def search_incidents(query: str, service_id: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    return fetch_all(
        """
        select id, service_id, title, severity, status, summary, started_at
        from incidents
        where (%(service_id)s::text is null or service_id = %(service_id)s::text)
          and to_tsvector('english', title || ' ' || summary)
              @@ websearch_to_tsquery('english', %(query)s)
        order by started_at desc
        limit %(limit)s
        """,
        {"query": query, "service_id": service_id, "limit": _limit(limit)},
    )


def list_recent_deployments(service_id: str, limit: int = 5) -> list[dict[str, Any]]:
    return fetch_all(
        """
        select id, service_id, version, environment, status, summary, deployed_at
        from deployments
        where service_id = %(service_id)s
        order by deployed_at desc
        limit %(limit)s
        """,
        {"service_id": service_id, "limit": _limit(limit)},
    )


def search_tickets(query: str, service_id: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    _break_if_configured("tickets")
    return fetch_all(
        """
        select id, service_id, customer, priority, status, title, body, created_at
        from tickets
        where (%(service_id)s::text is null or service_id = %(service_id)s::text)
          and to_tsvector('english', title || ' ' || body)
              @@ websearch_to_tsquery('english', %(query)s)
        order by created_at desc
        limit %(limit)s
        """,
        {"query": query, "service_id": service_id, "limit": _limit(limit)},
    )


def search_knowledge_base(
    query: str,
    service_id: str | None = None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    return fetch_all(
        """
        select id, service_id, doc_type, title, body, tags, updated_at
        from knowledge_docs
        where (%(service_id)s::text is null or service_id = %(service_id)s::text)
          and to_tsvector('english', title || ' ' || body)
              @@ websearch_to_tsquery('english', %(query)s)
        order by updated_at desc
        limit %(limit)s
        """,
        {"query": query, "service_id": service_id, "limit": _limit(limit)},
    )


def get_conversation_history(thread_id: str, limit: int = 10) -> list[dict[str, Any]]:
    return fetch_all(
        """
        select m.role, m.content, m.created_at
        from conversations c
        join messages m on m.conversation_id = c.id
        where c.thread_id = %(thread_id)s
        order by m.created_at desc
        limit %(limit)s
        """,
        {"thread_id": thread_id, "limit": _limit(limit, default=10, maximum=20)},
    )


def record_message(
    thread_id: str,
    role: str,
    content: str,
    title: str | None = None,
) -> None:
    execute(
        """
        insert into conversations (thread_id, title)
        values (%(thread_id)s, %(title)s)
        on conflict (thread_id) do update set
          title = coalesce(conversations.title, excluded.title),
          updated_at = now()
        """,
        {"thread_id": thread_id, "title": title},
    )
    conversation = first(
        fetch_all(
            "select id from conversations where thread_id = %(thread_id)s",
            {"thread_id": thread_id},
        )
    )
    if conversation is None:
        raise RuntimeError(f"conversation not found for thread_id={thread_id}")
    execute(
        """
        insert into messages (conversation_id, role, content)
        values (%(conversation_id)s, %(role)s, %(content)s)
        """,
        {
            "conversation_id": conversation["id"],
            "role": role,
            "content": content,
        },
    )


TOOLS = {
    "search_incidents": search_incidents,
    "list_recent_deployments": list_recent_deployments,
    "search_tickets": search_tickets,
    "search_knowledge_base": search_knowledge_base,
    "get_conversation_history": get_conversation_history,
}


def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    tool = TOOLS.get(name)
    if tool is None:
        return {"ok": False, "error": f"unknown tool: {name}"}
    try:
        return {"ok": True, "data": tool(**arguments)}
    except ToolUnavailableError as exc:
        return {"ok": False, "error": str(exc)}
