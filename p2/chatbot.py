from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI

from mongo_tools import MongoToolbox, to_jsonable


MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
MAX_TOOL_ROUNDS = 8
TRACE_ENABLED = os.getenv("CHATBOT_TRACE", "1") != "0"

SYSTEM_PROMPT = """
You are a terminal MongoDB assistant for a database called novatech.

Use the available tools whenever the user asks about database contents, schema,
counts, filters, sorting, or sample data. Do not invent database results.
If the user asks for something ambiguous, ask a brief follow-up question.
Keep answers compact and practical.

Tool selection guide:
- Use list_collections to see available collections.
- Use describe_collection to inspect schema and sample documents.
- Use query_database to fetch matching documents.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_collections",
            "description": "List all collections in the novatech database with their document counts. Use this first if you don't know what collections exist.",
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
            "description": "Show field names, types, and sample documents for a collection. Use this to understand the schema before writing a query.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {
                        "type": "string",
                        "description": "Collection to inspect. Example: \"employees\"",
                    }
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
            "description": "Run a read-only MongoDB find() against a collection. Supports filtering, projection, sorting, and limiting.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {
                        "type": "string",
                        "description": "Collection to query. Example: \"orders\"",
                    },
                    "filter": {
                        "type": "object",
                        "description": "MongoDB filter object. Example: {\"department\": \"Engineering\", \"salary\": {\"$gt\": 100000}}",
                    },
                    "projection": {
                        "type": "object",
                        "description": "Fields to include (1) or exclude (0). Example: {\"name\": 1, \"salary\": 1, \"_id\": 0}",
                    },
                    "sort": {
                        "type": "object",
                        "description": "Sort order. 1 = ascending, -1 = descending. Example: {\"salary\": -1}",
                    },
                    "limit": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": 25,
                        "description": "Max documents to return. Default 10.",
                    },
                },
                "required": ["collection_name"],
                "additionalProperties": False,
            },
        },
    },
]


def execute_tool(toolbox: MongoToolbox, name: str, args: dict[str, Any]) -> dict[str, Any]:
    try:
        if name == "list_collections":
            return {"ok": True, "data": toolbox.list_collections()}
        if name == "describe_collection":
            return {"ok": True, "data": toolbox.describe_collection(**args)}
        if name == "query_database":
            return {"ok": True, "data": toolbox.query_database(**args)}
        return {"ok": False, "error": f"Unknown tool '{name}'."}
    except TypeError as exc:
        # TypeError means the LLM sent a parameter name that doesn't exist in the function.
        # Instead of a raw traceback, tell the LLM exactly what parameters are valid.
        # This is the difference between the model giving up vs retrying correctly.
        if "unexpected keyword argument" in str(exc):
            return {
                "ok": False,
                "error": (
                    f"Wrong parameter name: {exc}. "
                    f"Valid parameters for {name}: "
                    + {
                        "list_collections": "none",
                        "describe_collection": "collection_name",
                        "query_database": "collection_name, filter, projection, sort, limit",
                    }.get(name, "unknown")
                ),
            }
        return {"ok": False, "error": str(exc)}
    except ValueError as exc:
        # ValueError comes from our own validation (_validate_filter, _validate_sort, etc).
        # These messages are already clear because we wrote them ourselves.
        return {"ok": False, "error": f"Validation error: {exc}"}
    except Exception as exc:
        # Catch-all for unexpected errors. Still return structured JSON, never crash.
        return {"ok": False, "error": f"Unexpected error: {exc}"}


def pretty_json(value: Any) -> str:
    return json.dumps(to_jsonable(value), indent=2, ensure_ascii=False)


def trace_block(title: str, payload: Any) -> None:
    if not TRACE_ENABLED:
        return
    print(f"\n[{title}]")
    if isinstance(payload, str):
        print(payload)
    else:
        print(pretty_json(payload))


def run_agent(client: OpenAI, toolbox: MongoToolbox, messages: list[dict[str, Any]]) -> str:
    for round_number in range(1, MAX_TOOL_ROUNDS + 1):
        trace_block(
            f"ROUND {round_number} REQUEST TO OPENAI",
            {
                "model": MODEL,
                "messages": messages,
                "tools": TOOLS,
            },
        )
        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
        )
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
                trace_block(
                    f"ROUND {round_number} TOOL MESSAGE SENT BACK",
                    messages[-1],
                )
            continue

        answer = message.content or "I do not have a response."
        messages.append({"role": "assistant", "content": answer})
        trace_block(
            f"ROUND {round_number} FINAL ASSISTANT ANSWER",
            {"answer": answer},
        )
        return answer

    raise RuntimeError("Agent exceeded the maximum number of tool rounds.")


def main() -> None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set.")

    client = OpenAI(api_key=api_key)
    toolbox = MongoToolbox()

    try:
        toolbox.ping()
    except Exception as exc:
        raise SystemExit(f"MongoDB connection failed: {exc}") from exc

    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("Mongo Terminal Agent")
    print(f"Model: {MODEL}")
    print(f"Database: {toolbox.db.name}")
    print(f"Trace mode: {'on' if TRACE_ENABLED else 'off'}")
    print("Type 'exit' to quit, 'reset' to clear chat history.\n")

    try:
        while True:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in {"exit", "quit"}:
                break
            if user_input.lower() == "reset":
                messages = [{"role": "system", "content": SYSTEM_PROMPT}]
                print("Assistant: Chat history cleared.\n")
                continue

            messages.append({"role": "user", "content": user_input})
            trace_block("USER MESSAGE ADDED", messages[-1])
            answer = run_agent(client, toolbox, messages)
            print(f"Assistant: {answer}\n")
    finally:
        toolbox.close()


if __name__ == "__main__":
    main()