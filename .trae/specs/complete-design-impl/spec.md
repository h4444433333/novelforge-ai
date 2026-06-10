# Complete Implementation of Design Spec

## Why
The user correctly identified that while the *structure* exists, the *depth* of implementation (especially RAG, Logic Reasoning, and Narrative Stack management) is shallow compared to `design.md`.
Specific missing/shallow areas:
1.  **RAG**: Currently uses naive string matching. Design calls for semantic retrieval. We can use DashScope Embeddings (since we already use DashScope) to implement vector search without heavy local ML dependencies.
2.  **Narrative Stack**: The `ContextManager` has the data structure but the Scheduler never *pushes* snapshots onto it.
3.  **Logic Guard**: Only checks "Life Status". Missing "Location Continuity" and "Item Ownership".
4.  **Project Management**: Design mentions Gantt charts and progress tracking. We need a `ProjectManager` component to calculate these metrics.

## What Changes

### 1. RAG Upgrade (Semantic Search)
- **File**: `src/core/knowledge_base.py`
- **Change**: Implement `embed_text` using `DashScopeLLM` (or direct API call if LLM class doesn't support it, but better to extend `DashScopeLLM`).
- **Change**: Store embeddings in `characters.json` / `world_setting.json` (or separate `.npy` if needed, but JSON list of floats is fine for MVP scale).
- **Change**: `search()` method calculates cosine similarity.

### 2. Narrative Stack Integration
- **File**: `src/scheduler.py`
- **Change**: In `process_task` (COMPLETED state), call `context_manager.push_snapshot()`.
- **Change**: Populate snapshot with current chapter summary and character states from KG.

### 3. Logic Guard Expansion
- **File**: `src/core/logic_guard.py`
- **Change**: Add `check_location_continuity(content, entity_id)`: Check if entity moved from A to B without explanation.
- **Change**: Add `check_item_ownership(content, entity_id)`: Check if entity uses item they don't own.

### 4. Project Manager
- **File**: `src/core/project_manager.py`
- **Change**: Create class to analyze `scheduler.events.jsonl` and `chapters.json` to generate Gantt data (start/end times).
- **File**: `src/api.py`
- **Change**: Add endpoint `GET /novels/{id}/progress` to return Gantt data.

## Impact
- **RAG**: Retrieval quality improves significantly (semantic vs keyword).
- **Logic**: More logical errors caught (teleportation, item hacking).
- **History**: Full narrative history preserved in stack.
- **UI**: Frontend can eventually show Gantt charts (backend support added).

## Tasks

- [ ] Task 1: RAG & Embedding Implementation
    - [ ] SubTask 1.1: Update `src/llm.py` to support `get_embeddings`.
    - [ ] SubTask 1.2: Update `src/core/knowledge_base.py` to use embeddings for search.

- [ ] Task 2: Narrative Stack Integration
    - [ ] SubTask 2.1: Update `SchedulerEngine` to push snapshots on chapter completion.

- [ ] Task 3: Logic Guard Rules
    - [ ] SubTask 3.1: Implement `check_location_continuity` in `LogicGuard`.
    - [ ] SubTask 3.2: Implement `check_item_ownership` in `LogicGuard`.

- [ ] Task 4: Project Manager & API
    - [ ] SubTask 4.1: Create `src/core/project_manager.py`.
    - [ ] SubTask 4.2: Add `/novels/{id}/progress` endpoint in `src/api.py`.
