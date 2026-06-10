# Tasks

- [ ] Task 1: Create Directory Structure
    - [ ] SubTask 1.1: Create base directories (`projects`, `global_configs`, `logs`, `runtime`) and update `SchedulerEngine` to use them.

- [ ] Task 2: Refactor Storage Logic
    - [ ] SubTask 2.1: Update `ContextManager` to use `projects/{novel_id}/02_runtime_state/`.
    - [ ] SubTask 2.2: Update `KnowledgeBase` to use `projects/{novel_id}/01_knowledge_base/`.
    - [ ] SubTask 2.3: Update `KnowledgeGraph` to use `projects/{novel_id}/01_knowledge_base/graph_store/`.
    - [ ] SubTask 2.4: Update `SchedulerEngine` to save artifacts in `projects/{novel_id}/03_workflow/`.

- [ ] Task 3: Migration & Cleanup
    - [ ] SubTask 3.1: Create a helper to migrate existing `data/` content to new structure (optional but good for consistency). Or just ensure new novels use new structure.
