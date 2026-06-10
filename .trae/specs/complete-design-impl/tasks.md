# Tasks

- [ ] Task 1: RAG & Embedding Implementation
    - [ ] SubTask 1.1: Update `src/llm.py` to add `get_embeddings(text)` method using DashScope API.
    - [ ] SubTask 1.2: Update `src/core/knowledge_base.py` to generate and store embeddings for character/world info, and implement cosine similarity search.

- [ ] Task 2: Narrative Stack Integration
    - [ ] SubTask 2.1: In `src/scheduler.py`, update `process_task` to call `context_manager.push_snapshot()` when a chapter enters `COMPLETED` state, capturing current KG state.

- [ ] Task 3: Logic Guard Rules
    - [ ] SubTask 3.1: Update `src/core/logic_guard.py` to include `check_location_continuity` (detect unexplained teleports).
    - [ ] SubTask 3.2: Update `src/core/logic_guard.py` to include `check_item_ownership` (detect usage of unowned items).

- [ ] Task 4: Project Manager & API
    - [ ] SubTask 4.1: Create `src/core/project_manager.py` to calculate Gantt data from chapters and events.
    - [ ] SubTask 4.2: Update `src/api.py` to expose `GET /novels/{id}/progress`.
