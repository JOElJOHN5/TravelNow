from typing import Dict, List
from openai import OpenAI


class OpenRouterClient:
    """Wrapper for OpenRouter API (frees you from repeating config)."""
    def __init__(self, api_key: str, model: str = "openai/gpt-oss-120b:free"):
        self.client = OpenAI(
            base_url="https://openrouter.ai/api/v1",
            api_key=api_key,
        )
        self.model = model

    def simple_completion(self, messages: List[Dict], temperature: float = 0.7) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
        )
        return response.choices[0].message.content or ""

    def reasoning_completion(self, messages: List[Dict]) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            extra_body={"reasoning": {"enabled": True}},
        )
        return response.choices[0].message.content or ""