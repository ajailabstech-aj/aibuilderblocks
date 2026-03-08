from __future__ import annotations

import json
from pathlib import Path


MEMORY_FILE = Path("memory/notes.json")
MAX_SUMMARIES = 50

BLOCKED_SUMMARY_PHRASES = (
    "which includes collections for",
    "metadata is stored",
    "summarized semantic memory",
    "database schema",
    "understanding and analyzing the \"novatech\" database",
)


class MemoryStore:

    def __init__(self):
        MEMORY_FILE.parent.mkdir(exist_ok=True)

        if not MEMORY_FILE.exists():
            MEMORY_FILE.write_text("[]", encoding="utf-8")

    def load(self) -> list[str]:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        return [str(item).strip() for item in data if str(item).strip()]

    def save(self, data: list[str]):
        with open(MEMORY_FILE, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=2)

    def add_summary(self, summary: str) -> dict[str, object]:
        cleaned = self.clean_summary(summary)

        if not cleaned:
            return {"stored": False, "reason": "filtered"}

        data = self.all_summaries()

        if any(self._normalize(item) == self._normalize(cleaned) for item in data):
            return {"stored": False, "reason": "duplicate"}

        data.append(cleaned)
        data = data[-MAX_SUMMARIES:]
        self.save(data)

        return {"stored": True, "count": len(data)}

    def all_summaries(self) -> list[str]:
        summaries = []
        seen: set[str] = set()

        for item in self.load():
            cleaned = self.clean_summary(item)

            if not cleaned:
                continue

            normalized = self._normalize(cleaned)

            if normalized in seen:
                continue

            seen.add(normalized)
            summaries.append(cleaned)

        return summaries[-MAX_SUMMARIES:]

    def recent(self, limit: int = 5) -> list[str]:
        safe_limit = max(1, limit)
        return self.all_summaries()[-safe_limit:]

    def clean_summary(self, summary: str | None) -> str | None:
        if not summary:
            return None

        cleaned = " ".join(summary.strip().split())

        if not cleaned or cleaned.upper() == "NONE":
            return None

        lowered = cleaned.lower()

        if len(cleaned) < 20:
            return None

        if any(phrase in lowered for phrase in BLOCKED_SUMMARY_PHRASES):
            return None

        return cleaned

    def _normalize(self, text: str) -> str:
        return " ".join(text.lower().split())
