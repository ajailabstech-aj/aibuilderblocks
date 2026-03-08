from __future__ import annotations

import json
import os
from typing import Any

from openai import OpenAI
from tabulate import tabulate

from mongo_tools import MongoToolbox, to_jsonable


MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

MAX_TOOL_ROUNDS = 8
MAX_TOOL_RETRIES = 3

TRACE_ENABLED = os.getenv("CHATBOT_TRACE", "1") != "0"


SYSTEM_PROMPT = """
You are a terminal MongoDB assistant for a database called novatech.

Use the available tools whenever the user asks about database contents, schema,
counts, filters, sorting, or sample data. Do not invent database results.

If the user asks something ambiguous, ask a short clarification question.

Always rely on tools for database answers.
"""


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_collections",
            "description": "List collections and document counts.",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "describe_collection",
            "description": "Describe schema and sample documents of a collection.",
            "parameters": {
                "type": "object",
                "properties": {
                    "collection_name": {"type": "string"}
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
            "description": "Query MongoDB collection with filtering, sorting, projection and limit.",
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
            "name": "insert_document",
            "description": "Insert a document into a collection.",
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


def execute_tool(toolbox: MongoToolbox, name: str, args: dict[str, Any]) -> dict[str, Any]:

    try:

        if name == "list_collections":
            return {"ok": True, "data": toolbox.list_collections()}

        if name == "describe_collection":
            return {"ok": True, "data": toolbox.describe_collection(**args)}

        if name == "query_database":
            return {"ok": True, "data": toolbox.query_database(**args)}

        if name == "insert_document":
            return _execute_with_confirmation(toolbox, args)

        return {"ok": False, "error": f"Unknown tool '{name}'"}

    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _execute_with_confirmation(toolbox: MongoToolbox, args: dict[str, Any]) -> dict[str, Any]:

    collection = args.get("collection_name")
    document = args.get("document", {})

    print("\n" + "=" * 50)
    print("CONFIRM INSERT")
    print("=" * 50)
    print("Collection:", collection)

    for k, v in document.items():
        print(f"{k}: {v}")

    print("=" * 50)

    while True:

        choice = input("Insert document? (y/n): ").lower().strip()

        if choice in ("y", "yes"):
            result = toolbox.insert_document(**args)
            print("Inserted successfully\n")
            return {"ok": True, "data": result}

        if choice in ("n", "no"):
            print("Insert cancelled\n")
            return {"ok": False, "error": "User cancelled insert"}

        print("Please type y or n")


def pretty_json(value: Any) -> str:
    return json.dumps(to_jsonable(value), indent=2, ensure_ascii=False)


def render_table(data: list[dict]) -> str:

    if not data:
        return "No records found."

    headers = data[0].keys()
    rows = [row.values() for row in data]

    return tabulate(rows, headers=headers, tablefmt="grid")


def render_tool_result(result: dict) -> str:

    if not result.get("ok"):
        return f"Error: {result.get('error')}"

    data = result.get("data")

    if isinstance(data, dict):

        if "documents" in data:
            return render_table(data["documents"])

        if "collections" in data:
            return render_table(data["collections"])

    return pretty_json(data)


def trace_block(title: str, payload: Any):

    if not TRACE_ENABLED:
        return

    print(f"\n[{title}]")

    if isinstance(payload, str):
        print(payload)
    else:
        print(pretty_json(payload))


def run_agent(client: OpenAI, toolbox: MongoToolbox, messages: list[dict[str, Any]]) -> str:

    for round_number in range(1, MAX_TOOL_ROUNDS + 1):

        response = client.chat.completions.create(
            model=MODEL,
            messages=messages,
            tools=TOOLS,
        )

        message = response.choices[0].message

        if message.tool_calls:

            messages.append(
                {
                    "role": "assistant",
                    "content": message.content or "",
                    "tool_calls": [t.model_dump() for t in message.tool_calls],
                }
            )

            for tool_call in message.tool_calls:

                args = json.loads(tool_call.function.arguments or "{}")

                retries = 0

                while retries < MAX_TOOL_RETRIES:

                    result = execute_tool(toolbox, tool_call.function.name, args)

                    print("\nTool Result:")
                    print(render_tool_result(result))
                    print()

                    if result.get("ok"):
                        break

                    retries += 1

                    if retries >= MAX_TOOL_RETRIES:
                        print("Tool failed after maximum retries\n")
                        break

                    print(f"Retrying tool call ({retries}/{MAX_TOOL_RETRIES})...\n")

                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": json.dumps(to_jsonable(result)),
                        }
                    )

                    retry_response = client.chat.completions.create(
                        model=MODEL,
                        messages=messages,
                        tools=TOOLS,
                    )

                    retry_msg = retry_response.choices[0].message

                    if not retry_msg.tool_calls:
                        break

                    tool_call = retry_msg.tool_calls[0]
                    args = json.loads(tool_call.function.arguments or "{}")

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "content": json.dumps(to_jsonable(result)),
                    }
                )

            continue

        answer = message.content or "No response"
        messages.append({"role": "assistant", "content": answer})
        return answer

    raise RuntimeError("Agent exceeded maximum tool rounds")


def main():

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise SystemExit("OPENAI_API_KEY not set")

    client = OpenAI(api_key=api_key)

    toolbox = MongoToolbox()

    try:
        toolbox.ping()
    except Exception as exc:
        raise SystemExit(f"MongoDB connection failed: {exc}")

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    print("Mongo Terminal Agent")
    print("Model:", MODEL)
    print("Database:", toolbox.db.name)
    print("Type 'exit' to quit, 'reset' to clear history\n")

    try:

        while True:

            user_input = input("You: ").strip()

            if not user_input:
                continue

            if user_input.lower() in {"exit", "quit"}:
                break

            if user_input.lower() == "reset":
                messages = [{"role": "system", "content": SYSTEM_PROMPT}]
                print("Chat history cleared\n")
                continue

            messages.append({"role": "user", "content": user_input})

            answer = run_agent(client, toolbox, messages)

            print("Assistant:", answer, "\n")

    finally:
        toolbox.close()


if __name__ == "__main__":
    main()