from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import memory_store


class MemoryStoreTests(unittest.TestCase):
    def test_all_summaries_filters_generic_and_duplicate_notes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            fake_file = Path(temp_dir) / "notes.json"
            fake_file.write_text(
                '["User often analyzes order revenue trends by month.","User often analyzes order revenue trends by month.","The user has a stable interest in understanding and analyzing the \\"novatech\\" database, which includes collections for departments, employees, orders, and products with detailed field information."]',
                encoding="utf-8",
            )

            with patch.object(memory_store, "MEMORY_FILE", fake_file):
                store = memory_store.MemoryStore()
                summaries = store.all_summaries()

            self.assertEqual(summaries, ["User often analyzes order revenue trends by month."])

    def test_add_summary_rejects_filtered_text(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            fake_file = Path(temp_dir) / "notes.json"

            with patch.object(memory_store, "MEMORY_FILE", fake_file):
                store = memory_store.MemoryStore()
                result = store.add_summary(
                    'The user has a stable interest in understanding and analyzing the "novatech" database, which includes collections for departments, employees, orders, and products with detailed field information.'
                )
                summaries = store.all_summaries()

            self.assertEqual(result["stored"], False)
            self.assertEqual(summaries, [])


if __name__ == "__main__":
    unittest.main()
