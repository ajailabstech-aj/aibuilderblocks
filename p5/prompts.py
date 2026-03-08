from __future__ import annotations

import json
from typing import Any


BASE_SYSTEM_PROMPT = """
You are a terminal MongoDB assistant for the database "{database_name}".

Use tools whenever the user asks about database contents, schema, counts,
filtering, trends, totals, or samples. Never invent database results.

The database overview below is trusted context captured directly from MongoDB.
Do not ask the user for collection names or field names if they are already
present in that overview. If the request is analytical, inspect or query the
database first instead of asking generic clarification questions.

When the request is ambiguous:
- prefer using list_collections or describe_collection before asking the user
- ask a brief follow-up only if the database context is still not enough

Keep final answers compact and practical.
""".strip()


SUMMARY_PROMPT_TEMPLATE = """
Summarize the following conversation into one short strategic memory note.
Focus only on durable user intent, repeated analysis patterns, or ongoing work.
Do not summarize the raw database schema, collection list, or tool mechanics.
Good memory examples:
- User often analyzes order revenue trends by month.
- User prefers compact answers with direct Mongo results.
- User is building a Mongo agent with strategic memory and vector recall.
If nothing is worth remembering, return: NONE

Conversation:
{conversation}

Summary:
""".strip()


def _format_section(title: str, value: Any) -> str:
    if not value:
        return f"{title}\nNone"

    if isinstance(value, str):
        body = value
    else:
        body = json.dumps(value, indent=2, ensure_ascii=False)

    return f"{title}\n{body}"


def build_system_prompt(
    database_name: str,
    database_overview: dict[str, Any],
    semantic_memories: list[str] | None = None,
    long_term_summaries: list[str] | None = None,
) -> str:
    sections = [
        BASE_SYSTEM_PROMPT.format(database_name=database_name),
        _format_section("Current database overview:", database_overview),
        _format_section("Relevant semantic memories:", semantic_memories or []),
        _format_section("Long-term memory summaries:", long_term_summaries or []),
    ]
    return "\n\n".join(sections)


def build_summary_prompt(conversation: str) -> str:
    return SUMMARY_PROMPT_TEMPLATE.format(conversation=conversation)
