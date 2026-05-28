from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import chromadb
from openai import AsyncOpenAI

from .config import Settings
from .doc_loader import chunk_text, iter_supported_files, read_supported_file


@dataclass
class RetrievedChunk:
    text: str
    source: str
    chunk_index: int
    distance: float | None


class RagIndex:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.settings.chroma_path.mkdir(parents=True, exist_ok=True)
        self.settings.docs_root.mkdir(parents=True, exist_ok=True)
        self.chroma = chromadb.PersistentClient(path=str(self.settings.chroma_path))
        self.collection = self.chroma.get_or_create_collection(
            name=self.settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self.embed_client = AsyncOpenAI(
            base_url=self.settings.embed_base_url,
            api_key=self.settings.embed_api_key,
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        response = await self.embed_client.embeddings.create(
            model=self.settings.embed_model,
            input=texts,
        )
        return [item.embedding for item in response.data]

    def reset_collection(self) -> None:
        try:
            self.chroma.delete_collection(self.settings.collection_name)
        except Exception:
            pass
        self.collection = self.chroma.get_or_create_collection(
            name=self.settings.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    async def rebuild(self) -> dict[str, Any]:
        self.reset_collection()
        files = list(iter_supported_files(self.settings.docs_root))
        total_chunks = 0
        indexed_files = 0
        skipped_files: list[str] = []

        batch_ids: list[str] = []
        batch_docs: list[str] = []
        batch_metadatas: list[dict[str, Any]] = []

        for file_path in files:
            try:
                text = read_supported_file(file_path)
                chunks = chunk_text(text)
            except Exception as exc:
                skipped_files.append(f"{file_path}: {exc}")
                continue

            if not chunks:
                continue

            indexed_files += 1
            relative_source = str(file_path.relative_to(self.settings.docs_root))
            stat = file_path.stat()
            source_hash = hashlib.sha256(
                f"{relative_source}:{stat.st_mtime_ns}:{stat.st_size}".encode("utf-8")
            ).hexdigest()[:16]

            for idx, chunk in enumerate(chunks):
                doc_id = f"{source_hash}:{idx}"
                batch_ids.append(doc_id)
                batch_docs.append(chunk)
                batch_metadatas.append(
                    {
                        "source": relative_source,
                        "chunk_index": idx,
                        "mtime_ns": stat.st_mtime_ns,
                        "size": stat.st_size,
                    }
                )
                total_chunks += 1

                if len(batch_docs) >= 64:
                    await self._upsert_batch(batch_ids, batch_docs, batch_metadatas)
                    batch_ids, batch_docs, batch_metadatas = [], [], []

        if batch_docs:
            await self._upsert_batch(batch_ids, batch_docs, batch_metadatas)

        return {
            "docs_root": str(self.settings.docs_root),
            "indexed_files": indexed_files,
            "indexed_chunks": total_chunks,
            "skipped_files": skipped_files,
        }

    async def _upsert_batch(
        self,
        ids: list[str],
        docs: list[str],
        metadatas: list[dict[str, Any]],
    ) -> None:
        embeddings = await self.embed(docs)
        self.collection.upsert(
            ids=ids,
            documents=docs,
            embeddings=embeddings,
            metadatas=metadatas,
        )

    async def search(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        top_k = top_k or self.settings.default_top_k
        count = self.collection.count()
        if count == 0:
            return []

        query_embedding = (await self.embed([query]))[0]
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, count),
            include=["documents", "metadatas", "distances"],
        )

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        chunks: list[RetrievedChunk] = []
        for doc, metadata, distance in zip(documents, metadatas, distances):
            metadata = metadata or {}
            chunks.append(
                RetrievedChunk(
                    text=doc,
                    source=str(metadata.get("source", "unknown")),
                    chunk_index=int(metadata.get("chunk_index", 0)),
                    distance=float(distance) if distance is not None else None,
                )
            )
        return chunks

    def format_context(self, chunks: list[RetrievedChunk]) -> str:
        if not chunks:
            return ""

        parts: list[str] = []
        used_chars = 0
        for chunk in chunks:
            header = f"[Source: {chunk.source} | chunk {chunk.chunk_index}]"
            block = f"{header}\n{chunk.text.strip()}"
            if used_chars + len(block) > self.settings.max_context_chars:
                break
            parts.append(block)
            used_chars += len(block)

        return "\n\n---\n\n".join(parts)

    def stats(self) -> dict[str, Any]:
        return {
            "docs_root": str(self.settings.docs_root),
            "chroma_path": str(self.settings.chroma_path),
            "collection": self.settings.collection_name,
            "chunks": self.collection.count(),
        }
