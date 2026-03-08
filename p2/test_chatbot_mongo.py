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
from mongo_tools import MongoToolbox, to_jsonable


class FakeCursor:
    def __init__(self, documents):
        self._documents = list(documents)

    def sort(self, items):
        for field, direction in reversed(items):
            reverse = direction == -1
            self._documents.sort(key=lambda doc: doc.get(field), reverse=reverse)
        return self

    def limit(self, amount):
        return self._documents[:amount]


class FakeCollection:
    def __init__(self, documents):
        self._documents = list(documents)

    def count_documents(self, _filter):
        return len(self._documents)

    def find(self, _filter, projection=None):
        documents = list(self._documents)
        if projection:
            include_id = projection.get("_id", 1) != 0
            filtered = []
            for doc in documents:
                projected = {}
                for key, value in doc.items():
                    if key == "_id" and not include_id:
                        continue
                    projected[key] = value
                filtered.append(projected)
            documents = filtered
        return FakeCursor(documents)


class FakeDatabase:
    def __init__(self, collections):
        self._collections = collections
        self.name = "novatech"

    def list_collection_names(self):
        return list(self._collections.keys())

    def __getitem__(self, name):
        return self._collections[name]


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
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create),
        )

    def _create(self, **_kwargs):
        return self._responses.pop(0)


class MongoToolsTests(unittest.TestCase):
    def test_to_jsonable_converts_object_id(self):
        result = to_jsonable({"_id": ObjectId()})
        self.assertIsInstance(result["_id"], dict)
        self.assertIn("$oid", result["_id"])

    def test_query_database_returns_json_safe_documents(self):
        toolbox = MongoToolbox.__new__(MongoToolbox)
        toolbox.db = FakeDatabase(
            {
                "orders": FakeCollection(
                    [
                        {"_id": ObjectId(), "item": "Mouse", "total": 499},
                        {"_id": ObjectId(), "item": "Keyboard", "total": 999},
                    ]
                )
            }
        )

        result = toolbox.query_database("orders", limit=2)

        self.assertEqual(result["collection"], "orders")
        self.assertEqual(result["returned_count"], 2)
        self.assertIsInstance(result["documents"][0]["_id"], dict)
        self.assertIn("$oid", result["documents"][0]["_id"])

    def test_describe_collection_returns_field_summary_and_samples(self):
        toolbox = MongoToolbox.__new__(MongoToolbox)
        toolbox.db = FakeDatabase(
            {
                "orders": FakeCollection(
                    [
                        {"_id": ObjectId(), "item": "Mouse", "total": 499, "status": "paid"},
                        {"_id": ObjectId(), "item": "Keyboard", "total": 999, "status": "pending"},
                    ]
                )
            }
        )

        result = toolbox.describe_collection("orders", sample_size=2)

        self.assertEqual(result["collection"], "orders")
        self.assertEqual(result["document_count"], 2)
        self.assertEqual(result["sample_documents"][0]["item"], "Mouse")
        self.assertNotIn("_id", result["sample_documents"][0])
        self.assertIn({"name": "item", "sample_types": ["str"]}, result["fields"])
        self.assertIn({"name": "total", "sample_types": ["int"]}, result["fields"])


class ChatbotToolFlowTests(unittest.TestCase):
    def test_run_agent_handles_object_id_tool_results(self):
        tool_call = FakeToolCall("call_1", "query_database", '{"collection_name":"orders"}')
        first_message = SimpleNamespace(content="", tool_calls=[tool_call])
        second_message = SimpleNamespace(content="Here are the orders.", tool_calls=[])
        responses = [
            SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
            SimpleNamespace(choices=[SimpleNamespace(message=second_message)]),
        ]
        client = FakeClient(responses)
        messages = [{"role": "system", "content": chatbot.SYSTEM_PROMPT}]

        with patch.object(
            chatbot,
            "execute_tool",
            return_value={
                "ok": True,
                "data": {"documents": [{"_id": ObjectId(), "item": "Mouse"}]},
            },
        ):
            answer = chatbot.run_agent(client, toolbox=object(), messages=messages)

        self.assertEqual(answer, "Here are the orders.")
        tool_messages = [message for message in messages if message["role"] == "tool"]
        self.assertEqual(len(tool_messages), 1)
        payload = json.loads(tool_messages[0]["content"])
        self.assertEqual(payload["ok"], True)
        self.assertIn("$oid", payload["data"]["documents"][0]["_id"])

    def test_run_agent_traces_request_and_tool_flow(self):
        tool_call = FakeToolCall("call_1", "query_database", '{"collection_name":"orders"}')
        first_message = SimpleNamespace(content="", tool_calls=[tool_call])
        second_message = SimpleNamespace(content="Done.", tool_calls=[])
        responses = [
            SimpleNamespace(choices=[SimpleNamespace(message=first_message)]),
            SimpleNamespace(choices=[SimpleNamespace(message=second_message)]),
        ]
        client = FakeClient(responses)
        messages = [{"role": "system", "content": chatbot.SYSTEM_PROMPT}]
        output = StringIO()

        with patch.object(
            chatbot,
            "TRACE_ENABLED",
            True,
        ), patch.object(
            chatbot,
            "execute_tool",
            return_value={"ok": True, "data": {"documents": [{"_id": ObjectId()}]}},
        ), patch("sys.stdout", output):
            chatbot.run_agent(client, toolbox=object(), messages=messages)

        text = output.getvalue()
        self.assertIn("[ROUND 1 REQUEST TO OPENAI]", text)
        self.assertIn("[ROUND 1 PARSED TOOL CALL]", text)
        self.assertIn("[ROUND 1 TOOL RESULT]", text)
        self.assertIn("[ROUND 2 FINAL ASSISTANT ANSWER]", text)


if __name__ == "__main__":
    unittest.main()
