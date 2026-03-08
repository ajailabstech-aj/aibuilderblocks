from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI
from tabulate import tabulate

from memory_store import MemoryStore
from mongo_tools import MongoToolbox, to_jsonable
from prompts import build_system_prompt
from semantic_memory_qdrant import SemanticMemory
from summarizer import Summarizer


MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
MAX_CONTEXT = 10
MAX_TOOL_ROUNDS = 8
TRACE_ENABLED = os.getenv("CHATBOT_TRACE", "0") != "0"
SUMMARY_EVERY_N_TURNS = 3


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_collections",
            "description": "List all database collections with document counts.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "describe_collection",
            "description": "Describe collection schema and sample documents.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {"type": "string"},
                    "sample_size": {"type": "integer", "minimum": 1, "maximum": 5},
                },
                "required": ["collection_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "query_database",
            "description": "Query MongoDB using filter, projection, sort, and limit.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {"type": "string"},
                    "filter": {"type": "object"},
                    "projection": {"type": "object"},
                    "sort": {"type": "object"},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 25},
                },
                "required": ["collection_name"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "aggregate_collection",
            "description": "Run a read-only aggregation pipeline for trend and summary analysis.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {"type": "string"},
                    "pipeline": {"type": "array", "items": {"type": "object"}},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 50},
                },
                "required": ["collection_name", "pipeline"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "insert_document",
            "description": "Insert a document into a collection after user confirmation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {"type": "string"},
                    "document": {"type": "object"},
                },
                "required": ["collection_name", "document"],
                "additionalProperties": False,
            },
        },
    },
]


def pretty_json(value: Any) -> str:
    return json.dumps(to_jsonable(value), indent=2, ensure_ascii=False)


def trace_block(title: str, payload: Any):
    if not TRACE_ENABLED:
        return

    print(f"\n[{title}]")

    if isinstance(payload, str):
        print(payload)
    else:
        print(pretty_json(payload))


def render_table(data: list[dict[str, Any]]) -> str:
    if not data:
        return "No records found."

    headers = list(data[0].keys())
    rows = [[row.get(header) for header in headers] for row in data]

    return tabulate(rows, headers=headers, tablefmt="grid")


def render_tool_result(result: dict[str, Any]) -> str:
    if not result.get("ok"):
        return f"Error: {result.get('error')}"

    data = result.get("data")

    if isinstance(data, dict):
        if "documents" in data:
            return render_table(data["documents"])
        if "collections" in data:
            return render_table(data["collections"])

    return pretty_json(data)


def empty_usage() -> dict[str, int]:
    return {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def usage_from_response(response) -> dict[str, int]:
    usage = getattr(response, "usage", None)

    if usage is None:
        return empty_usage()

    prompt_tokens = getattr(usage, "prompt_tokens", 0) or 0
    completion_tokens = getattr(usage, "completion_tokens", 0) or 0
    total_tokens = getattr(usage, "total_tokens", prompt_tokens + completion_tokens) or 0

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }


def add_usage(target: dict[str, int], extra: dict[str, int] | None) -> dict[str, int]:
    if not extra:
        return target

    target["prompt_tokens"] += extra.get("prompt_tokens", 0)
    target["completion_tokens"] += extra.get("completion_tokens", 0)
    target["total_tokens"] += extra.get("total_tokens", 0)
    return target


