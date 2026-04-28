"""
main.py — FastAPI application for Mumzworld CS Email Triage.

Endpoints:
  GET  /health  →  {"status": "ok"}
  POST /triage  →  TriageResult JSON
"""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from schemas import TriageRequest, TriageResult
from triage import triage_email

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ── App lifecycle ─────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Mumzworld CS Triage API starting up...")
    yield
    logger.info("Mumzworld CS Triage API shutting down.")


# ── App factory ───────────────────────────────────────────────────────────────
app = FastAPI(
    title="Mumzworld Customer Service Email Triage",
    description=(
        "AI-powered triage for customer service emails. "
        "Supports English and Arabic. Powered by Claude / Llama 3.3."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health", summary="Health check", tags=["Ops"])
async def health():
    """Returns 200 with status ok when the service is running."""
    return {"status": "ok"}


@app.post(
    "/triage",
    response_model=TriageResult,
    summary="Triage a customer email",
    tags=["Triage"],
    responses={
        200: {"description": "Triage result (always returned, even for low-confidence)"},
        422: {"description": "Malformed request body"},
    },
)
async def triage_endpoint(request: TriageRequest) -> TriageResult:
    """
    Analyse a raw customer service email and return a structured triage result.

    - **language**: Detected language (en / ar / unknown)
    - **intent**: Classified intent
    - **urgency**: 1 = Low, 2 = Medium, 3 = High
    - **confidence**: Model confidence 0.0 – 1.0
    - **suggested_reply**: Draft reply in the same language (null if unclear/spam/low-confidence)
    - **needs_human_review**: True if confidence < 0.5 or intent is ESCALATE/UNCLEAR
    """
    logger.info(
        "Triage request received. Email length: %d chars.", len(request.email)
    )
    result = await triage_email(request.email)
    logger.info(
        "Triage complete — intent=%s confidence=%.2f needs_review=%s",
        result.intent,
        result.confidence,
        result.needs_human_review,
    )
    return result


# ── Dev entry point ───────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
