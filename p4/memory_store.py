import json
from pathlib import Path


MEMORY_FILE = Path("memory/notes.json")


class MemoryStore:

    def __init__(self):
        MEMORY_FILE.parent.mkdir(exist_ok=True)

        if not MEMORY_FILE.exists():
            MEMORY_FILE.write_text("{}")

    def load(self):
        with open(MEMORY_FILE, "r") as f:
            return json.load(f)

    def save(self, data):
        with open(MEMORY_FILE, "w") as f:
            json.dump(data, f, indent=2)

    def save_note(self, key, value):

        data = self.load()
        data[key] = value

        self.save(data)

        return {
            "saved": True,
            "key": key,
            "value": value
        }

    def recall_note(self, key):

        data = self.load()

        if key not in data:
            return {
                "found": False,
                "key": key
            }

        return {
            "found": True,
            "key": key,
            "value": data[key]
        }