def execute_tool(toolbox: MongoToolbox, name: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        if name == "list_collections":
            return {"ok": True, "data": toolbox.list_collections()}
        if name == "describe_collection":
            return {"ok": True, "data": toolbox.describe_collection(**args)}
        if name == "query_database":
            return {"ok": True, "data": toolbox.query_database(**args)}
        if name == "aggregate_collection":
            return {"ok": True, "data": toolbox.aggregate_collection(**args)}
        if name == "insert_document":
            return _execute_with_confirmation(toolbox, args)
        return {"ok": False, "error": f"Unknown tool '{name}'."}
    except TypeError as exc:
        return {"ok": False, "error": f"Wrong parameters for {name}: {exc}"}
    except ValueError as exc:
        return {"ok": False, "error": f"Validation error: {exc}"}
    except Exception as exc:
        return {"ok": False, "error": f"Unexpected error: {exc}"}


def _execute_with_confirmation(toolbox: MongoToolbox, args: dict[str, Any]) -> dict[str, Any]:
    collection = args.get("collection_name")
    document = args.get("document", {})

    print("\n===== CONFIRM INSERT =====")
    print("Collection:", collection)

    for key, value in document.items():
        print(f"{key}: {value}")

    while True:
        choice = input("Insert document? (y/n): ").strip().lower()

        if choice in {"y", "yes"}:
            result = toolbox.insert_document(**args)
            print("Inserted successfully\n")
            return {"ok": True, "data": result}

        if choice in {"n", "no"}:
            print("Insert cancelled\n")
            return {"ok": False, "error": "User cancelled insert"}

        print("Please type y or n")


def build_turn_messages(
    toolbox: MongoToolbox,
    history: list[dict[str, str]],
    user_input: str,
    semantic_memories: list[str],
    long_term_summaries: list[str],
) -> list[dict[str, Any]]:
    system_prompt = build_system_prompt(
        database_name=toolbox.db.name,
        database_overview=toolbox.get_database_overview(),
        semantic_memories=semantic_memories,
        long_term_summaries=long_term_summaries[-5:],
    )

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    messages.extend(history[-MAX_CONTEXT:])
    messages.append({"role": "user", "content": user_input})
    return messages


def is_memory_worthy_exchange(user_input: str, answer: str) -> bool:
    normalized_user = " ".join(user_input.lower().split())
    normalized_answer = " ".join(answer.lower().split())

    if len(normalized_user) < 12:
        return False

    low_value_phrases = (
        "could you please provide the following information",
        "i need more information",
        "i do not have a response",
        "please clarify",
        "what database",
        "what collection",
    )

    return not any(phrase in normalized_answer for phrase in low_value_phrases)


def format_exchange_memory(user_input: str, answer: str) -> str:
    return "\n".join(
        [
            f"User goal: {user_input}",
            f"Resolved outcome: {answer}",
        ]
    )


def run_agent(client: OpenAI, toolbox: MongoToolbox, messages: list[dict[str, Any]]) -> dict[str, Any]:
    used_tools: list[str] = []
    usage = empty_usage()

    for round_number in range(1, MAX_TOOL_ROUNDS + 1):
        trace_block(
            f"ROUND {round_number} REQUEST TO OPENAI",
            {"model": MODEL, "messages": messages, "tools": TOOLS},
        )

        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
        )
        add_usage(usage, usage_from_response(response))

        message = response.choices[0].message
        trace_block(
            f"ROUND {round_number} RESPONSE FROM OPENAI",
            {
                "content": message.content or "",
                "tool_calls": [tool_call.model_dump() for tool_call in message.tool_calls or []],
            },
        )

        if message.tool_calls:
            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [tool_call.model_dump() for tool_call in message.tool_calls],
                }
            )

            for tool_call in message.tool_calls:
                args = json.loads(tool_call.function.arguments or "{}")
                used_tools.append(tool_call.function.name)
                trace_block(
                    f"ROUND {round_number} PARSED TOOL CALL",
                    {
                        "tool_name": tool_call.function.name,
                        "tool_call_id": tool_call.id,
                        "parsed_args": args,
                    },
                )

                result = execute_tool(toolbox, tool_call.function.name, args)

                trace_block(
                    f"ROUND {round_number} TOOL RESULT",
                    {
                        "tool_name": tool_call.function.name,
                        "tool_call_id": tool_call.id,
                        "result": result,
                    },
                )

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(to_jsonable(result)),
                    }
                )

            continue

        answer = message.content or "I do not have a response."
        messages.append({"role": "assistant", "content": answer})
        trace_block(f"ROUND {round_number} FINAL ASSISTANT ANSWER", {"answer": answer})
        return {
            "answer": answer,
            "tools_used": used_tools,
            "usage": usage,
        }

    raise RuntimeError("Agent exceeded the maximum number of tool rounds.")


def update_memories(
    semantic_memory: SemanticMemory,
    memory_store: MemoryStore,
    summarizer: Summarizer,
    history: list[dict[str, str]],
    user_input: str,
    answer: str,
):
    usage = empty_usage()
    semantic_stored = False
    strategic_stored = False
    strategic_note = None

    if is_memory_worthy_exchange(user_input, answer):
        store_result = semantic_memory.store_with_usage(
            format_exchange_memory(user_input, answer),
            metadata={"kind": "exchange"},
        )
        semantic_stored = True
        add_usage(usage, store_result.get("usage"))

    assistant_turns = sum(1 for message in history if message["role"] == "assistant")

    if assistant_turns and assistant_turns % SUMMARY_EVERY_N_TURNS == 0:
        conversation = "\n".join(f'{message["role"]}: {message["content"]}' for message in history[-6:])
        summary_result = summarizer.summarize_with_usage(conversation)
        add_usage(usage, summary_result.get("usage"))
        strategic_note = summary_result.get("summary")
        store_status = memory_store.add_summary(str(strategic_note))
        strategic_stored = bool(store_status.get("stored"))

    return {
        "semantic_memory_stored": semantic_stored,
        "strategic_memory_stored": strategic_stored,
        "strategic_note": strategic_note,
        "usage": usage,
    }


