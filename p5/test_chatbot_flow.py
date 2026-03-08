from __future__ import annotations

import json
import sys
import unittest
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from bson import ObjectId

sys.path.insert(0, str(Path(__file__).resolve().parent))

import chatbot


class FakeToolFunction:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class FakeToolCall:
    def __init__(self, call_id, name, arguments):
        self.id = call_id
        self.function = FakeToolFunction(name, arguments)

    def model_dump(self):
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.function.name,
                "arguments": self.function.arguments,
            },
        }


class FakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **_kwargs):
        return self._responses.pop(0)


class FakeToolbox:
    def __init__(self):
        self.db = SimpleNamespace(name="novatech")

    def get_database_overview(self):
        return {"database": "novatech", "collections": [{"name": "sales", "fields": ["date", "revenue"]}]}


class FakeSemanticMemory:
    def __init__(self):
        self.items = []

    def store_with_usage(self, text, metadata=None):
        self.items.append({"text": text, "metadata": metadata})
        return {
            "id": "memory-1",
            "usage": {"prompt_tokens": 3, "completion_tokens": 0, "total_tokens": 3},
        }


class FakeMemoryStore:
    def __init__(self):
        self.saved = []

    def add_summary(self, summary):
        self.saved.append(summary)
        return {"stored": True}


class FakeSummarizer:
    def __init__(self, summary):
        self.summary = summary

    def summarize_with_usage(self, _conversation):
        return {
            "summary": self.summary,
            "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
        }


class ChatbotFlowTests(unittest.TestCase):
    def test_build_turn_messages_includes_database_context_and_history(self):
        toolbox = FakeToolbox()

        messages = chatbot.build_turn_messages(
            toolbox=toolbox,
            history=[{"role": "assistant", "content": "Previous answer"}],
            user_input="show revenue trends",
            semantic_memories=["User asked about revenue trends before"],
            long_term_summaries=["User often reviews sales data"],
        )

        self.assertEqual(messages[0]["role"], "system")
        self.assertIn('"name": "sales"', messages[0]["content"])
        self.assertIn("User often reviews sales data", messages[0]["content"])
        self.assertEqual(messages[-1]["content"], "show revenue trends")

    def test_run_agent_handles_json_safe_tool_result(self):
        tool_call = FakeToolCall("call_1", "query_database", '{"collection_name":"sales"}')
        first_message = SimpleNamespace(content="", tool_calls=[tool_call])
        second_message = SimpleNamespace(content="Here are the latest sales rows.", tool_calls=[])
        responses = [
            SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
            SimpleNamespace(choices=[SimpleNamespace(message=second_message)]),
        ]
        client = FakeClient(responses)
        messages = [{"role": "system", "content": "prompt"}]

        with patch.object(
            chatbot,
            "execute_tool",
            return_value={
                "ok": True,
                "data": {"documents": [{"_id": ObjectId(), "revenue": 120}]},
            },
        ):
            result = chatbot.run_agent(client, toolbox=object(), messages=messages)

        self.assertEqual(result["answer"], "Here are the latest sales rows.")
        self.assertEqual(result["tools_used"], ["query_database"])
        tool_messages = [message for message in messages if message["role"] == "tool"]
        self.assertEqual(len(tool_messages), 1)
        payload = json.loads(tool_messages[0]["content"])
        self.assertTrue(payload["ok"])
        self.assertIn("$oid", payload["data"]["documents"][0]["_id"])

    def test_run_agent_traces_request_and_tool_flow(self):
        tool_call = FakeToolCall("call_1", "aggregate_collection", '{"collection_name":"sales","pipeline":[{"$sort":{"revenue":-1}}]}')
        first_message = SimpleNamespace(content="", tool_calls=[tool_call])
        second_message = SimpleNamespace(content="Done.", tool_calls=[])
        responses = [
            SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
            SimpleNamespace(choices=[SimpleNamespace(message=second_message)]),
        ]
        client = FakeClient(responses)
        messages = [{"role": "system", "content": "prompt"}]
        output = StringIO()

        with patch.object(
            chatbot,
            "TRACE_ENABLED",
            True,
        ), patch.object(
            chatbot,
            "execute_tool",
            return_value={"ok": True, "data": {"documents": [{"_id": ObjectId(), "revenue": 120}]}},
        ), patch("sys.stdout", output):
            chatbot.run_agent(client, toolbox=object(), messages=messages)

        text = output.getvalue()
        self.assertIn("[ROUND 1 REQUEST TO OPENAI]", text)
        self.assertIn("[ROUND 1 PARSED TOOL CALL]", text)
        self.assertIn("[ROUND 1 TOOL RESULT]", text)
        self.assertIn("[ROUND 2 FINAL ASSISTANT ANSWER]", text)

    def test_update_memories_stores_only_high_value_exchange(self):
        semantic_memory = FakeSemanticMemory()
        memory_store = FakeMemoryStore()
        summarizer = FakeSummarizer("User often analyzes order revenue trends by month.")
        history = [
            {"role": "user", "content": "show sales revenue trends"},
            {"role": "assistant", "content": "I analyzed monthly order revenue trends."},
            {"role": "user", "content": "compare this with last quarter"},
            {"role": "assistant", "content": "Last quarter revenue was lower."},
            {"role": "user", "content": "show top sales reps"},
            {"role": "assistant", "content": "Ravi Iyer leads the current period."},
        ]

        result = chatbot.update_memories(
            semantic_memory=semantic_memory,
            memory_store=memory_store,
            summarizer=summarizer,
            history=history,
            user_input="show top sales reps",
            answer="Ravi Iyer leads the current period.",
        )

        self.assertEqual(len(semantic_memory.items), 1)
        self.assertIn("User goal: show top sales reps", semantic_memory.items[0]["text"])
        self.assertEqual(memory_store.saved, ["User often analyzes order revenue trends by month."])
        self.assertTrue(result["usage"]["total_tokens"] > 0)

    def test_update_memories_skips_low_value_exchange(self):
        semantic_memory = FakeSemanticMemory()
        memory_store = FakeMemoryStore()
        summarizer = FakeSummarizer("NONE")
        history = [
            {"role": "user", "content": "show sales revenue trends"},
            {"role": "assistant", "content": "Could you please provide the following information?"},
        ]

        result = chatbot.update_memories(
            semantic_memory=semantic_memory,
            memory_store=memory_store,
            summarizer=summarizer,
            history=history,
            user_input="show sales revenue trends",
            answer="Could you please provide the following information?",
        )

        self.assertEqual(semantic_memory.items, [])
        self.assertFalse(result["semantic_memory_stored"])

    def test_format_status_lines(self):
        self.assertEqual(chatbot.format_tool_status(["query_database", "query_database"]), "Tools: query_database")
        self.assertEqual(
            chatbot.format_memory_status(
                {"semantic_memory_stored": True, "strategic_memory_stored": False}
            ),
            "✓ Memory stored: semantic",
        )
        self.assertIn(
            "session 30",
            chatbot.format_token_status(
                {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                30,
            ),
        )


if __name__ == "__main__":
    unittest.main()
