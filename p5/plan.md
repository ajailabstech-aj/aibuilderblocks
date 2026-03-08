# p5 Plan: Mongo Agent Memory Roadmap

## Project Goal

Build a terminal MongoDB agent that can:

- answer database questions using tools instead of guessing
- maintain short-term conversational context
- recall relevant prior exchanges through vector memory
- save durable long-term strategic notes
- keep prompts modular and understandable

This project should also function as a learning project for agent memory management, not only as an implementation exercise.

## Current State

### Completed Foundation

- [x] MongoDB tool-calling agent
- [x] short-term chat history in the main loop
- [x] semantic memory with Qdrant
- [x] long-term strategic memory in `memory/notes.json`
- [x] prompt definitions separated into `prompts.py`
- [x] aggregation support for analytics-style questions
- [x] compact per-turn runtime status
- [x] token usage reporting
- [x] basic tests for prompts, Mongo tools, chatbot flow, and memory store

### Known Gaps

- [ ] no explicit user command to force long-term memory writes
- [ ] no explicit memory routing policy beyond heuristics
- [ ] no importance scoring for memories
- [ ] no consolidation from many semantic memories into fewer strategic notes
- [ ] no memory update or delete workflow
- [ ] no distinction between episodic and semantic facts
- [ ] no evaluation suite for memory quality on real conversations

## Memory Learning Goals

### Goal 1: Understand Current Memory Layers

Outcome:
Be able to explain what short-term, semantic, and strategic memory each do in this project.

Tasks:
- [x] identify where short-term history is built
- [x] identify where semantic memory is stored and retrieved
- [x] identify where strategic memory is summarized and saved
- [x] document current memory behavior in `README.md`

### Goal 2: Understand Memory Write Rules

Outcome:
Know exactly why a message goes to semantic memory, strategic memory, both, or neither.

Tasks:
- [x] document the semantic write heuristic
- [x] document the strategic summary trigger rule
- [x] document strategic memory filtering and deduplication
- [ ] add explicit user command such as `remember this`
- [ ] add explicit user command such as `summarize this thread`

### Goal 3: Understand Memory Read Rules

Outcome:
Know when the agent consults each memory type during a turn.

Tasks:
- [x] document how semantic memories are searched before a turn
- [x] document how long-term summaries are injected into the system prompt
- [x] document how short-term history is included
- [ ] add retrieval policy controls such as memory count and relevance thresholds
- [ ] test retrieval quality with repeated topic changes

### Goal 4: Improve Memory Quality

Outcome:
Store fewer low-value memories and more durable high-value ones.

Tasks:
- [x] stop storing low-value clarification failures
- [x] store full resolved exchanges instead of split fragments
- [x] filter generic schema-summary notes
- [x] deduplicate strategic notes
- [ ] add importance scoring for semantic memories
- [ ] add consolidation from semantic memory into strategic memory
- [ ] add stale-memory cleanup or archival

### Goal 5: Learn Agent Memory Techniques Beyond This Demo

Outcome:
Move from a working demo to a more realistic agent memory architecture.

Tasks:
- [ ] separate episodic memory from semantic memory
- [ ] support explicit forget or update commands
- [ ] add memory inspection by category
- [ ] add evaluation cases for false recall and missed recall
- [ ] add a benchmark conversation set for memory behavior

### Goal 6: Use This Project as a Memory Strategy Teaching Guide

Outcome:
Be able to use this repository to learn different agent memory strategies, their tradeoffs, and when each one is appropriate.

Tasks:
- [x] add a README section that explains memory strategies in teaching terms
- [x] compare current memory strategies with alternative strategies
- [x] explain what this project implements versus what is only discussed conceptually
- [ ] add worked examples showing the same user request under different memory strategies
- [ ] add a glossary for episodic, semantic, strategic, retrieval, routing, and consolidation

## Implementation Workstreams

### Workstream A: Core Agent

- [x] rebuild the tool loop
- [x] use real DB overview in prompts
- [x] support query and aggregation workflows
- [ ] run a fully verified live smoke test with OpenAI key available

### Workstream B: Prompt Design

- [x] move prompts into a separate module
- [x] include DB overview in the system prompt
- [x] include semantic and strategic memory in the prompt
- [ ] split prompts further into `system`, `memory`, and `summarizer` sections if needed

### Workstream C: Memory Management

- [x] add semantic storage and search
- [x] add strategic note storage
- [x] add memory quality filters
- [x] add memory-status inspection
- [ ] add explicit routing rules
- [ ] add memory deletion and update support

### Workstream D: Testing

- [x] prompt tests
- [x] Mongo tool tests
- [x] chatbot flow tests
- [x] memory store tests
- [ ] scenario tests for memory read/write behavior across multiple turns

## Practical Next Tasks

These are the next highest-value tasks if you continue this project:

1. Add explicit memory commands.
   Example goals: `remember this`, `forget this`, `save as summary`, `what do you remember about me`.

2. Add memory routing.
   Decide deliberately whether a fact should go to short-term, semantic, or strategic memory.

3. Add memory importance scoring.
   Not every successful answer should become a vector memory.

4. Add strategic consolidation.
   Periodically merge several semantic memories into one better strategic note.

5. Add memory evaluation scenarios.
   Verify whether the agent recalls the right thing and avoids noisy recalls.

## Current Verification

- [x] `python -m unittest`
- [x] local MongoDB schema inspection
- [ ] live OpenAI chat smoke test in the current environment

## Files To Study

- `chatbot.py`
  Main turn loop, tool calling, memory updates, token reporting.

- `semantic_memory_qdrant.py`
  Vector embedding, Qdrant storage, semantic search.

- `memory_store.py`
  Strategic memory filtering, deduplication, and persistence.

- `prompts.py`
  System prompt and summarizer prompt behavior.

- `README.md`
  Detailed explanation of memory management and current agent behavior.
