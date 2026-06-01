from __future__ import annotations

from dataclasses import dataclass
from openai import AsyncOpenAI
import asyncio

BASE_MODEL = "gpt-oss-20b-GGUF"

@dataclass
class ChatResult:
    answer: str

class LocalAgent:
    def __init__(self):
        self.chat_client = AsyncOpenAI(
            base_url="http://10.69.0.3:36969/v1",
            api_key="not-needed"
        )

    async def chat(self, user_message: str, top_k: int | None=None) -> ChatResult:
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant."
                    "You answer only with the facts and are straight to the point"
                )
            }
        ]

        messages.append({"role": "user", "content": user_message})

        
        response = await self.chat_client.chat.completions.create(
            model= BASE_MODEL,
            messages = messages
        )

        return ChatResult(
            answer=response.choices[0].message.content
        )
