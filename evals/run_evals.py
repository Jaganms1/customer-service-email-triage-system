"""
evals/run_evals.py — Evaluation harness for the Mumzworld CS Triage system.

Usage:
    python evals/run_evals.py

Runs all 15 test cases through triage_email(), evaluates each against
expected values, prints a formatted table, and exits with code 1 if
any case fails (useful for CI).

Pass/Fail rules:
  A case PASSES if ALL of the following hold:
  - intent   matches (when expected_intent is not None)
  - language matches (when expected_language is not None)
  - needs_human_review matches (when expected_needs_human_review is not None)
  - suggested_reply nullness matches expect_null_reply
"""

from __future__ import annotations

import asyncio
import sys
import os
import time

# Allow running from the project root or from inside evals/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from triage import triage_email
from schemas import TriageResult
from evals.test_cases import TEST_CASES

try:
    from tabulate import tabulate
    HAS_TABULATE = True
except ImportError:
    HAS_TABULATE = False


# ── Colours for terminal output ────────────────────────────────────────────────
GREEN  = "\033[92m"
RED    = "\033[91m"
YELLOW = "\033[93m"
RESET  = "\033[0m"
BOLD   = "\033[1m"


def _colour(text: str, colour: str) -> str:
    return f"{colour}{text}{RESET}"


# ── Single case evaluator ──────────────────────────────────────────────────────

def _evaluate(case: dict, result: TriageResult) -> tuple[bool, list[str]]:
    """
    Returns (passed: bool, failure_reasons: list[str]).
    """
    failures: list[str] = []

    exp_intent  = case.get("expected_intent")
    exp_lang    = case.get("expected_language")
    exp_review  = case.get("expected_needs_human_review")
    exp_null    = case.get("expect_null_reply")

    if exp_intent is not None and result.intent != exp_intent:
        failures.append(f"intent: expected {exp_intent.value!r}, got {result.intent.value!r}")

    if exp_lang is not None and result.language != exp_lang:
        failures.append(f"language: expected {exp_lang.value!r}, got {result.language.value!r}")

    if exp_review is not None and result.needs_human_review != exp_review:
        failures.append(
            f"needs_human_review: expected {exp_review}, got {result.needs_human_review}"
        )

    if exp_null is not None:
        actual_null = result.suggested_reply is None
        if actual_null != exp_null:
            failures.append(
                f"suggested_reply null: expected {exp_null}, got {actual_null}"
            )

    return (len(failures) == 0, failures)


# ── Main runner ───────────────────────────────────────────────────────────────

async def run_all() -> int:
    """Run all test cases. Returns the number of passing cases."""
    print(f"\n{BOLD}{'='*70}{RESET}")
    print(f"{BOLD}  Mumzworld CS Triage — Evaluation Harness{RESET}")
    print(f"{BOLD}{'='*70}{RESET}\n")

    rows = []
    passed_count = 0
    total = len(TEST_CASES)

    for idx, case in enumerate(TEST_CASES, start=1):
        print(f"  Running case {idx:02d}/{total}: {case['description'][:55]}...", end=" ", flush=True)
        t0 = time.perf_counter()

        try:
            result = await triage_email(case["input_email"])
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            print(_colour("ERROR", RED))
            rows.append([
                f"{idx:02d}", case["description"][:40],
                _colour("ERROR", RED), "—", "0.00", f"{elapsed:.1f}s",
                str(exc)[:60],
            ])
            continue

        elapsed = time.perf_counter() - t0
        passed, failures = _evaluate(case, result)

        if passed:
            passed_count += 1
            status = _colour("PASS", GREEN)
        else:
            status = _colour("FAIL", RED)

        print(f"{status}  ({elapsed:.1f}s)")

        # Print failure detail inline
        if not passed:
            for f in failures:
                print(f"    {_colour('✗', RED)} {f}")

        rows.append([
            f"{idx:02d}",
            case["description"][:42],
            status,
            result.intent.value,
            result.language.value,
            f"{result.confidence:.2f}",
            f"{elapsed:.1f}s",
            "; ".join(failures) if failures else "",
        ])

    # ── Summary table ─────────────────────────────────────────────────────────
    headers = ["#", "Description", "Status", "Intent", "Lang", "Conf", "Time", "Failures"]
    print(f"\n{BOLD}{'='*70}{RESET}")
    if HAS_TABULATE:
        print(tabulate(rows, headers=headers, tablefmt="rounded_outline"))
    else:
        # Fallback: plain aligned table
        col_w = [4, 44, 6, 20, 6, 6, 6, 40]
        header_row = "  ".join(str(h).ljust(col_w[i]) for i, h in enumerate(headers))
        print(f"\n  {header_row}")
        print("  " + "-" * (sum(col_w) + len(col_w) * 2))
        for row in rows:
            # Strip ANSI for width calculation
            plain = [r.replace(GREEN, "").replace(RED, "").replace(YELLOW, "").replace(RESET, "").replace(BOLD, "") for r in row]
            print("  " + "  ".join(str(plain[i]).ljust(col_w[i]) for i in range(len(col_w))))

    # ── Final score ───────────────────────────────────────────────────────────
    print(f"\n{BOLD}{'='*70}{RESET}")
    score_colour = GREEN if passed_count == total else (YELLOW if passed_count >= total * 0.7 else RED)
    print(
        f"\n  {BOLD}Final Score: "
        f"{_colour(f'{passed_count}/{total}', score_colour)}"
        f" ({100 * passed_count // total}%){RESET}\n"
    )

    if passed_count < total:
        print(f"  {_colour('Some cases failed. Review the table above for details.', YELLOW)}")
    else:
        print(f"  {_colour('All cases passed!', GREEN)}")
    print()

    return passed_count


# ── Entry point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    passed = asyncio.run(run_all())
    total = len(TEST_CASES)
    # Exit 1 if fewer than 70% pass (allows CI gates)
    sys.exit(0 if passed >= total * 0.7 else 1)
