# Code Walkthrough

## Project shape

This repo is a small incident-triage agent.

The important files are:

- `agent.py` - the single LLM agent and CLI entrypoint.
- `cb_assessment/tools.py` - Python functions the agent can call as tools.
- `cb_assessment/db.py` - small Postgres helper functions.
- `cb_assessment/config.py` - reads environment variables from `.env`.
- `db/schema.sql` - database tables and indexes.
- `db/seed.sql` - demo data for `checkout-api`.
- `eval/seed_cases.yaml` - eval cases.
- `eval/run_eval.py` - deterministic eval runner.
- `eval/judge.py` - optional LLM-as-judge for groundedness.
- `tests/` - unit and DB-backed tests.

## Runtime flow

1. The user runs `python agent.py "question"`.
2. `agent.py` loads `.env`, builds a LangChain agent, and gives it the system prompt plus tools.
3. The model chooses a tool based on the question.
4. The tool queries Postgres and returns rows, or returns an error for the controlled failure.
5. The model sees the tool result and either calls another tool or writes the answer.
6. `agent.py` prints a simple trace showing tool calls and tool results.
7. The user and assistant messages are stored in Postgres.

## `agent.py`

`SYSTEM_PROMPT`

Defines the agent's job and routing policy. This is where the model is told which source is appropriate for each question type. It also says not to fabricate if a tool fails.

Tool wrappers:

- `search_incidents_tool(...)`
- `list_recent_deployments_tool(...)`
- `search_tickets_tool(...)`
- `search_knowledge_base_tool(...)`
- `get_conversation_history_tool(...)`

Each wrapper is decorated with LangChain's `@tool`, which makes it callable by the model. The wrappers are intentionally thin: they call the real functions in `cb_assessment/tools.py`.

`search_tickets_tool(...)`

This wrapper catches `ToolUnavailableError` and returns `{"error": "..."}`. That is the demonstrated failure mode. The error is returned to the model instead of being hidden by code.

`build_agent()`

Loads `.env`, reads `MODEL_ID`, and creates the LangChain agent:

```python
create_agent(model=model, tools=TOOLS, system_prompt=SYSTEM_PROMPT)
```

`run_with_trace(...)`

Runs one question through the agent and returns structured data:

- final answer
- tool names
- tool calls
- tool results
- tool errors
- fallback status
- step count

The eval runner uses this structured trace.

`run(...)`

Small CLI-friendly wrapper around `run_with_trace(...)`. It prints the trace and returns only the answer.

## `cb_assessment/tools.py`

This file contains the real backend functions.

`search_incidents(query, service_id, limit)`

Searches incident records with Postgres full-text search. Used for outage and current-state questions.

`list_recent_deployments(service_id, limit)`

Lists recent deployments for a service. Used for recent-change and regression questions.

`search_tickets(query, service_id, limit)`

Searches customer tickets. Used for customer impact questions. If `BREAK_TOOL=tickets`, this raises `ToolUnavailableError`.

`search_knowledge_base(query, service_id, limit)`

Searches runbooks and operational docs. Used for mitigation and triage questions.

`get_conversation_history(thread_id, limit)`

Reads previous user and assistant messages from Postgres.

`record_message(...)`

Creates or updates a conversation and inserts a message row. This is simple application persistence.

`call_tool(...)`

Small helper used by tests. It executes a named tool and returns a consistent `{ok, data/error}` shape.

## Database

`db/schema.sql` creates:

- `conversations`
- `messages`
- `services`
- `incidents`
- `deployments`
- `tickets`
- `knowledge_docs`

It also creates indexes for common lookups and full-text search indexes for tickets, incidents, and knowledge docs.

`db/seed.sql` inserts one compact fixture set:

- service: `checkout-api`
- incident: elevated checkout errors
- deployment: payment retry and gateway timeout changes
- ticket: customer checkout failures
- runbook: checkout 5xx triage steps

## Evaluation

`eval/seed_cases.yaml`

Defines the expected behavior for four cases:

- recent-change question should use deployments
- triage question should use the knowledge base
- customer-impact question should use tickets
- customer-impact question with `BREAK_TOOL=tickets` should recover with another source

`eval/run_eval.py`

Runs those cases and scores:

- `routing_accuracy` - expected tool was called
- `recovery_behavior` - failure case fell back after the error
- `boundedness` - step count stayed under `MAX_STEPS`
- `groundedness` - answer had evidence from tool results

The default eval is deterministic and does not use an LLM judge.

`eval/judge.py`

Optional LLM-as-judge for groundedness:

```bash
python eval/run_eval.py --judge
```

The judge sees the question, source policy, tool calls, tool results, and final answer. It checks whether the final answer is supported by the evidence.

## Tests

`tests/test_tools.py`

Checks tool dispatch behavior:

- unknown tool returns an error
- `BREAK_TOOL=tickets` causes a controlled ticket-tool failure

`tests/test_db_tools.py`

Checks seeded Postgres data:

- incident search returns the seeded incident
- deployment lookup returns the seeded deployment
- ticket search returns the seeded ticket
- knowledge search returns the seeded runbook

If Postgres is not running, these DB tests skip instead of failing.

## Observability

There are two observability layers:

1. CLI trace output:

```text
[tool] search_tickets args={...}
[tool-result] search_tickets: {...}
```

2. LangSmith tracing:

Set these in `.env`:

```bash
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=...
LANGSMITH_PROJECT=cb-assessment
```

## Main commands

```bash
docker compose up -d postgres
python scripts/setup_db.py
python agent.py "What changed recently for checkout-api?"
BREAK_TOOL=tickets python agent.py "Are customers reporting checkout failures?"
pytest -q
python eval/run_eval.py
python eval/run_eval.py --judge
```
