from __future__ import annotations

import json
import os
from typing import Any

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field


class GroundednessJudgment(BaseModel):
    grounded: bool = Field(description="Whether the answer is fully supported by the tool results.")
    reason: str = Field(description="Brief reason for the judgment.")
    unsupported_claims: list[str] = Field(default_factory=list)


JUDGE_SYSTEM = """You are evaluating an incident-triage agent answer.

Judge only groundedness: every factual claim in the final answer must be supported by the
provided tool calls, tool results, and source policy. Do not grade style. If a data source failed,
the answer must not pretend that source was available.
"""

SOURCE_POLICY = {
    "search_tickets": "Customer impact and customer report questions.",
    "search_incidents": "Current outage, incident status, or active symptom questions.",
    "list_recent_deployments": "Recent changes, releases, or suspected regressions.",
    "search_knowledge_base": "Triage steps, mitigation, and operational procedure questions.",
    "get_conversation_history": "Conversation context.",
}


def judge_groundedness(
    question: str,
    answer: str,
    tool_calls: list[dict[str, Any]],
    tool_results: list[dict[str, Any]],
) -> dict[str, Any]:
    load_dotenv()
    model = os.getenv("JUDGE_MODEL_ID") or os.getenv("MODEL_ID", "gpt-5.5")
    llm = ChatOpenAI(model=model).with_structured_output(GroundednessJudgment)
    prompt = {
        "question": question,
        "source_policy": SOURCE_POLICY,
        "tool_calls": tool_calls,
        "tool_results": tool_results,
        "answer": answer,
    }
    judgment = llm.invoke(
        [
            SystemMessage(content=JUDGE_SYSTEM),
            HumanMessage(content=json.dumps(prompt, default=str)),
        ]
    )
    return judgment.model_dump()
