# Align Project Structure with Spec

## Why
The user wants to ensure the implementation matches `project_structure.md`.
Current state:
- `data/` is a flat structure with mixed files (`chapters.json`, `novels.json`, `scheduler_state.json`) and some subdirs (`checkpoints`, `events`).
- `project_structure.md` specifies a strict hierarchy: `global_configs`, `logs`, `templates`, and `projects/novel_id/{00_config, 01_knowledge_base, 02_runtime_state, 03_workflow, 04_dist}`.
- Currently, all novel data is mixed in `data/`. There is no per-project isolation in the file system as described in the spec (though code logic tries to isolate via IDs).

## What Changes
- **Directory Migration**:
    - Create `global_configs/`, `logs/`, `templates/`, `projects/`.
    - Move `data/novels.json` -> `projects/` (but actually spec says each novel has its own dir, so `novels.json` might be a global index or we just scan dirs). The spec implies a root `projects/` folder.
    - We need to refactor `JsonStore` and `SchedulerEngine` to respect the `projects/novel_id/...` structure.
- **Code Refactoring**:
    - Update `SchedulerEngine` to load/save novel data from `projects/{novel_id}/...` instead of monolithic `chapters.json`.
    - Update `ContextManager`, `KnowledgeBase`, `KnowledgeGraph` to point to the correct subdirectories in `projects/{novel_id}/`.

## Impact
- **Data Migration**: Existing data in `data/` will be effectively "lost" unless migrated. For MVP dev environment, we can just start fresh or write a migration script. I will assume "start fresh" or "auto-create structure for new novels" is acceptable, but ideally we should migrate.
- **Path Logic**: All file I/O paths in `src/core/*.py` need updates.

## Tasks

- [ ] Task 1: Create Directory Structure
    - [ ] SubTask 1.1: Create `projects/`, `global_configs/`, `logs/`.

- [ ] Task 2: Refactor Storage Logic
    - [ ] SubTask 2.1: Update `ContextManager` paths to `projects/{novel_id}/02_runtime_state/`.
    - [ ] SubTask 2.2: Update `KnowledgeBase` paths to `projects/{novel_id}/01_knowledge_base/`.
    - [ ] SubTask 2.3: Update `KnowledgeGraph` paths to `projects/{novel_id}/01_knowledge_base/graph_store/`.
    - [ ] SubTask 2.4: Update `SchedulerEngine` to store workflow outputs in `projects/{novel_id}/03_workflow/`.

- [ ] Task 3: Update Global Configs
    - [ ] SubTask 3.1: Move `data/scheduler_state.json` to `projects/.system/` or keep in root `runtime/` as per spec (spec says `logs/` but state is runtime). Spec doesn't explicitly say where *global* scheduler state lives, but `runtime/` in `scheduler_mvp.md` was mentioned. `project_structure.md` focuses on project-level. I will use `runtime/` for global scheduler state to be clean.

