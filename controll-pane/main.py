from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parts.agent import LocalAgent
from parts.config import load_settings

settings = load_settings()
agent = LocalAgent(settings)


app = FastAPI(title="M01 L3M Control Pane", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://10.69.0.3:36969",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    model: str | None = Field(default=None, min_length=1)
    top_k: int | None = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str
    model: str


class ModelsResponse(BaseModel):
    models: list[str]
    default_model: str

@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

@app.get("/api/models", response_model=ModelsResponse)
async def models() -> ModelsResponse:
    """Return model IDs from the OpenAI-compatible /v1/models endpoint."""
    try:
        model_ids = await agent.list_models()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Model discovery failed: {exc}") from exc

    return ModelsResponse(
        models=model_ids,
        default_model=settings.model,
    )

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    try:
        result = await agent.chat(
            user_message=request.message,
            model=request.model,
            top_k=request.top_k,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc

    return ChatResponse(
        answer=result.answer,
        model=result.model,
    )