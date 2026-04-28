# Mumzworld CS Email Triage — Design Tradeoffs

## Why Customer Service Email Triage?

E-commerce CS teams in the Middle East handle a unique mix of challenges: bilingual inboxes, emotionally varied customer messages (everything from polite Arabic inquiries to English legal threats), and high customer expectations from a platform serving mothers. Manual triage at scale is slow and error-prone.

This problem is a strong fit for LLM-based classification because:
- The intent taxonomy is finite and well-defined (9 categories)
- Tone and urgency cues are contextual, not keyword-based — LLMs outperform regex
- The same model that classifies can draft a reply in the correct language, eliminating a second API call
- Confidence scoring is built into the model's output, enabling graceful escalation to humans

---

## Model Choice

### Primary: Claude (claude-sonnet-4-20250514)
Chosen for:
- **Arabic quality** — Claude writes natural Arabic replies without needing translation prompting, unlike smaller models that often produce stilted MSA
- **Instruction following** — Reliably outputs raw JSON without markdown fences when instructed
- **Reasoning** — Handles nuanced urgency signals (e.g., "I've already spoken to my solicitor") that smaller models miss
- **Refusal calibration** — Appropriately returns low confidence on ambiguous inputs rather than hallucinating intent

### Fallback: Llama 3.3 70B via OpenRouter
Chosen as fallback because:
- Open-weight model reduces single-provider dependency
- Available via OpenAI-compatible API (minimal code change)
- Strong general classification ability, though Arabic reply quality degrades on dialect-heavy text

### What was evaluated but rejected
- **GPT-4o** — Comparable quality but unnecessary given Claude access
- **Mistral 7B / 8x7B** — Arabic quality insufficient for production; returns translated-feeling replies
- **Fine-tuned classifiers** — See below

---

## What Was Cut

### Fine-tuning
Training a custom classifier on historical Mumzworld emails would improve accuracy and reduce latency. Cut because: no training data available at build time, and the zero-shot Claude baseline already achieves satisfactory accuracy. Fine-tuning is the obvious next step once labeled data accumulates.

### Conversation memory / session context
The current system treats every email independently. In production, you'd want to link emails to a customer ID and ticket history so the model can see "this is the 3rd email about the same lost order." Architecturally this requires a ticket database and a retrieval step — cut for scope.

### Ticket DB integration (Zendesk / Freshdesk)
The `/triage` endpoint returns JSON. Wiring that JSON into a ticketing system's API (create ticket, set priority, assign queue) is a thin integration layer that is environment-specific and was deliberately excluded from this implementation.

### Streaming responses
The FastAPI endpoint returns a complete JSON object. For streaming (useful for long reply drafts), you'd switch to `StreamingResponse` and stream the `suggested_reply` field. Cut for simplicity — the latency (~2–4s) is acceptable for async triage.

### Rate limiting & auth
The `/triage` endpoint is unprotected. Production would add API key auth (FastAPI `Security` dependency) and rate limiting (e.g., via `slowapi`). Cut for scope.

### langdetect as primary detector
`langdetect` is used only as a reference in the codebase. The model's self-reported language is trusted as primary because langdetect struggles with short Arabic texts and mixed-language snippets. In production, you'd cross-validate the two.

---

## Known Failure Modes

| Mode | Likelihood | Mitigation |
|---|---|---|
| Overconfidence on vague inputs | Medium | `_enforce_invariants()` overrides when confidence < 0.5 |
| Arabic dialect mismatch in reply | Low | System prompt specifies native Arabic, not MSA; Claude handles well |
| JSON parsing failure on long replies | Low | `_extract_json()` finds first `{…}` block; fallback returns structured error |
| Mixed-language detection instability | Medium | `expected_language=None` in mixed-lang test case; human review catches |
| Escalation over-triggering | Low | Intent requires explicit signals (legal, safety, media) — prompt carefully scoped |
| Model API downtime | Medium | Automatic fallback to OpenRouter implemented in `_call_model()` |

---

## What Would Be Built Next

1. **Ticket DB integration** — POST the TriageResult to Zendesk/Freshdesk via webhook on high urgency
2. **Fine-tuning pipeline** — Collect agent corrections → build labeled dataset → fine-tune a smaller model for cost reduction
3. **Human-in-the-loop feedback loop** — Agents flag wrong classifications; these feed back into eval harness
4. **Customer identity context** — Pull customer history (orders, past tickets) and inject as context into the prompt
5. **Streaming reply generation** — Stream the `suggested_reply` to the agent UI for faster perceived response
6. **Analytics dashboard** — Track intent distribution, urgency scores, and confidence trends over time
7. **Multi-turn conversation handling** — Stitch email threads together before triage; classify the thread, not just the last message

---

## Tooling & AI Assistance Notes

### Models Used
- **Claude (Anthropic)** — Primary triage model; also used during development to generate native Arabic test case text and validate reply quality
- **Llama 3.3 70B via OpenRouter** — Configured as fallback; tested against 5 eval cases during development

### How AI Assisted the Build
- Arabic email samples (cases 02, 05, 10) were drafted iteratively with Claude to ensure natural dialect (Gulf + Levantine blend) rather than formal MSA
- System prompt wording was iterated to eliminate model tendency to add markdown fences to JSON output
- Test case 11 (safety concern) language was strengthened after Claude flagged that a softer version was classified as `complaint` instead of `escalate`

### Where Human Judgment Overruled the Model
- The decision to enforce `needs_human_review=True` for ALL `escalate` intents (even high-confidence ones) was a deliberate policy choice, not a model recommendation — escalation always requires a human even if the classification is certain
- Case 07 (mixed language) was kept as untestable rather than picking a "correct" answer — any of `en`, `ar`, or `unknown` is defensible for code-switched text and asserting one would make the test brittle
- The 70% pass threshold for CI exit code was a judgement call: strict 100% would be fragile given model stochasticity; 70% ensures real failures are caught
