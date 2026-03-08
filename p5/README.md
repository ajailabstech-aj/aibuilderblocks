# Mongo Agent with Memory Management

## What This Project Is

This project is a terminal-based MongoDB agent. It answers natural-language questions about a MongoDB database and uses multiple memory layers to retain context across turns.

The project is intentionally small enough to study, but it already includes the main memory patterns used in practical agents:

- short-term working memory
- semantic vector memory
- long-term strategic memory
- prompt assembly using current state plus memory
- tool-calling instead of free-form guessing

This README is both:

- an implementation guide for the current codebase
- a teaching guide for agent memory strategies

That distinction matters. Some things are implemented now in code, and some things are important concepts that are not fully implemented yet.

## How To Use This Repository For Learning

Use the project in two ways at the same time.

1. Read it as a working implementation.
   Study how the code stores, retrieves, filters, and injects memory.

2. Read it as a memory-strategy study guide.
   Use the comparison sections below to understand when a specific memory strategy should be used.

When reading the project, keep this separation clear:

- implemented now
  Behavior that exists in code today.

- discussed for learning
  Behavior that matters in memory-agent design, but is not fully built in this repository yet.

## Why Memory Exists in This Agent

Without memory, a chatbot only sees the current prompt and recent messages. That is usually not enough for:

- follow-up questions
- recurring user goals
- project continuity
- preferences
- long-running workflows
- recalling prior analysis

This project uses multiple memory layers because one memory strategy cannot solve all of those problems well.

## The Main Memory Layers in This Project

### 1. Short-Term Memory

Short-term memory is the recent conversation history held inside the running session.

Purpose:

- keep track of the active conversation
- support follow-up questions
- preserve local continuity

Where it lives:

- in the `history` list in [chatbot.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/chatbot.py)

How it is used:

- recent turns are included in the next request sent to the model
- the history is trimmed by `MAX_CONTEXT`

Good use cases:

- "what about the previous result?"
- "compare this with the last answer"
- "do the same for employees"

Weakness:

- does not persist across restarts
- does not scale well for long histories

### 2. Semantic Memory

Semantic memory is vector-based retrieval memory stored in Qdrant.

Purpose:

- retrieve earlier exchanges by meaning instead of exact wording
- bring back relevant past work when the user returns to a topic

Where it lives:

- `vector_db/`
- implemented in [semantic_memory_qdrant.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/semantic_memory_qdrant.py)

What is currently stored:

- a high-value resolved exchange

Current stored format:

```text
User goal: <user request>
Resolved outcome: <assistant answer>
```

How it is written:

- the exchange must pass the semantic write heuristic in [chatbot.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/chatbot.py)
- low-value clarification failures are skipped

How it is read:

- before each turn, the current user input is embedded
- Qdrant returns similar memories
- those memories are injected into the system prompt

Good use cases:

- "we discussed revenue earlier"
- "show that kind of analysis again"
- similar requests expressed with different wording

Weakness:

- retrieval can be noisy
- similarity is not the same as importance
- it does not automatically decide whether something is a durable fact

### 3. Strategic Memory

Strategic memory is long-term compressed memory stored as text summaries.

Purpose:

- save durable patterns instead of full conversations
- compress repeated behavior into useful long-term notes
- preserve stable context across longer time spans

Where it lives:

- `memory/notes.json`
- write and filtering logic in [memory_store.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/memory_store.py)
- summary generation in [summarizer.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/summarizer.py)

Examples of good strategic notes:

- User often analyzes order revenue trends by month.
- User prefers compact answers with direct Mongo results.
- User is building a Mongo agent with strategic memory and vector recall.

Examples of bad strategic notes:

- The database has collections departments, employees, orders, products.
- Metadata was stored for future reference.
- A raw dump of one assistant answer.

Why those are bad:

- database schema already comes directly from MongoDB tools
- raw schema summaries duplicate a better source of truth
- strategic memory should keep durable patterns, not noisy detail dumps

Weakness:

- summary quality depends on prompt quality
- summary timing matters
- bad summaries can become long-lived noise

## Memory Strategies in Agent Design

This section goes beyond the current implementation. It explains the main memory strategies you should know when learning agent systems.

### Strategy A: Sliding Window Memory

Definition:

- keep only the recent conversation turns

In this project:

- implemented now as short-term memory

Best for:

- immediate continuity
- local follow-ups
- keeping the current task coherent

Weakness:

- older useful context disappears

### Strategy B: Semantic Retrieval Memory

Definition:

- embed text into vectors and retrieve related content by similarity

In this project:

- implemented now with Qdrant

Best for:

- topic-based recall
- recurring user tasks
- meaning-based retrieval across different wording

Weakness:

- can surface weakly relevant memories
- often needs filtering and thresholds

### Strategy C: Summary or Strategic Memory

Definition:

- compress multiple events into a smaller set of durable notes

In this project:

