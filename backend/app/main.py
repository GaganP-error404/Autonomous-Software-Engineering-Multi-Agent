import asyncio
import json
import os
import re
import shutil
import tempfile
import uuid
import queue
import threading
from pathlib import Path
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from .graph import project_graph

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
OUTPUTS = Path(__file__).resolve().parents[1] / "outputs"
OUTPUTS.mkdir(parents=True, exist_ok=True)
app = FastAPI(title="Autonomous SWE Agent")
app.add_middleware(CORSMiddleware, allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")], allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["*"])


class GenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=12000)
    max_retries: int = Field(default=2, ge=1, le=5)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.post("/api/generate/stream")
async def generate_stream(request: GenerateRequest):
    prompt = request.prompt.strip()
    if not prompt:
        raise HTTPException(400, "Prompt must not be empty")
    if not os.getenv("GROQ_API_KEY"):
        raise HTTPException(400, "GROQ_API_KEY is not configured. Copy backend/.env.example to backend/.env and add your key.")
    job_id = uuid.uuid4().hex[:12]
    workspace = tempfile.mkdtemp(prefix=f"swe-{job_id}-")
    initial = {"job_id": job_id, "user_prompt": prompt, "workspace_dir": workspace, "retry_count": 0, "max_retries": request.max_retries}

    async def events():
        snapshot = dict(initial)
        updates = queue.Queue()
        sentinel = object()
        def run_graph():
            try:
                for update in project_graph.stream(initial, stream_mode="updates"):
                    updates.put(update)
            except Exception as exc:
                updates.put(exc)
            finally:
                updates.put(sentinel)
        worker = threading.Thread(target=run_graph, daemon=True)
        worker.start()
        try:
            while True:
                update = await asyncio.to_thread(updates.get)
                if update is sentinel:
                    break
                if isinstance(update, Exception):
                    raise update
                stage, data = next(iter(update.items()))
                snapshot.update(data or {})
                yield f"data: {json.dumps({'stage': stage, 'data': data, 'state_snapshot': snapshot}, default=str)}\n\n"
            yield f"data: {json.dumps({'stage': 'done', 'data': {'zip_filename': snapshot.get('zip_filename')}, 'state_snapshot': snapshot})}\n\n"
        except Exception as exc:
            shutil.rmtree(workspace, ignore_errors=True)
            yield f"data: {json.dumps({'stage': 'error', 'data': {'message': str(exc)}, 'state_snapshot': snapshot})}\n\n"
    return StreamingResponse(events(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/download/{zip_filename}")
async def download(zip_filename: str):
    if not re.fullmatch(r"[a-f0-9]{12}_[a-z0-9-]+\.zip", zip_filename):
        raise HTTPException(400, "Invalid archive name")
    path = (OUTPUTS / zip_filename).resolve()
    if path.parent != OUTPUTS.resolve() or not path.is_file():
        raise HTTPException(404, "Archive not found")
    return FileResponse(path, filename=zip_filename, media_type="application/zip")
