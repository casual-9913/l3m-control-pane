from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

load_dotenv()

mcp = FastMCP("m01-local-tools")

DOCS_ROOT = Path(os.getenv("DOCS_ROOT", "./docs")).expanduser().resolve()
PROJECTS_ROOT = Path(os.getenv("PROJECTS_ROOT", "~/projects")).expanduser().resolve()

DOCS_ROOT.mkdir(parents=True, exist_ok=True)
PROJECTS_ROOT.mkdir(parents=True, exist_ok=True)


def _safe_path(root: Path, requested: str) -> Path:
    candidate = (root / requested).expanduser().resolve()
    root_str = str(root)
    candidate_str = str(candidate)
    if candidate_str != root_str and not candidate_str.startswith(root_str + os.sep):
        raise ValueError(f"Path escapes allowed root: {requested}")
    return candidate


def _run(args: list[str], cwd: Path | None = None, timeout: int = 10) -> str:
    result = subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    output = result.stdout.strip()
    error = result.stderr.strip()
    combined = output if output else error
    if result.returncode != 0:
        return f"exit_code={result.returncode}\n{combined}"
    return combined or "Command completed with no output."


@mcp.tool()
def list_docs(
    subdir: Annotated[str, "Optional subdirectory under DOCS_ROOT"] = "",
    max_entries: Annotated[int, "Maximum entries to return"] = 100,
) -> str:
    """List files under M01's approved docs directory."""
    base = _safe_path(DOCS_ROOT, subdir)
    if not base.exists():
        return f"Directory does not exist: {subdir}"
    if not base.is_dir():
        return f"Not a directory: {subdir}"

    entries = []
    for path in sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:max_entries]:
        marker = "/" if path.is_dir() else ""
        entries.append(f"{path.relative_to(DOCS_ROOT)}{marker}")
    return "\n".join(entries) if entries else "No entries found."


@mcp.tool()
def read_doc(
    relative_path: Annotated[str, "Path relative to DOCS_ROOT"],
    max_chars: Annotated[int, "Maximum characters to return"] = 20000,
) -> str:
    """Read a text-like document from M01's approved docs directory."""
    path = _safe_path(DOCS_ROOT, relative_path)
    if not path.is_file():
        return f"Not a file: {relative_path}"
    if path.suffix.lower() not in {".txt", ".md", ".markdown", ".rst", ".py", ".rs", ".json", ".yaml", ".yml", ".toml", ".sh", ".sql", ".log", ".csv"}:
        return f"Refusing to read unsupported extension: {path.suffix}"
    text = path.read_text(encoding="utf-8", errors="replace")
    return text[:max_chars]


@mcp.tool()
def grep_docs(
    pattern: Annotated[str, "ripgrep-compatible search pattern"],
    max_results: Annotated[int, "Maximum matching lines to return"] = 40,
) -> str:
    """Search M01's approved docs directory using ripgrep."""
    if len(pattern.strip()) < 2:
        return "Pattern is too short."
    result = _run(
        [
            "rg",
            "--line-number",
            "--no-heading",
            "--max-count",
            str(max_results),
            pattern,
            str(DOCS_ROOT),
        ],
        timeout=10,
    )
    # Hide the absolute DOCS_ROOT path from the model response.
    return result.replace(str(DOCS_ROOT) + os.sep, "")


@mcp.tool()
def list_projects(
    subdir: Annotated[str, "Optional subdirectory under PROJECTS_ROOT"] = "",
    max_entries: Annotated[int, "Maximum entries to return"] = 100,
) -> str:
    """List directories/files under M01's approved projects directory."""
    base = _safe_path(PROJECTS_ROOT, subdir)
    if not base.exists():
        return f"Directory does not exist: {subdir}"
    if not base.is_dir():
        return f"Not a directory: {subdir}"

    entries = []
    for path in sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))[:max_entries]:
        marker = "/" if path.is_dir() else ""
        entries.append(f"{path.relative_to(PROJECTS_ROOT)}{marker}")
    return "\n".join(entries) if entries else "No entries found."


@mcp.tool()
def git_status(
    project_relative_path: Annotated[str, "Git repository path relative to PROJECTS_ROOT"] = "",
) -> str:
    """Return git status for an approved project directory."""
    repo = _safe_path(PROJECTS_ROOT, project_relative_path)
    if not repo.exists():
        return f"Project does not exist: {project_relative_path}"
    return _run(["git", "-C", str(repo), "status", "--short", "--branch"], timeout=10)


@mcp.tool()
def run_allowed_command(
    command_name: Annotated[str, "One of: date, whoami, pwd, disk_free_docs"],
) -> str:
    """
    Run a small allowlisted diagnostic command on M01.
    This deliberately does not accept arbitrary shell commands.
    """
    allowlist: dict[str, list[str]] = {
        "date": ["date", "--iso-8601=seconds"],
        "whoami": ["whoami"],
        "pwd": ["pwd"],
        "disk_free_docs": ["df", "-h", str(DOCS_ROOT)],
    }
    args = allowlist.get(command_name)
    if args is None:
        allowed = ", ".join(sorted(allowlist))
        return f"Command is not allowed: {shlex.quote(command_name)}. Allowed: {allowed}"
    return _run(args, timeout=10)


if __name__ == "__main__":
    mcp.run()
