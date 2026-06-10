# Spec: Complete Scheduler MVP Features

## 1. Goal
Implement missing features from `scheduler_mvp.md` to ensure full compliance with the requirements, specifically focusing on manual intervention APIs (Retry, Rollback, Recover) and data model alignment.

## 2. Changes

### 2.1 Data Models (`src/models.py`)
- Update `ChapterState` enum to include `PAUSED`.
- Update `Task` model to include:
  - `priority`: str (default "HIGH")
  - `max_attempts`: int (default 3)
  - `last_error`: Optional[str]
  - `artifacts`: Dict[str, Any] (to store intermediate outputs)

### 2.2 Scheduler Engine (`src/scheduler.py`)
- Implement `retry_chapter(chapter_id)`:
  - Finds task in `queue` (or adds if missing).
  - Resets `attempt` to 0.
  - Sets state to `last_valid_state` or `PENDING` if unknown.
  - If task was `FAILED`, move it back to active queue.
- Implement `rollback_chapter(chapter_id, target_state)`:
  - Verifies `target_state` is a valid past state (or just allows any valid state for MVP).
  - Updates `Chapter` and `Task` state.
  - Resets `attempt` and `last_error`.
  - Logs `STATE_ROLLBACK` event.
- Expose `recover()` method (public wrapper for `_recover_state`).

### 2.3 API Endpoints (`src/api.py`)
- `POST /scheduler/recover`: Calls `scheduler.recover()`.
- `POST /chapters/{id}/retry`: Calls `scheduler.retry_chapter(id)`.
- `POST /chapters/{id}/rollback`: Calls `scheduler.rollback_chapter(id, state)`.
- `GET /scheduler/state`: Enhance response to match MVP MD (include `version`, `last_heartbeat`).

## 3. Verification
- Verify all new endpoints appear in Swagger UI (if applicable) or can be called.
- Verify `Task` model serializes correctly.