- implemented now as long-term summary memory

Best for:

- user preferences
- recurring work patterns
- stable project goals

Weakness:

- depends on good summarization
- poor routing can create vague or unhelpful notes

### Strategy D: Episodic Memory

Definition:

- store a specific event, task, or interaction as an episode

In this project:

- not explicitly implemented yet

Closest current behavior:

- semantic memory stores resolved exchanges, which is partially episode-like

Best for:

- "what happened last time?"
- recalling a specific prior workflow

Weakness:

- grows quickly
- needs pruning and good retrieval

### Strategy E: Semantic Fact Memory

Definition:

- store general facts independent of one specific event

In this project:

- discussed conceptually, not separated as its own store yet

Examples:

- user prefers compact answers
- the current project is about learning memory management

Best for:

- stable preferences
- stable facts
- reusable agent knowledge

Weakness:

- facts can become outdated
- extracting true durable facts is not trivial

### Strategy F: Memory Routing

Definition:

- decide which memory system should receive a piece of information

In this project:

- only partially implemented through heuristics

Example routing questions:

- should this stay only in short-term history?
- should this become a semantic vector?
- should this become a strategic note?
- should this be ignored?

Why it matters:

- memory quality depends heavily on routing
- storing more is not the same as storing well

### Strategy G: Memory Consolidation

Definition:

- merge multiple smaller memories into one better long-term memory

In this project:

- not fully implemented yet

Example:

- several exchanges about revenue analysis could become:
  `User often analyzes order revenue trends by month and quarter.`

Why it matters:

- reduces duplication
- improves long-term signal quality

### Strategy H: Memory Maintenance

Definition:

- update, prune, merge, archive, or delete memories over time

In this project:

- not implemented yet

Why it matters:

- memory systems become noisy if they only grow
- stale or wrong memories can mislead the agent

## Strategy Comparison

Use this as the quick comparison table in your head.

- short-term memory
  Best for active conversation continuity.

- semantic vector memory
  Best for recalling similar prior exchanges by meaning.

- strategic summary memory
  Best for durable patterns and compressed long-term context.

- episodic memory
  Best for replaying a specific prior interaction or task.

- semantic fact memory
  Best for stable preferences and reusable facts.

- routing and consolidation
  Best for keeping the whole memory system clean over time.

## Current Memory Write Rules

This section describes the actual code behavior, not an idealized design.

### When Short-Term Memory Is Written

Every user and assistant turn in the current session is kept in the in-process `history` list.

This is automatic.

### When Semantic Memory Is Written

Semantic memory is written only if the exchange is considered high-value.

Current rule:

- user input must be long enough
- assistant answer must not look like a generic clarification failure

The current heuristic rejects answers containing phrases like:

- "could you please provide the following information"
- "please clarify"
- "what database"
- "what collection"

Why:

- those are not durable successful memories
- storing them would pollute later retrieval

Current limitation:

- this is still heuristic-based
- there is no true importance model yet
- there is no explicit routing policy yet

### When Strategic Memory Is Written

Strategic memory is not written every turn.

Current rule:

- only attempted every `SUMMARY_EVERY_N_TURNS`
- a recent conversation slice is summarized
- the generated summary is filtered
- only accepted summaries are saved

Current trigger:

- every 3 assistant turns

Important consequence:

- a user message like "save this in summary" does not automatically create a strategic note unless explicit support for that command is added

That is a current limitation of the project.

### Strategic Memory Filtering

Strategic summaries are filtered before being saved.

Current filters reject notes that are:

- empty
- `NONE`
- too short
- duplicates
- generic schema descriptions
- generic metadata descriptions

This logic is implemented in [memory_store.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/memory_store.py).

## Current Memory Read Rules

### Read Order Per Turn

For each user turn, the agent currently does this:

1. receives the user input
2. searches semantic memory using the current query
3. loads recent strategic notes from `memory/notes.json`
4. loads recent short-term history
5. builds a system prompt that includes:
   current DB overview, semantic memories, and strategic notes
6. sends that prompt and the tool definitions to the model
7. executes tools if requested
8. returns the final answer
9. updates memory

### Why DB Schema Is Not a Memory Responsibility

The database overview is not primarily handled through long-term memory.

Instead, it is gathered directly from MongoDB and injected into the prompt each turn.

This is the correct design here because:

- the database is the source of truth
- schema can change
- memory should not replace live database inspection

That is why schema-like content should usually not become strategic memory.

## Current Prompt Structure

Prompt assembly happens in [prompts.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/prompts.py).

The system prompt includes:

- base assistant instructions
- current database overview
- relevant semantic memories
- long-term strategic summaries

There is also a separate summarizer prompt used only for strategic memory generation.

This separation is useful because:

- prompts are easier to inspect
- prompts are easier to change
- prompt behavior is easier to test
- runtime logic stays cleaner

## Tool Use and Memory

