from __future__ import annotations

from pathlib import Path
from typing import Iterable

TEXT_EXTENSIONS = {
    ".txt", ".md", ".markdown", ".rst",
    ".py", ".rs", ".c", ".h", ".cpp", ".hpp",
    ".go", ".js", ".ts", ".tsx", ".jsx",
    ".json", ".yaml", ".yml", ".toml", ".ini",
    ".sh", ".bash", ".zsh", ".fish",
    ".sql", ".csv", ".log",
}

PDF_EXTENSIONS = {".pdf"}
DOCX_EXTENSIONS = {".docx"}

IGNORED_DIR_NAMES = {
    ".git", ".hg", ".svn", ".venv", "venv", "env",
    "node_modules", "target", "dist", "build", "__pycache__",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "chroma_db",
}


def iter_supported_files(root: Path) -> Iterable[Path]:
    root = root.expanduser().resolve()
    if not root.exists():
        return []

    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in IGNORED_DIR_NAMES for part in path.parts):
            continue
        if not path.is_file():
            continue
        if path.suffix.lower() in TEXT_EXTENSIONS | PDF_EXTENSIONS | DOCX_EXTENSIONS:
            files.append(path)
    return files


def read_supported_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in TEXT_EXTENSIONS:
        return path.read_text(encoding="utf-8", errors="replace")

    if suffix in PDF_EXTENSIONS:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages: list[str] = []
        for idx, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append(f"\n\n[Page {idx}]\n{text}")
        return "".join(pages)

    if suffix in DOCX_EXTENSIONS:
        import docx

        document = docx.Document(str(path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)

    raise ValueError(f"Unsupported file type: {path}")


def chunk_text(text: str, chunk_chars: int = 3800, overlap_chars: int = 500) -> list[str]:
    """
    Character-based chunking keeps the sample dependency-light.
    Replace this with tokenizer-aware chunking when you standardize on a model.
    """
    normalized = "\n".join(line.rstrip() for line in text.splitlines())
    normalized = normalized.strip()
    if not normalized:
        return []

    chunks: list[str] = []
    start = 0
    text_len = len(normalized)

    while start < text_len:
        end = min(start + chunk_chars, text_len)
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= text_len:
            break
        start = max(0, end - overlap_chars)

    return chunks
