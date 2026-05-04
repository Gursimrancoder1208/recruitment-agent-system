import json
import os
from typing import Any


class OpenAIJsonClient:
    """Optional JSON helper for future structured LLM responses."""

    def __init__(self, model: str = "gpt-5-mini"):
        self.model = model

    @property
    def available(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY"))

    def complete_json(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        if not self.available:
            raise RuntimeError("OPENAI_API_KEY is not set")

        from openai import OpenAI

        client = OpenAI()
        response = client.responses.create(
            model=self.model,
            input=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            text={"format": {"type": "json_object"}},
        )
        return json.loads(response.output_text)
