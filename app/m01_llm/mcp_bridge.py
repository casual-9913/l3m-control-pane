from __future__ import annotations

import json
import sys
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPBridge:
    """
    Minimal MCP stdio bridge.

    It starts the local MCP server as a subprocess, discovers tools, converts MCP
    tool schemas into OpenAI-compatible tool definitions, and executes tool calls.
    """

    def __init__(self, server_script: Path):
        self.server_script = server_script.resolve()
        self.exit_stack = AsyncExitStack()
        self.session: ClientSession | None = None

    async def __aenter__(self) -> "MCPBridge":
        server_params = StdioServerParameters(
            command=sys.executable,
            args=[str(self.server_script)],
        )
        read, write = await self.exit_stack.enter_async_context(stdio_client(server_params))
        self.session = await self.exit_stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        await self.exit_stack.aclose()

    async def openai_tool_specs(self) -> list[dict[str, Any]]:
        if self.session is None:
            raise RuntimeError("MCPBridge is not connected")

        listed = await self.session.list_tools()
        specs: list[dict[str, Any]] = []
        for tool in listed.tools:
            schema = getattr(tool, "inputSchema", None) or {
                "type": "object",
                "properties": {},
            }
            specs.append(
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description or "",
                        "parameters": schema,
                    },
                }
            )
        return specs

    async def call_tool(self, name: str, arguments_json: str | dict[str, Any]) -> str:
        if self.session is None:
            raise RuntimeError("MCPBridge is not connected")

        if isinstance(arguments_json, str):
            try:
                arguments = json.loads(arguments_json) if arguments_json.strip() else {}
            except json.JSONDecodeError as exc:
                return f"Tool arguments were not valid JSON: {exc}"
        else:
            arguments = arguments_json

        try:
            result = await self.session.call_tool(name, arguments)
        except Exception as exc:
            return f"Tool call failed: {type(exc).__name__}: {exc}"

        parts: list[str] = []
        for item in result.content:
            if getattr(item, "type", None) == "text":
                parts.append(getattr(item, "text", ""))
            else:
                parts.append(str(item))

        if hasattr(result, "structuredContent") and result.structuredContent:
            parts.append(json.dumps(result.structuredContent, indent=2, ensure_ascii=False))

        return "\n".join(part for part in parts if part).strip() or "Tool returned no content."
