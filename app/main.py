from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from m01_llm.config import load_settings
from m01_llm.rag import RagIndex
from m01_llm.agent import LocalAgent

settings = load_settings()
rag = RagIndex(settings)
agent = LocalAgent(settings, rag)


app = FastAPI(title="M01 L3M Control Pane", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    use_rag: bool = True
    use_tools: bool = True
    top_k: int | None = Field(default=None, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    sources: list[dict[str, Any]]
    tool_events: list[dict[str, Any]]

@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "llama_base_url": settings.llama_base_url,
        "embed_base_url": settings.embed_base_url,
        "rag": rag.stats(),
    }

@app.post("/api/index")
async def rebuild_index() -> dict[str, Any]:
    try:
        return await rag.rebuild()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Index rebuild failed: {exc}") from exc


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await agent.chat(
            user_message=request.message,
            use_rag=request.use_rag,
            use_tools=request.use_tools,
            top_k=request.top_k,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc

    return ChatResponse(
        answer=result.answer,
        sources=[
            {
                "source": chunk.source,
                "chunk_index": chunk.chunk_index,
                "distance": chunk.distance,
                "preview": chunk.text[:500],
            }
            for chunk in result.sources
        ],
        tool_events=result.tool_events,
    )