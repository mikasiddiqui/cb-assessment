from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

from cb_assessment.config import load_settings
from cb_assessment.tools import (
    ToolUnavailableError,
    get_conversation_history,
    list_recent_deployments,
    record_message,
    search_incidents,
    search_knowledge_base,
    search_tickets,
)


SYSTEM_PROMPT = """You are a single-agent incident triage assistant.

Answer questions about the checkout-api service using the provided tools.

Routing policy:
- Customer impact or customer reports -> search_tickets.
- Current outage, incident status, or active symptoms -> search_incidents.
- Recent changes, releases, or suspected regressions -> list_recent_deployments.
- Triage steps, mitigation, or operational procedure -> search_knowledge_base.
- Conversation context -> get_conversation_history.

Rules:
1. Choose tools based on the user's question and observed tool results.
2. If a tool returns an error or unusable data, do not invent facts. Decide whether another
   source can answer partially, and clearly say what was unavailable.
3. If the primary source for a question is unavailable, make at least one relevant fallback tool
   call before answering when another source could provide partial context. For customer-impact
   questions with ticket search unavailable, incidents or recent deployments can provide partial
   operational context. If incident search returns no matching rows, check recent deployments
   before answering.
4. In the final answer, name the source(s) used and briefly explain why you chose them.
"""


@tool("search_incidents")
def search_incidents_tool(query: str, service_id: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Search incident records. Use for outage/current-state questions."""
    return search_incidents(query=query, service_id=service_id, limit=limit)


@tool("list_recent_deployments")
def list_recent_deployments_tool(service_id: str, limit: int = 5) -> list[dict[str, Any]]:
    """List recent deployments. Use for recent-change or regression questions."""
    return list_recent_deployments(service_id=service_id, limit=limit)


@tool("search_tickets")
def search_tickets_tool(query: str, service_id: str | None = None, limit: int = 5) -> list[dict[str, Any]] | dict[str, str]:
    """Search customer tickets. Use for customer-impact or customer-report questions."""
    try:
        return search_tickets(query=query, service_id=service_id, limit=limit)
    except ToolUnavailableError as exc:
        return {"error": str(exc)}


@tool("search_knowledge_base")
def search_knowledge_base_tool(query: str, service_id: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Search operational docs and runbooks. Use for triage, mitigation, or how-to questions."""
    return search_knowledge_base(query=query, service_id=service_id, limit=limit)


@tool("get_conversation_history")
def get_conversation_history_tool(thread_id: str, limit: int = 10) -> list[dict[str, Any]]:
    """Fetch recent messages for a conversation thread."""
    return get_conversation_history(thread_id=thread_id, limit=limit)


TOOLS = [
    search_incidents_tool,
    list_recent_deployments_tool,
    search_tickets_tool,
    search_knowledge_base_tool,
    get_conversation_history_tool,
]


def build_agent():
    load_dotenv()
    model = os.getenv("MODEL_ID", "gpt-5.5")
    return create_agent(model=model, tools=TOOLS, system_prompt=SYSTEM_PROMPT)


def _message_text(message: AIMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return "\n".join(str(part) for part in content)


def _is_tool_error(content: str) -> bool:
    stripped = content.strip().lower()
    return (
        stripped.startswith('{"error"')
        or stripped.startswith("{'error'")
        or "source is temporarily unavailable" in stripped
    )


def _extract_trace(messages: list[Any]) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    tool_calls: list[dict[str, Any]] = []
    tool_results: list[dict[str, Any]] = []
    tool_errors: list[dict[str, str]] = []

    for message in messages:
        if isinstance(message, AIMessage) and message.tool_calls:
            for call in message.tool_calls:
                event = {"type": "tool_call", "name": call["name"], "args": call["args"]}
                events.append(event)
                tool_calls.append(event)
        elif isinstance(message, ToolMessage):
            content = str(message.content)
            is_error = _is_tool_error(content)
            result = {
                "type": "tool_result",
                "name": message.name,
                "content": content,
                "is_error": is_error,
            }
            events.append(result)
            tool_results.append(result)
            if is_error:
                tool_errors.append({"tool": str(message.name), "error": content})

    first_error_idx = next(
        (idx for idx, event in enumerate(events) if event["type"] == "tool_result" and event["is_error"]),
        None,
    )
    fallback_occurred = (
        first_error_idx is not None
        and any(event["type"] == "tool_call" for event in events[first_error_idx + 1 :])
    )
    return {
        "events": events,
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "tool_errors": tool_errors,
        "tool_names": [call["name"] for call in tool_calls],
        "steps": len(tool_calls),
        "fallback_occurred": fallback_occurred,
    }


def _print_trace(trace: dict[str, Any]) -> None:
    for event in trace["events"]:
        if event["type"] == "tool_call":
            print(f"[tool] {event['name']} args={event['args']}")
        elif event["type"] == "tool_result":
            print(f"[tool-result] {event['name']}: {event['content']}")


def run_with_trace(
    question: str,
    thread_id: str = "default",
    *,
    record: bool = True,
    print_trace: bool = False,
) -> dict[str, Any]:
    agent = build_agent()
    settings = load_settings()
    if record:
        record_message(thread_id=thread_id, role="user", content=question, title=question[:80])
    result = agent.invoke(
        {"messages": [HumanMessage(content=question)]},
        {
            "configurable": {"thread_id": thread_id},
            "recursion_limit": max(settings.max_steps * 2 + 2, 8),
        },
    )
    messages = result["messages"]
    trace = _extract_trace(messages)
    if print_trace:
        _print_trace(trace)
    answer = _message_text(messages[-1])
    if record:
        record_message(thread_id=thread_id, role="assistant", content=answer)
    return {
        "question": question,
        "answer": answer,
        **trace,
    }


def run(question: str, thread_id: str = "default") -> str:
    result = run_with_trace(question, thread_id=thread_id, print_trace=True)
    return result["answer"]


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run the CloudBees incident triage agent.")
    parser.add_argument("question", nargs="?", default="What changed recently for checkout-api?")
    parser.add_argument("--thread-id", default="default")
    args = parser.parse_args()

    print(run(args.question, thread_id=args.thread_id))


if __name__ == "__main__":
    main()
