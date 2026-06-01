from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from parts.agent import LocalAgent

agent = LocalAgent()

app = FastAPI(title="M01 L3M Control Pane", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://10.69.0.3:36969/"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

class ChatRequest(BaseModel):
    message: str = Field(min_length=1)
    top_k: int | None = Field(default=5, ge=1, le=20)


class ChatResponse(BaseModel):
    answer: str

@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")

@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:

    try:
        result = await agent.chat(
            user_message = request.message,
            top_k = request.top_k
        )
    
    
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Chat failed: {exc}") from exc

    return ChatResponse(
        answer=result.answer
    )