def print_memory_status(semantic_memory: SemanticMemory, memory_store: MemoryStore):
    notes = memory_store.recent(limit=5)

    print("Assistant: Memory status")
    print(f"- semantic vectors: {semantic_memory.count()}")
    print(f"- strategic notes: {len(memory_store.all_summaries())}")

    if notes:
        print("- recent strategic notes:")
        for note in notes:
            print(f"  - {note}")

    print()


def format_tool_status(tools_used: list[str]) -> str:
    if not tools_used:
        return "Tools: none"

    ordered_unique = list(dict.fromkeys(tools_used))
    return f"Tools: {', '.join(ordered_unique)}"


def format_memory_status(memory_result: dict[str, Any]) -> str:
    labels = []

    if memory_result.get("semantic_memory_stored"):
        labels.append("semantic")

    if memory_result.get("strategic_memory_stored"):
        labels.append("strategic")

    if labels:
        return f"✓ Memory stored: {', '.join(labels)}"

    return "Memory: skipped"


def format_token_status(turn_usage: dict[str, int], session_total_tokens: int) -> str:
    return (
        "Tokens: "
        f"prompt {turn_usage['prompt_tokens']} | "
        f"completion {turn_usage['completion_tokens']} | "
        f"total {turn_usage['total_tokens']} | "
        f"session {session_total_tokens}"
    )


def main():
    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key)
    toolbox = MongoToolbox()
    memory_store = MemoryStore()
    semantic_memory = SemanticMemory(client)
    summarizer = Summarizer(client, model=MODEL)

    try:
        toolbox.ping()
    except Exception as exc:
        raise SystemExit(f"MongoDB connection failed: {exc}") from exc

    history: list[dict[str, str]] = []
    session_usage = empty_usage()

    print("Mongo AI Agent")
    print("Model:", MODEL)
    print("Database:", toolbox.db.name)
    print(f"Trace mode: {'on' if TRACE_ENABLED else 'off'}")
    print("Type 'exit' to quit, 'reset' to clear chat history, 'memory-status' to inspect memory\n")

    try:
        while True:
            user_input = input("You: ").strip()

            if not user_input:
                continue

            if user_input.lower() in {"exit", "quit"}:
                break

            if user_input.lower() == "reset":
                history = []
                print("Assistant: Chat history cleared.\n")
                continue

            if user_input.lower() in {"memory", "memory-status"}:
                print_memory_status(semantic_memory, memory_store)
                continue

            try:
                semantic_search = semantic_memory.search_with_usage(user_input)
                semantic_memories = list(semantic_search["memories"])
            except Exception as exc:
                trace_block("SEMANTIC MEMORY SEARCH ERROR", {"error": str(exc)})
                semantic_search = {"memories": [], "usage": empty_usage()}
                semantic_memories = []

            messages = build_turn_messages(
                toolbox=toolbox,
                history=history,
                user_input=user_input,
                semantic_memories=semantic_memories,
                long_term_summaries=memory_store.all_summaries(),
            )

            agent_result = run_agent(client, toolbox, messages)
            answer = str(agent_result["answer"])

            history.append({"role": "user", "content": user_input})
            history.append({"role": "assistant", "content": answer})

            try:
                memory_result = update_memories(
                    semantic_memory=semantic_memory,
                    memory_store=memory_store,
                    summarizer=summarizer,
                    history=history,
                    user_input=user_input,
                    answer=answer,
                )
            except Exception as exc:
                trace_block("MEMORY UPDATE ERROR", {"error": str(exc)})
                memory_result = {
                    "semantic_memory_stored": False,
                    "strategic_memory_stored": False,
                    "strategic_note": None,
                    "usage": empty_usage(),
                }

            turn_usage = empty_usage()
            add_usage(turn_usage, semantic_search.get("usage"))
            add_usage(turn_usage, agent_result.get("usage"))
            add_usage(turn_usage, memory_result.get("usage"))
            add_usage(session_usage, turn_usage)

            print(f"Assistant: {answer}\n")
            print(format_tool_status(list(agent_result.get("tools_used", []))))
            print(format_memory_status(memory_result))
            print(format_token_status(turn_usage, session_usage["total_tokens"]))
            print()

    finally:
        semantic_memory.close()
        toolbox.close()


if __name__ == "__main__":
    main()
