# Implement Core System per Design Spec

## Why
The user wants to fully implement the architecture described in `design.md`, specifically the Context Manager, RAG Knowledge Base, Knowledge Graph, and Logic Consistency Guard. The current implementation is too simple and lacks long-term memory and structured consistency checks.

## What Changes
- **Directory Structure**: Create `src/core` to house the new modules.
- **Context Manager (`src/core/context_manager.py`)**: Manage Narrative Stack and Todo List. Ensure data isolation per novel.
- **Knowledge Base (`src/core/knowledge_base.py`)**: Implement RAG interface. For now, use a simple local vector store (like FAISS or Chroma) or even just JSON-based keyword retrieval if dependencies are constrained, but the user asked for "full implementation", so we should aim for a proper interface. *Correction*: Design doc mentions "RAG Vector Store". We'll start with a file-based RAG to avoid heavy infrastructure dependencies unless user has them.
- **Knowledge Graph (`src/core/knowledge_graph.py`)**: Implement a graph structure (nodes/edges) for entities. Design doc mentions Neo4j, but for a local MVP, a NetworkX or simple adjacency list in JSON is safer to avoid requiring a Neo4j server.
- **Logic Guard (`src/core/logic_guard.py`)**: Implement rule-based checks (Life Status, Location Continuity).
- **Scheduler Integration**: Update `SchedulerEngine` to use these new core components instead of the simple logic.

## Data Isolation Strategy
- **Novel Data**: Stored in `data/novels/{novel_id}/`.
- **Global Data**: Stored in `data/global/` (if any, e.g., system prompts).
- **Isolation**: Each `ContextManager` and `KnowledgeBase` instance is initialized *per novel*.

## Tasks

- [ ] Task 1: Context Manager Implementation
    - [ ] SubTask 1.1: Create `src/core/context_manager.py`. Implement `NarrativeStack` and `TodoList`.
    - [ ] SubTask 1.2: Integrate into Scheduler: Load/Save context per novel.

- [ ] Task 2: Knowledge Base (RAG) Implementation
    - [ ] SubTask 2.1: Create `src/core/knowledge_base.py`. Implement `CharacterCard` and `WorldSetting` management.
    - [ ] SubTask 2.2: Implement simple retrieval (keyword/vector).

- [ ] Task 3: Knowledge Graph Implementation
    - [ ] SubTask 3.1: Create `src/core/knowledge_graph.py`. Define Entity/Relation models.
    - [ ] SubTask 3.2: Implement graph updates (triplet extraction simulation or placeholder).

- [ ] Task 4: Logic Guard Implementation
    - [ ] SubTask 4.1: Create `src/core/logic_guard.py`. Implement `check_consistency` method.
    - [ ] SubTask 4.2: Add rules: Life Status, Location Continuity.

- [ ] Task 5: Scheduler Integration
    - [ ] SubTask 5.1: Update `SchedulerEngine` to orchestrate these components.
