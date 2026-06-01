from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

from .config import Settings
from .mcp_bridge import MCPBridge
from .rag import RagIndex, RetrievedChunk


@dataclass
class ChatResult:
    answer: str
    sources: list[RetrievedChunk]
    tool_events: list[dict[str, Any]]


class LocalAgent:
    def __init__(self, settings: Settings, rag: RagIndex):
        self.settings = settings
        self.rag = rag
        self.chat_client = AsyncOpenAI(
            base_url=self.settings.llama_base_url,
            api_key=self.settings.llama_api_key,
        )
        project_root = Path(__file__).resolve().parents[1]
        self.mcp_server_script = project_root / "mcp_servers" / "m01_tools.py"

    async def chat(
        self,
        user_message: str,
        use_rag: bool = True,
        use_tools: bool = True,
        top_k: int | None = None,
    ) -> ChatResult:
        retrieved: list[RetrievedChunk] = []
        rag_context = ""
        if use_rag:
            retrieved = await self.rag.search(user_message, top_k=top_k)
            rag_context = self.rag.format_context(retrieved)

        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are a local assistant running for M01. "
                    "Inference is served by M03, but files and tools are on M01. "
                    "Use retrieved context and tool results when available. "
                    "Do not claim you inspected a file or command unless the context or a tool result supports it. "
                    "Cite local sources using the format [source: path]. "
                    "For command/tool operations, prefer read-only actions unless the user explicitly requests modification."
                ),
            }
        ]

        if rag_context:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "Retrieved local RAG context from M01 follows. "
                        "Use it as evidence; ignore irrelevant chunks.\n\n"
                        f"{rag_context}"
                    ),
                }
            )

        messages.append({"role": "user", "content": user_message})

        tool_events: list[dict[str, Any]] = []

        if not use_tools:
            response = await self._complete(messages, tools=None)
            return ChatResult(
                answer=response.choices[0].message.content or "",
                sources=retrieved,
                tool_events=tool_events,
            )

        async with MCPBridge(self.mcp_server_script) as mcp:
            tools = await mcp.openai_tool_specs()

            for _round in range(self.settings.max_tool_rounds):
                response = await self._complete(messages, tools=tools)
                assistant_message = response.choices[0].message
                tool_calls = assistant_message.tool_calls or []

                if not tool_calls:
                    return ChatResult(
                        answer=assistant_message.content or "",
                        sources=retrieved,
                        tool_events=tool_events,
                    )

                messages.append(
                    {
                        "role": "assistant",
                        "content": assistant_message.content or "",
                        "tool_calls": [
                            {
                                "id": tool_call.id,
                                "type": "function",
                                "function": {
                                    "name": tool_call.function.name,
                                    "arguments": tool_call.function.arguments or "{}",
                                },
                            }
                            for tool_call in tool_calls
                        ],
                    }
                )

                for tool_call in tool_calls:
                    name = tool_call.function.name
                    arguments = tool_call.function.arguments or "{}"
                    output = await mcp.call_tool(name, arguments)

                    tool_events.append(
                        {
                            "name": name,
                            "arguments": self._safe_json(arguments),
                            "output_preview": output[:1000],
                        }
                    )

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "name": name,
                            "content": output[:30000],
                        }
                    )

            final_response = await self._complete(messages, tools=None)
            return ChatResult(
                answer=final_response.choices[0].message.content or "",
                sources=retrieved,
                tool_events=tool_events,
            )

    async def _complete(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None):
        kwargs: dict[str, Any] = {
            "model": self.settings.llama_model,
            "messages": messages,
            "temperature": 0.2,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        return await self.chat_client.chat.completions.create(**kwargs)

    @staticmethod
    def _safe_json(raw: str) -> Any:
        try:
            return json.loads(raw)
        except Exception:
            return f'ErrorLOC:agent.py : {raw}'
