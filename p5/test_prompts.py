from __future__ import annotations

import unittest

from prompts import build_summary_prompt, build_system_prompt


class PromptTests(unittest.TestCase):
    def test_build_system_prompt_includes_database_and_memory_sections(self):
        prompt = build_system_prompt(
            database_name="novatech",
            database_overview={"collections": [{"name": "sales", "fields": ["date", "revenue"]}]},
            semantic_memories=["User asked about revenue trends"],
            long_term_summaries=["User often analyzes sales performance"],
        )

        self.assertIn('database "novatech"', prompt)
        self.assertIn('"name": "sales"', prompt)
        self.assertIn("User asked about revenue trends", prompt)
        self.assertIn("User often analyzes sales performance", prompt)

    def test_build_summary_prompt_embeds_conversation(self):
        prompt = build_summary_prompt("user: show revenue trends")

        self.assertIn("show revenue trends", prompt)
        self.assertIn("Summary:", prompt)


if __name__ == "__main__":
    unittest.main()
