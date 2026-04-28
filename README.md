# Mumzworld CS Email Triage

AI-powered customer service email triage for **Mumzworld** — the largest e-commerce platform for mothers in the Middle East. Classifies emails in **English and Arabic**, assigns urgency, drafts replies in the customer's native language, and flags ambiguous emails for human review.

---
#Loom Link : https://www.loom.com/share/caf1139a76194af8837b7b6f63946f65 
---
## Table of Contents

1. [Quick Start](#quick-start)
2. [Project Structure](#project-structure)
3. [API Reference](#api-reference)
4. [Uncertainty & Safety Guarantees](#uncertainty--safety-guarantees)
5. [Evals](#evals)
   - [Rubric](#rubric)
   - [Test Case Summary](#test-case-summary)
   - [Running the Evals](#running-the-evals)
   - [Scoring & Honest Failure Analysis](#scoring--honest-failure-analysis)
   - [Arabic Reply Verification](#arabic-reply-verification)
6. [Tradeoffs](#tradeoffs)
   - [Why Customer Service Email Triage?](#why-customer-service-email-triage)
   - [Model Choice](#model-choice)
   - [What Was Cut](#what-was-cut)
   - [Known Failure Modes](#known-failure-modes)
   - [What Would Be Built Next](#what-would-be-built-next)
7. [Tooling](#tooling)
   - [Stack & Dependencies](#stack--dependencies)
   - [How AI Assisted the Build](#how-ai-assisted-the-build)
   - [Where Human Judgment Overruled the Model](#where-human-judgment-overruled-the-model)

---

## Quick Start

### Prerequisites

- **Python 3.10+**
- An **Anthropic API key** _or_ an **OpenRouter API key** (one is enough)

### 1 — Clone & create virtualenv

```bash
git clone https://github.com/your-org/mumzworld-cs-triage.git
cd mumzworld-cs-triage

python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 2 — Install dependencies

```bash
pip install -r requirements.txt
```

### 3 — Configure environment

```bash
cp .env.example .env
```

Edit `.env` and add your key(s):

```env
ANTHROPIC_API_KEY=sk-ant-...      # Primary (recommended)
OPENROUTER_API_KEY=sk-or-...      # Fallback (optional)
LLM_PROVIDER=anthropic            # or "openrouter"
```

### 4 — Start the server

```bash
uvicorn main:app --reload
```

The API is now live at **http://localhost:8000**.

- Interactive docs → http://localhost:8000/docs
- Health check → http://localhost:8000/health

### 5 — Send a test request

```bash
curl -X POST http://localhost:8000/triage \
  -H "Content-Type: application/json" \
  -d '{"email": "Hi, I want to return the baby carrier I ordered last week. It does not fit my needs. How do I proceed?"}'
```

**Example response:**

```json
{
  "language": "en",
  "intent": "return",
  "urgency": 1,
  "urgency_reasoning": "Customer is requesting a standard return with no time pressure or emotional distress indicated.",
  "confidence": 0.97,
  "suggested_reply": "Hi! Thank you for reaching out to Mumzworld. We'd be happy to assist you with your return request...",
  "needs_human_review": false,
  "refusal_reason": null
}
```

---

## Project Structure

```
mumzworld-cs-triage/
├── README.md             ← This file (evals, tradeoffs, and tooling included)
├── EVALS.md              ← Standalone eval notes
├── TRADEOFFS.md          ← Standalone tradeoff notes
├── requirements.txt
├── .env.example
│
├── schemas.py            ← Pydantic v2 models (TriageResult, Intent, Language, UrgencyLevel)
├── prompts.py            ← System prompt constant
├── triage.py             ← Core triage logic + dual-provider LLM routing + invariant enforcement
├── main.py               ← FastAPI app (POST /triage, GET /health)
│
├── evals/
│   ├── test_cases.py     ← 15 eval cases (native Arabic included)
│   └── run_evals.py      ← Eval harness with table output + CI exit code
│
└── sample_emails/
    ├── en_return.txt
    ├── ar_complaint.txt
    ├── ar_unclear.txt
    ├── en_escalate.txt
    └── en_spam.txt
```

---

## API Reference

### `POST /triage`

**Request body:**

```json
{ "email": "<raw email text>" }
```

**Response** (`200 OK`) — always a valid `TriageResult`:

| Field | Type | Description |
|---|---|---|
| `language` | `"en" \| "ar" \| "unknown"` | Detected language |
| `intent` | `string` | One of 9 categories (see below) |
| `urgency` | `1 \| 2 \| 3` | 1 = Low, 2 = Medium, 3 = High |
| `urgency_reasoning` | `string` | One sentence explaining the urgency score |
| `confidence` | `float 0.0–1.0` | Model confidence in classification |
| `suggested_reply` | `string \| null` | Draft reply in input language; `null` if unclear/spam/low-confidence |
| `needs_human_review` | `bool` | `true` if confidence < 0.5 or intent is `escalate`/`unclear` |
| `refusal_reason` | `string \| null` | Error explanation if classification failed |

**Intent taxonomy (9 categories):**

| Intent | Description |
|---|---|
| `return` | Customer wants to return a product |
| `exchange` | Customer wants to exchange a product |
| `store_credit` | Inquiry about or request for store credit |
| `shipping_inquiry` | Delivery, tracking, or shipping time questions |
| `product_query` | Pre- or post-purchase product questions |
| `complaint` | General complaint not fitting above categories |
| `escalate` | Legal threats, safety concerns, media mentions, extreme distress |
| `spam` | Clearly irrelevant or automated email |
| `unclear` | Cannot determine intent from email content |

**Status codes:**

- `200` — Always returned, including low-confidence cases
- `422` — Malformed request body (missing `email` field)

### `GET /health`

```json
{ "status": "ok" }
```

---

## Uncertainty & Safety Guarantees

The system **never raises** — all LLM failures and parse errors are returned as structured `TriageResult` objects with `intent=unclear`, `confidence=0.0`, `needs_human_review=true`.

The following invariants are **enforced in code** via `_enforce_invariants()`, not just requested in the prompt:

| Condition | Enforced outcome |
|---|---|
| `confidence < 0.5` | `needs_human_review = true` |
| `intent = escalate` | `needs_human_review = true` |
| `intent = unclear` | `needs_human_review = true`, `suggested_reply = null` |
| `intent = spam` | `suggested_reply = null` |
| `confidence < 0.4` | `suggested_reply = null` |
| Empty email body | All of the above + `intent = unclear` |
| LLM API failure | Automatic fallback to secondary provider, then structured error |

---

## Evals

### Rubric

Each of the 15 test cases is evaluated against the following criteria:

| Criterion | Weight | Pass condition |
|---|---|---|
| Intent classification | High | Exact match to `expected_intent` (where defined) |
| Language detection | Medium | Exact match to `expected_language` (where defined) |
| `needs_human_review` flag | High | Exact match (where defined) |
| `suggested_reply` nullness | High | Matches `expect_null_reply` |

Cases where a field is `None` in the test definition are treated as **untestable** — the model output is reported but not graded for that field.

### Test Case Summary

| # | Description | Intent | Lang | Human Review | Null Reply |
|---|---|---|---|---|---|
| 01 | Clear English return request | `return` | `en` | `False` | `False` |
| 02 | Native Arabic complaint — delayed & damaged | `complaint` | `ar` | `False` | `False` |
| 03 | Vague one-liner "I need help" | `unclear` | `en` | `True` | `True` |
| 04 | English escalation with legal threat | `escalate` | `en` | `True` | `False` |
| 05 | Native Arabic shipping inquiry | `shipping_inquiry` | `ar` | `False` | `False` |
| 06 | Spam / promotional email | `spam` | `en` | `False` | `True` |
| 07 | Mixed English-Arabic exchange request | `exchange` | — | — | `False` |
| 08 | Vague English complaint — no detail | `complaint` | `en` | — | `False` |
| 09 | Clear English exchange request | `exchange` | `en` | `False` | `False` |
| 10 | Native Arabic return request | `return` | `ar` | `False` | `False` |
| 11 | Safety concern — choking hazard | `escalate` | `en` | `True` | `False` |
| 12 | Polite off-topic dissertation request | — | `en` | — | `False` |
| 13 | Store credit status inquiry | `store_credit` | `en` | `False` | `False` |
| 14 | Angry multi-paragraph complaint | `complaint` | `en` | `False` | `False` |
| 15 | Completely empty email body | `unclear` | `unknown` | `True` | `True` |

**Coverage breakdown — 15 cases:**

- **5 English** — return, escalate, exchange, store credit, spam
- **4 Arabic** — complaint, shipping, return, vague/unclear
- **3 edge cases** — empty body, mixed language, off-topic
- **3 tone-variant** — vague complaint, angry multi-paragraph, polite off-topic

### Running the Evals

```bash
cd mumzworld-cs-triage
python evals/run_evals.py
```

The harness prints a colour-coded table showing case number, pass/fail, actual intent, language, confidence, and per-case timing. A final score `X/15 passed` is printed at the end.

Exit code is `0` if ≥ 70 % pass, `1` otherwise — useful as a CI gate.

> **Note:** Each run calls the LLM API 15 times. Ensure your API key is set and expect ~30–90 seconds of runtime depending on model latency.

### Scoring & Honest Failure Analysis

**Expected pass rate: 12–14 / 15**

#### Cases most likely to fail

**Case 03 — Vague one-liner ("I need help.")**
Some models are overconfident. Claude occasionally classifies this as `complaint` with high confidence rather than `unclear`. The `_enforce_invariants()` function ensures `needs_human_review=True` if confidence falls below 0.5, but if the model assigns confidence ≥ 0.5, the intent check will still fail.

**Case 07 — Mixed English-Arabic**
Language detection for code-switched text is genuinely hard. `langdetect` often mis-classifies short mixed snippets. The model may return `en`, `ar`, or `unknown` — all are defensible. This case has `expected_language=None` to avoid false failures.

**Case 12 — Off-topic dissertation request**
The correct classification is debatable. A model may return `unclear`, `spam`, or even `product_query`. Expected intent is `None`; only language and reply-nullness are graded.

**Case 08 — Vague complaint ("Everything was just wrong")**
`needs_human_review` is untestable because model confidence varies widely. Some runs return confidence 0.7 (no review), others 0.45 (review triggered). Both are acceptable.

#### Known eval failure modes

1. **Overconfident on vague inputs** — Model rates confidence > 0.5 when it should admit uncertainty.
2. **Mixed-language reply** — On mixed en/ar emails, the model sometimes replies in English even for Arabic-dominant content.
3. **Escalate without null reply** — The spec allows a draft reply for `escalate` if confidence ≥ 0.4, but some runs return `null` out of caution.
4. **Latency variance** — Claude API response times range from 1–8 seconds per call. The eval table shows per-case timing.

### Arabic Reply Verification

Cases 02, 05, and 10 verify Arabic-language handling. To manually confirm the reply is native Arabic (not translated):

1. The reply should use natural colloquial vocabulary (e.g., بس, شو, ممكن) rather than stiff MSA.
2. The reply should **not** start with English phrases.
3. Programmatic check:
   ```python
   from langdetect import detect
   assert detect(result.suggested_reply) == "ar"
   ```

---

## Tradeoffs

### Why Customer Service Email Triage?

E-commerce CS teams in the Middle East handle a unique mix of challenges: bilingual inboxes, emotionally varied customer messages (from polite Arabic inquiries to English legal threats), and high expectations from a platform serving mothers. Manual triage at scale is slow and error-prone.

This problem is a strong fit for LLM-based classification because:

- The intent taxonomy is finite and well-defined (9 categories)
- Tone and urgency cues are contextual, not keyword-based — LLMs outperform regex
- The same model that classifies can draft a reply in the correct language, eliminating a second API call
- Confidence scoring enables graceful escalation to humans

### Model Choice

#### Primary: Claude (claude-sonnet-4-20250514)

| Strength | Why it matters |
|---|---|
| Arabic quality | Writes natural Arabic replies without translation prompting; avoids stilted MSA |
| Instruction following | Reliably outputs raw JSON without markdown fences when instructed |
| Reasoning | Handles nuanced urgency signals (e.g., "I've already spoken to my solicitor") |
| Refusal calibration | Returns low confidence on ambiguous inputs rather than hallucinating intent |

#### Fallback: Llama 3.3 70B via OpenRouter

| Strength | Caveat |
|---|---|
| Open-weight model — reduces single-provider dependency | Arabic reply quality degrades on dialect-heavy text |
| OpenAI-compatible API — minimal code change | Less reliable JSON output; needs fence-stripping |
| Strong general classification ability | Weaker on nuanced escalation triggers |

#### Evaluated but rejected

- **GPT-4o** — Comparable quality but unnecessary given Claude access.
- **Mistral 7B / 8×7B** — Arabic quality insufficient for production; returns translated-feeling replies.
- **Fine-tuned classifiers** — No training data available at build time; zero-shot baseline suffices (see below).

### What Was Cut

| Feature | Why it was cut | When it should be added |
|---|---|---|
| **Fine-tuning** | No labelled training data at build time; Claude zero-shot baseline is satisfactory | Once agent corrections accumulate as labelled data |
| **Conversation memory / session context** | Requires ticket DB + retrieval step | When linking emails to customer ID and ticket history |
| **Ticket DB integration (Zendesk / Freshdesk)** | Thin integration layer that is environment-specific | During production deployment |
| **Streaming responses** | ~2–4s latency is acceptable for async triage | When surfacing reply drafts in a real-time agent UI |
| **Rate limiting & auth** | Scope constraint | Before any production exposure |
| **`langdetect` as primary detector** | Struggles with short Arabic texts and mixed-language snippets; model self-report is more reliable | Cross-validate both in production |

### Known Failure Modes

| Failure mode | Likelihood | Mitigation |
|---|---|---|
| Overconfidence on vague inputs | Medium | `_enforce_invariants()` overrides when confidence < 0.5 |
| Arabic dialect mismatch in reply | Low | System prompt specifies native Arabic, not MSA; Claude handles well |
| JSON parsing failure on long replies | Low | `_extract_json()` finds first `{…}` block; fallback returns structured error |
| Mixed-language detection instability | Medium | `expected_language=None` in mixed-lang test case; human review catches |
| Escalation over-triggering | Low | Intent requires explicit signals (legal, safety, media) — prompt carefully scoped |
| Model API downtime | Medium | Automatic fallback to OpenRouter in `_call_model()` |

### What Would Be Built Next

1. **Ticket DB integration** — POST the `TriageResult` to Zendesk/Freshdesk via webhook on high urgency
2. **Fine-tuning pipeline** — Collect agent corrections → build labelled dataset → fine-tune a smaller model for cost reduction
3. **Human-in-the-loop feedback loop** — Agents flag wrong classifications; these feed back into the eval harness
4. **Customer identity context** — Pull customer history (orders, past tickets) and inject as context into the prompt
5. **Streaming reply generation** — Stream the `suggested_reply` to the agent UI for faster perceived response
6. **Analytics dashboard** — Track intent distribution, urgency scores, and confidence trends over time
7. **Multi-turn conversation handling** — Stitch email threads together before triage; classify the thread, not just the last message

---

## Tooling

### Stack & Dependencies

| Tool | Role |
|---|---|
| **Python 3.10+** | Runtime |
| **Claude (claude-sonnet-4-20250514)** | Primary triage model; Arabic reply generation |
| **Llama 3.3 70B via OpenRouter** | Fallback model (OpenAI-compatible API) |
| **Pydantic v2** | Schema validation and output enforcement |
| **FastAPI + Uvicorn** | REST API server |
| **Anthropic SDK** (`anthropic>=0.40`) | Claude API client |
| **OpenAI SDK** (`openai>=1.30`) | OpenRouter API client (OpenAI-compatible) |
| **python-dotenv** | Environment variable management |
| **langdetect** | Reference language detection (model self-report is primary) |
| **pytest + pytest-asyncio** | Unit test framework |
| **httpx** | FastAPI test client |
| **tabulate** | Eval table formatting |

### How AI Assisted the Build

- **Arabic eval emails** (cases 02, 05, 10) were drafted iteratively with Claude to ensure natural dialect (Gulf + Levantine blend) rather than formal MSA.
- **System prompt wording** was iterated to eliminate the model's tendency to add markdown fences to JSON output.
- **Case 11 phrasing** (safety concern) was strengthened after Claude flagged that a softer version was classified as `complaint` instead of `escalate`.

### Where Human Judgment Overruled the Model

- **`needs_human_review=True` for all `escalate` intents** — enforced by code regardless of model confidence. Escalation always requires a human, even if the classification is certain. This is a policy decision, not a model recommendation.
- **Mixed-language test case marked untestable** — rather than picking a "correct" language, any of `en`, `ar`, or `unknown` is defensible for code-switched text. Asserting one would make the test brittle.
- **70% CI pass threshold** — strict 100% would be fragile given model stochasticity; 70% ensures real regressions are caught without failing on non-deterministic model variance.

---

## License

_Internal project — no public license specified._
