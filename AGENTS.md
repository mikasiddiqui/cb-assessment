# AGENTS.md - CloudBees Agentic Assessment

## Project Goal

Complete the CloudBees Agentic Software Engineer take-home with a small, explainable demo: one LLM-driven agent makes a real runtime tool-routing decision, handles one controlled failure mode, and produces traceable output.

## Repo Guidance

Read these first:

- `README.md` - submission overview and run instructions.
- `docs/CODE_WALKTHROUGH.md` - file and function walkthrough.

The implementation is a single-agent Python demo using LangChain, OpenAI, Postgres, and optional LangSmith tracing. Postgres stores application data. The eval runner scores seed cases locally. Do not add a frontend or multi-agent system unless explicitly requested.

## Assessment Rules

- Keep the demo small and defensible.
- The model must choose tools at runtime; do not hardcode question routing.
- Demonstrate exactly one failure mode: `BREAK_TOOL=tickets`.
- Make the tool path visible in CLI output and `sample_run.txt`.
- Keep secrets out of git. `.env` must remain ignored.

## Verification

Before submission, run:

```bash
docker compose up -d postgres
python scripts/setup_db.py
python -m py_compile agent.py cb_assessment/*.py eval/*.py scripts/setup_db.py
pytest -q
python eval/run_eval.py
```

Optional groundedness judge:

```bash
python eval/run_eval.py --case customer_checkout_failures_ticket_outage --judge
```

## Deliverables

- `README.md`
- `REFLECTION.md`
- `sample_run.txt`
- runnable code
- `requirements.txt`
- `.env.example`
- `.gitignore`
