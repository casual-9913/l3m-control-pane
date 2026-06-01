from __future__ import annotations

import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv


def _expand_path(value: str) -> Path:
    return Path(value).expanduser().resolve()


@dataclass(frozen=True)
class Settings:
    llama_base_url: str
    llama_api_key: str
    llama_model: str

    embed_base_url: str
    embed_api_key: str
    embed_model: str

    docs_root: Path
    projects_root: Path
    chroma_path: Path
    collection_name: str

    max_tool_rounds: int
    default_top_k: int
    max_context_chars: int

    web_host: str
    web_port: int


def load_settings() -> Settings:
    load_dotenv()

    llama_base_url = os.getenv("LLAMA_BASE_URL", "http://10.69.0.3:36969/v1")
    llama_api_key = os.getenv("LLAMA_API_KEY", "not-needed")

    embed_base_url = os.getenv("EMBED_BASE_URL", 'http://10.69.0.3:46969/v1')
    embed_api_key = os.getenv("EMBED_API_KEY", "not-needed")

    docs_root = _expand_path(os.getenv("DOCS_ROOT", "./docs"))
    projects_root = _expand_path(os.getenv("PROJECTS_ROOT", "~/projects"))
    chroma_path = _expand_path(os.getenv("CHROMA_PATH", "./chroma_db"))

    return Settings(
        llama_base_url=llama_base_url.rstrip("/"),
        llama_api_key=llama_api_key,
        llama_model=os.getenv("LLAMA_MODEL", "gpt-oss-20b-MXFP4.gguf"),
        embed_base_url=embed_base_url.rstrip("/"),
        embed_api_key=embed_api_key,
        embed_model=os.getenv("EMBED_MODEL", "local-embedding-model"),
        docs_root=docs_root,
        projects_root=projects_root,
        chroma_path=chroma_path,
        collection_name=os.getenv("COLLECTION_NAME", "m01_docs"),
        max_tool_rounds=int(os.getenv("MAX_TOOL_ROUNDS", "4")),
        default_top_k=int(os.getenv("DEFAULT_TOP_K", "5")),
        max_context_chars=int(os.getenv("MAX_CONTEXT_CHARS", "18000")),
        web_host=os.getenv("WEB_HOST", "127.0.0.1"),
        web_port=int(os.getenv("WEB_PORT", "8000")),
    )
