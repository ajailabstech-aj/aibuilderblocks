from __future__ import annotations

from openai import OpenAI

from prompts import build_summary_prompt


class Summarizer:

    def __init__(self, client: OpenAI, model: str = "gpt-4.1-mini"):
        self.client = client
        self.model = model

    def summarize(self, text: str) -> str:
        result = self.summarize_with_usage(text)
        return str(result["summary"])

    def summarize_with_usage(self, text: str) -> dict[str, object]:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": build_summary_prompt(text),
                }
            ],
        )

        usage = getattr(response, "usage", None)
        prompt_tokens = getattr(usage, "prompt_tokens", 0) if usage else 0
        completion_tokens = getattr(usage, "completion_tokens", 0) if usage else 0
        total_tokens = getattr(usage, "total_tokens", prompt_tokens + completion_tokens) if usage else 0

        return {
            "summary": (response.choices[0].message.content or "").strip(),
            "usage": {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": total_tokens,
            },
        }
