"""FastAPI server for the visual demo.

Endpoints:
  GET  /                      -> the single-page UI
  GET  /api/versions          -> [{id, title}]
  GET  /api/models            -> [{id, label}]
  GET  /api/code/{version}    -> source of that chapter's self-contained harness file
  GET  /api/run (SSE)         -> live event stream of one run (carries a run_id)
  POST /api/approve           -> {run_id, decision} resolves a pending $20 approval (v2+)
  GET  /api/memory            -> the agent's saved notes (v4 learning)
  DELETE /api/memory          -> clear the notes
"""

from __future__ import annotations

import json
import queue
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, StreamingResponse

from checkout import config
from checkout import memory as memory_store
from checkout.eval.report import CHAPTER_DESCRIPTIONS, CHAPTER_TITLES
from checkout.harness import HARNESSES
from checkout.tasks.scenarios import scenario_for

from .events import APPROVALS, run_to_emitter

app = FastAPI(title="Checkout Copilot — harness demo")
STATIC = Path(__file__).parent / "static"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/report", response_class=HTMLResponse)
def report() -> str:
    path = config.RUNS_DIR / "benchmark_report.html"
    if not path.exists():
        return ("<p>No benchmark report yet — run <code>make benchmark</code> "
                "(needs an OpenAI key with quota).</p>")
    return path.read_text(encoding="utf-8")


@app.get("/api/versions")
def versions() -> JSONResponse:
    return JSONResponse([
        {"id": v, "title": CHAPTER_TITLES.get(v, ""), "desc": CHAPTER_DESCRIPTIONS.get(v, "")}
        for v in HARNESSES
    ])


@app.get("/api/models")
def models() -> JSONResponse:
    return JSONResponse(config.MODELS)


@app.get("/api/code/{version}", response_class=PlainTextResponse)
def code(version: str) -> str:
    module = HARNESSES.get(version)
    if module is None:
        return f"# unknown version {version}"
    return Path(module.__file__).read_text(encoding="utf-8")


@app.get("/api/memory")
def get_memory() -> JSONResponse:
    return JSONResponse(memory_store.load_memory())


@app.delete("/api/memory")
def delete_memory() -> JSONResponse:
    memory_store.clear_memory()
    return JSONResponse({"ok": True})


@app.post("/api/approve")
async def approve(request: Request) -> JSONResponse:
    body = await request.json()
    run_id, decision = body.get("run_id"), body.get("decision")
    q = APPROVALS.get(run_id)
    if q is None:
        return JSONResponse({"ok": False, "error": "no pending approval"}, status_code=404)
    q.put(decision)
    return JSONResponse({"ok": True})


@app.get("/api/run")
def run(version: str, scenario: str | None = None, seed: int = 0, model: str | None = None):
    scenario = scenario or scenario_for(version)  # demo -> starter, else deal
    run_id = uuid.uuid4().hex[:12]

    def event_stream():
        q: "queue.Queue[dict | None]" = queue.Queue()

        def emit(kind: str, **data):
            q.put({"kind": kind, **data})

        def worker():
            try:
                run_to_emitter(version, scenario, seed, emit, model=model, run_id=run_id)
            except Exception as exc:  # surface failures to the UI instead of hanging
                emit("error", message=f"{type(exc).__name__}: {exc}")
            finally:
                q.put(None)

        threading.Thread(target=worker, daemon=True).start()

        while True:
            try:
                ev = q.get(timeout=15)
            except queue.Empty:
                yield ": ping\n\n"  # heartbeat so the SSE stays open while awaiting approval
                continue
            if ev is None:
                break
            yield f"data: {json.dumps(ev, default=str)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
