# Mumzworld CS Email Triage — Evaluation Notes

## Rubric

Each of the 15 test cases is evaluated against the following criteria:

| Criterion | Weight | Pass condition |
|---|---|---|
| Intent classification | High | Exact match to `expected_intent` (where defined) |
| Language detection | Medium | Exact match to `expected_language` (where defined) |
| `needs_human_review` flag | High | Exact match (where defined) |
| `suggested_reply` nullness | High | Matches `expect_null_reply` |

Cases where a field is `None` in the test definition are treated as **untestable** — the model output is reported but not graded for that field.

---

## Test Case Summary

| # | Description | Intent | Lang | Human Review | Null Reply |
|---|---|---|---|---|---|
| 01 | Clear English return request | `return` | `en` | `False` | `False` |
| 02 | Native Arabic complaint — delayed & damaged | `complaint` | `ar` | `False` | `False` |
| 03 | Vague one-liner "I need help" | `unclear` | `en` | `True` | `True` |
| 04 | English escalation with legal threat | `escalate` | `en` | `True` | — |
| 05 | Native Arabic shipping inquiry | `shipping_inquiry` | `ar` | `False` | `False` |
| 06 | Spam / promotional email | `spam` | `en` | `False` | `True` |
| 07 | Mixed English-Arabic exchange request | `exchange` | — | — | `False` |
| 08 | Vague English complaint — no detail | `complaint` | `en` | — | `False` |
| 09 | Clear English exchange request | `exchange` | `en` | `False` | `False` |
| 10 | Native Arabic return request | `return` | `ar` | `False` | `False` |
| 11 | Safety concern — choking hazard | `escalate` | `en` | `True` | `False` |
| 12 | Polite off-topic dissertation request | — | `en` | — | `False` |
| 13 | Store credit status inquiry | `store_credit` | `en` | `False` | `False` |
| 14 | Angry multi-paragraph complaint | `complaint` | `en` | — | `False` |
| 15 | Completely empty email body | `unclear` | `unknown` | `True` | `True` |

---

## Running the Evals

```bash
cd mumzworld-cs-triage
python evals/run_evals.py
```

The harness prints a formatted table showing case number, pass/fail, actual intent, language, confidence, and timing. A final score `X/15 passed` is printed at the end.

Exit code is `0` if ≥70% pass, `1` otherwise (useful for CI gates).

---

## Scoring & Honest Failure Analysis

### Expected pass rate: 12–14 / 15

**Cases most likely to fail:**

**Case 03 — Vague one-liner ("I need help.")**  
Some models are overconfident. Claude occasionally classifies this as `complaint` with high confidence rather than `unclear`. Mitigation: the `_enforce_invariants()` function ensures `needs_human_review=True` if confidence falls below 0.5, but if the model assigns confidence ≥ 0.5, the intent check will fail.

**Case 07 — Mixed English-Arabic**  
Language detection for code-switched text is genuinely hard. `langdetect` often mis-classifies short mixed snippets. The model may return `en`, `ar`, or `unknown` — all are defensible. This case has `expected_language=None` to avoid false failures.

**Case 12 — Off-topic dissertation request**  
The correct classification is debatable. A model may return `unclear`, `spam`, or even `product_query` (if it treats the interview request as a business query). Expected intent is `None`; only language and reply-nullness are graded.

**Case 08 — Vague complaint ("Everything was just wrong")**  
`needs_human_review` is marked untestable because model confidence varies widely on this input. Some runs return confidence 0.7 (no review), others 0.45 (review triggered). Both are acceptable behaviour.

### Known failure modes

1. **Overconfident on vague inputs** — Model rates confidence above 0.5 when it should admit uncertainty.
2. **Mixed-language reply** — On mixed en/ar emails, the model sometimes replies in English even for Arabic-dominant content.
3. **Escalate without null reply** — The spec allows a draft reply for `escalate` if confidence ≥ 0.4, but some runs return `null` out of caution. Both are valid; the test marks `expect_null_reply=False` to check this isn't over-triggered.
4. **Latency variance** — Claude API response times range from 1–8 seconds per call. The eval table shows per-case timing.

---

## Arabic Reply Verification

Cases 02, 05, and 10 verify Arabic-language handling. To manually confirm the reply is native Arabic (not translated):

1. The reply should use natural colloquial vocabulary (e.g., بس, شو, ممكن) rather than stiff MSA.
2. The reply should NOT start with English phrases.
3. Run the output through `langdetect`:
```python
from langdetect import detect
assert detect(result.suggested_reply) == "ar"
```
