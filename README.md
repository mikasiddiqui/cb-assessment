# Incident Triage Agent - CloudBees Agentic Demo

## What this is

This is a small single-agent demo for the CloudBees Agentic Software Engineer assessment. The agent helps triage questions about a service incident by deciding which source to inspect: customer tickets, incidents, deployments, the runbook, or conversation history.

The key agentic behavior is runtime tool choice. The code does not route questions with hardcoded `if/else` branches; the model chooses a tool based on the question and the tool results it observes.

## Why this scenario

Incident triage is small enough to explain in an interview but still requires judgment. A question like "Are customers reporting checkout failures?" should go to tickets, while "What changed recently?" should go to deployments, and "How do we triage this?" should go to the runbook. The controlled failure mode is ticket search becoming unavailable; the agent must observe the failure, use another source if useful, and avoid pretending ticket data was available.

## Stack and framework choice

- Python
- LangChain agent interface
- OpenAI model, configured by `MODEL_ID`
- Postgres for application data
- LangSmith tracing when enabled

I used LangChain because the demo is a single model with tools, and LangChain gives a compact way to expose Python functions as model-callable tools while keeping the control flow readable. I used Postgres because it makes the tools feel like real backend integrations rather than hardcoded strings. LangSmith is the selected observability layer.

## Tools

The agent has five tools:

| Tool | Input | Returns | Used for |
|---|---|---|---|
| `search_tickets` | `query`, optional `service_id`, `limit` | customer ticket rows | customer impact / reports |
| `search_incidents` | `query`, optional `service_id`, `limit` | incident rows | current outage / symptoms |
| `list_recent_deployments` | `service_id`, `limit` | recent deployment rows | recent changes / regressions |
| `search_knowledge_base` | `query`, optional `service_id`, `limit` | runbook/doc rows | mitigation / triage steps |
| `get_conversation_history` | `thread_id`, `limit` | prior messages | conversation context |

## How the flow works

1. The user asks a question.
2. `agent.py` passes the question, system prompt, and tools to the LangChain agent.
3. The model chooses one tool.
4. Python executes the selected tool against Postgres.
5. The tool result goes back to the model.
6. The model either calls another tool or writes the final answer.
7. The CLI prints tool calls and tool results as a simple trace.

The core file is `agent.py`. The database tools live in `cb_assessment/tools.py`. The schema and seed data live in `db/schema.sql` and `db/seed.sql`.

## Persistence

Postgres stores:

- `conversations`
- `messages`
- `services`
- `incidents`
- `deployments`
- `tickets`
- `knowledge_docs`

LangSmith can capture LangChain model and tool traces when enabled. The eval runner scores cases locally. LangSmith is not used as the application database.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill in `OPENAI_API_KEY` in `.env`.

Start Postgres and load the schema plus seed data:

```bash
docker compose up -d postgres
python scripts/setup_db.py
```

The default `DATABASE_URL` is:

```text
postgresql://postgres:postgres@localhost:55432/cb_assessment
```

Port `55432` is used to avoid conflicts with other local Postgres containers.

## Run

```bash
python agent.py "What changed recently for checkout-api?"
python agent.py "How do we triage checkout-api 5xx errors?"
python agent.py "Are customers reporting checkout failures?"
BREAK_TOOL=tickets python agent.py "Are customers reporting checkout failures?"
```

`BREAK_TOOL=tickets` is the demonstrated failure mode. It makes ticket search return a controlled error so the model has to adapt.

## Failure mode

The failure mode is a broken primary data source. For customer-impact questions, tickets are the best source. When `BREAK_TOOL=tickets` is set, `search_tickets` returns a structured error instead of data. The code does not silently choose a fallback; the model sees the failed tool result and decides whether incidents or deployments can provide partial context.

```python
def search_tickets_tool(query: str, service_id: str | None = None, limit: int = 5):
    try:
        return search_tickets(query=query, service_id=service_id, limit=limit)
    except ToolUnavailableError as exc:
        return {"error": str(exc)}
```

The sample run shows the agent first choosing `search_tickets`, observing the error, then falling back to another source and explicitly saying customer tickets were unavailable.

## Testing and evaluation

Run deterministic tests:

```bash
pytest -q
```

These cover:

- unknown tool handling
- controlled ticket-tool failure
- seeded incident search
- seeded deployment lookup
- seeded ticket search
- seeded runbook search

Run seed agent evals:

```bash
python eval/run_eval.py
```

The eval cases score:

- routing accuracy
- recovery behavior
- boundedness
- groundedness

For semantic groundedness, use the optional LLM judge:

```bash
python eval/run_eval.py --judge
```

The judge receives the question, tool calls, tool results, source policy, and final answer. It only checks whether the answer is supported by the evidence.

## Observability

The CLI prints a readable trace:

```text
[tool] search_tickets args={...}
[tool-result] search_tickets: {...}
```

LangSmith traces are emitted by LangChain when these environment variables are set:

```bash
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=cb-assessment
```

## Code walkthrough

See `docs/CODE_WALKTHROUGH.md` for a file-by-file and function-by-function explanation.

## Assumptions and limits

- The demo uses seeded local data, not live incident systems.
- There is one agent, not a multi-agent workflow.
- The CLI is the only interface; no frontend is included.
- The eval set is intentionally small and focused on the assessment behavior.
- A production version would need auth, redaction, richer data connectors, stronger groundedness checks, and CI-based eval gates.

## Sample run

See `sample_run.txt`.
