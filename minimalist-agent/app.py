"""
Minimalist Support Agent — testing server.

Exposes:
  GET  /           → Chat UI (HTML)
  POST /chat       → Agent endpoint
  GET  /health     → Health check

Run locally:  uvicorn app:app --reload
Deploy:       Push to git → Vercel picks up vercel.json
"""
import logging
from pathlib import Path
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from agent import run_agent_turn
from knowledge_base import KnowledgeBase
from config import KB_CHUNKS_PATH

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("minimalist-agent")

# Module-level init — runs once per cold start on Vercel.
# BM25 index build from 1 300+ chunks takes < 500 ms, well within cold-start budget.
kb = KnowledgeBase(KB_CHUNKS_PATH)
log.info("Knowledge base ready: %d chunks", len(kb.chunks))

app = FastAPI(title="Minimalist Support Agent")


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "kb_chunks": len(kb.chunks)}


# ── Chat API ──────────────────────────────────────────────────────────────────

class Message(BaseModel):
    role: str       # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[Message] = []


class ChatResponse(BaseModel):
    status:     str
    message:    str
    confidence: float = 0.0
    sources:    List[str] = []
    reason:     str = ""


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    history = [{"role": m.role, "content": m.content} for m in req.history]
    result  = await run_agent_turn(req.message, history, kb)
    return ChatResponse(
        status=result.status,
        message=result.message or "",
        confidence=result.confidence or 0.0,
        sources=result.sources or [],
        reason=result.reason or "",
    )


# ── Chat UI ───────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def chat_ui():
    html_path = Path(__file__).parent / "static" / "index.html"
    if html_path.exists():
        return HTMLResponse(html_path.read_text(encoding="utf-8"))
    return HTMLResponse(
        "<h1>UI not found — make sure static/index.html is committed.</h1>",
        status_code=500,
    )