This is a tool-using agent, not just a memory chatbot.

Memory and tools solve different problems:

- memory provides useful context
- tools fetch live source-of-truth data

The agent should not answer live MongoDB content questions purely from memory when tools are available.

Current Mongo tools:

- `list_collections`
- `describe_collection`
- `query_database`
- `aggregate_collection`
- `insert_document`

## What This Project Teaches Well

This repository is already good for learning:

- why one memory type is not enough
- why vector recall is different from strategic summary
- why tool-grounded agents should not rely on memory for live DB truth
- why memory quality depends on filtering and routing
- why durable memory and retrieval memory are different design problems

## What This Project Does Not Yet Teach Through Code

These topics matter, but they are mostly conceptual here unless you implement the next tasks:

- explicit memory routing
- explicit user-directed remembering and forgetting
- episodic versus semantic fact separation
- memory consolidation
- memory invalidation and correction
- evaluation of recall precision and recall failure

## Current Runtime Feedback

Each turn shows compact operational feedback:

- assistant answer
- tools used
- whether memory was stored
- token usage

The `memory-status` command shows:

- semantic vector count
- strategic note count
- recent strategic notes

## What Is Implemented Now

Implemented now:

- short-term memory
- semantic vector memory
- strategic summary memory
- prompt modularization
- token tracking
- compact per-turn status
- strategic memory filtering
- strategic memory deduplication
- MongoDB tool grounding

Not implemented yet:

- explicit `remember this` command
- explicit `save as summary` command
- explicit `forget this` command
- memory update or delete support
- importance scoring
- explicit memory routing policy
- episodic memory store
- memory evaluation benchmark

## Important Limitations

### Limitation 1: Memory Routing Is Heuristic

The project uses simple rules to decide what to store.

It does not yet make a deliberate routing decision like:

- store as short-term only
- store as semantic event
- store as strategic fact
- store nowhere

### Limitation 2: Strategic Memory Is Periodic, Not Intent-Driven

Strategic memory is currently tied to a turn counter.

A better design would also allow:

- explicit user-triggered summarization
- summarization based on importance
- consolidation after task completion

### Limitation 3: No Memory Maintenance Cycle

The project can store memories, but it cannot yet:

- update an outdated memory
- delete a wrong memory
- merge several related memories
- archive stale memories

### Limitation 4: No Separate Episodic Memory

Right now semantic memory stores a resolved exchange.

That is useful, but it does not explicitly separate:

- episodic memory
  a specific past event or interaction

- semantic fact memory
  a general fact or preference

Many larger agent systems make this distinction explicit.

## A Good Mental Model

Use this as the simplest mental model for the project:

- short-term memory answers:
  What are we talking about right now?

- semantic retrieval memory answers:
  What similar thing have we talked about before?

- strategic memory answers:
  What should remain true and useful over time?

- tool use answers:
  What is the live source-of-truth answer right now?

That separation is the core of memory management in this repository.

## Suggested Learning Path

If you want to keep learning memory techniques in a practical order, use this sequence:

1. Read the current code and understand exactly what each memory layer does.
2. Observe a live conversation using `memory-status`.
3. Add explicit user-driven memory commands.
4. Add routing rules between short-term, semantic, and strategic memory.
5. Add importance scoring.
6. Add consolidation from multiple semantic memories into one strategic note.
7. Add memory update and delete support.
8. Build test conversations to evaluate memory quality.

## Files To Read

- [chatbot.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/chatbot.py)
  Main agent loop, tool calling, memory updates, token reporting.

- [prompts.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/prompts.py)
  System prompt and summarizer prompt.

- [semantic_memory_qdrant.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/semantic_memory_qdrant.py)
  Embedding, Qdrant storage, and semantic retrieval.

- [memory_store.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/memory_store.py)
  Strategic note storage, filtering, deduplication, and loading.

- [summarizer.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/summarizer.py)
  Strategic summary generation.

- [mongo_tools.py](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/mongo_tools.py)
  MongoDB tool layer.

- [plan.md](/c:/Users/Lenovo/Desktop/Projects/New%20folder/aibuilderblocks/p5/plan.md)
  Goals, tasks, and next work items.

## How To Run

Set environment variables:

```powershell
$env:OPENAI_API_KEY="your_key"
$env:MONGO_URI="mongodb://localhost:27017"
$env:MONGO_DB_NAME="novatech"
$env:OPENAI_MODEL="gpt-4.1-mini"
```

Run tests:

```powershell
python -m unittest
```

Run the chatbot:

```powershell
python .\chatbot.py
```

Useful runtime command:

```text
memory-status
```

## Final Summary

The current project already teaches an important lesson:

- short-term memory keeps the conversation alive
- semantic memory recalls related prior exchanges
- strategic memory keeps compressed durable patterns
- tools remain the source of truth for live database facts

The next stage is not simply adding more memory.
The next stage is improving memory management.
