from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from openai import AsyncOpenAI

from .config import Settings

BASE_MODEL = "gpt-oss-20b-GGUF"

@dataclass
class ChatResult:
    answer: str
    model: str

class LocalAgent:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.chat_client = AsyncOpenAI(
            base_url=self.settings.base_url,
            api_key=self.settings.api_key
        )

    async def list_models(self) -> list[str]:
        """Read model IDs from the configured OpenAI-compatible /v1/models endpoint."""
        response = await self.chat_client.models.list()
        model_ids: list[str] = []

        for item in getattr(response, "data", []):
            model_id = getattr(item, "id", None)

            if isinstance(model_id, str) and model_id.strip():
                model_ids.append(model_id.strip())

        return sorted(set(model_ids))

    async def chat(
        self, 
        user_message: str, 
        model: str | None = None,
        top_k: int | None=None
    ) -> ChatResult:

        selected_model = self._resolve_model(model)

        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "You are a helpful assistant. "
                    "You answer only with facts and are straight to the point."
                ),
            },
            {"role": "user", "content": user_message},
        ]

        response = await self.chat_client.chat.completions.create(
            model=selected_model,
            messages=messages,
        )

        return ChatResult(
            answer=response.choices[0].message.content or "",
            model=selected_model,
        )

    def _resolve_model(self, model: str | None) -> str:
        selected_model = (model or self.settings.model).strip()

        if not selected_model:
            raise ValueError("No model was selected and no default MODEL is configured.")

        return selected_model
