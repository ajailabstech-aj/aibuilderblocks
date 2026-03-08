import os
from openai import OpenAI
from semantic_memory_qdrant import SemanticMemory

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

memory = SemanticMemory(client)

memory.store("User asked about sales revenue trends", 1)
memory.store("User analyzed engineering salaries", 2)
memory.store("User is interested in marketing analytics", 3)

print("vectors stored:", memory.count())

results = memory.search("revenue discussion")

print("\nMost relevant memories:")
print(results)

memory.close()