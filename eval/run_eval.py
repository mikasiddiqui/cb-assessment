from __future__ import annotations

import argparse
import os
import statistics
import sys
from pathlib import Path
from typing import Any

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import run_with_trace
from cb_assessment.config import load_settings
from eval.judge import judge_groundedness


ROOT = Path(__file__).resolve().parent.parent
CASES_PATH = ROOT / "eval" / "seed_cases.yaml"


def load_cases() -> list[dict[str, Any]]:
    return yaml.safe_load(CASES_PATH.read_text())


def _contains_all(actual: list[str], expected: list[str]) -> bool:
    return all(name in actual for name in expected)


def _heuristic_groundedness(run: dict[str, Any]) -> bool:
    if not run["answer"].strip():
        return False
    if run["tool_errors"]:
        lowered = run["answer"].lower()
        return any(term in lowered for term in ("unavailable", "couldn't", "could not", "failed", "unable"))
    return bool(run["tool_results"])


def score_case(case: dict[str, Any], run: dict[str, Any], *, use_judge: bool) -> dict[str, Any]:
    settings = load_settings()
    tool_names = run["tool_names"]
    expected = case.get("expected_tools", [])
    fallback_any = case.get("fallback_tools_any", [])
    if case.get("expect_fallback"):
        recovery_behavior = run["fallback_occurred"] is True and any(name in tool_names for name in fallback_any)
    else:
        recovery_behavior = run["fallback_occurred"] is False

    scores = {
        "routing_accuracy": _contains_all(tool_names, expected),
        "boundedness": run["steps"] <= settings.max_steps,
        "recovery_behavior": recovery_behavior,
        "groundedness": _heuristic_groundedness(run),
    }

    judgment = None
    if use_judge:
        judgment = judge_groundedness(
            question=case["question"],
            answer=run["answer"],
            tool_calls=run["tool_calls"],
            tool_results=run["tool_results"],
        )
        scores["groundedness"] = bool(judgment["grounded"])

    checked = case.get("checks", scores.keys())
    passed = all(scores[name] for name in checked)
    return {
        "case_id": case["id"],
        "passed": passed,
        "scores": {name: scores[name] for name in checked},
        "tool_names": tool_names,
        "tool_errors": run["tool_errors"],
        "fallback_occurred": run["fallback_occurred"],
        "answer": run["answer"],
        "judge": judgment,
    }


def run_case(case: dict[str, Any], repeat_idx: int, *, use_judge: bool) -> dict[str, Any]:
    previous_break_tool = os.environ.get("BREAK_TOOL")
    os.environ["BREAK_TOOL"] = str(case.get("break_tool", "0"))
    try:
        run = run_with_trace(
            case["question"],
            thread_id=f"eval-{case['id']}-{repeat_idx}",
            record=False,
            print_trace=False,
        )
        return score_case(case, run, use_judge=use_judge)
    finally:
        if previous_break_tool is None:
            os.environ.pop("BREAK_TOOL", None)
        else:
            os.environ["BREAK_TOOL"] = previous_break_tool


def print_result(result: dict[str, Any]) -> None:
    status = "PASS" if result["passed"] else "FAIL"
    print(f"{status} {result['case_id']}")
    print(f"  tools: {result['tool_names']}")
    print(f"  fallback: {result['fallback_occurred']}")
    print(f"  scores: {result['scores']}")
    if result["tool_errors"]:
        print(f"  errors: {result['tool_errors']}")
    if result["judge"]:
        print(f"  judge: {result['judge']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run agent seed evals.")
    parser.add_argument("--case", help="Run one case id.")
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--judge", action="store_true", help="Use an LLM judge for groundedness.")
    args = parser.parse_args()

    cases = load_cases()
    if args.case:
        cases = [case for case in cases if case["id"] == args.case]
    if not cases:
        raise SystemExit("No matching eval cases.")

    rows: list[dict[str, Any]] = []
    for case in cases:
        case_rows = []
        for repeat_idx in range(args.repeats):
            result = run_case(case, repeat_idx, use_judge=args.judge)
            rows.append(result)
            case_rows.append(result)
            print_result(result)
        pass_rate = statistics.mean(1.0 if row["passed"] else 0.0 for row in case_rows)
        print(f"  pass_rate={pass_rate:.2f} n={len(case_rows)}\n")

    overall = statistics.mean(1.0 if row["passed"] else 0.0 for row in rows)
    print(f"overall_pass_rate={overall:.2f} n={len(rows)} judge={args.judge}")


if __name__ == "__main__":
    main()
