# Add Delete Novel Functionality Spec

## Why
The user requested the ability to delete novels from the dashboard. This is a basic CRUD operation missing from the current implementation.

## What Changes
- **Backend**: Add `DELETE /novels/{id}` endpoint to `src/api.py`.
- **Scheduler**: Add `delete_novel(novel_id)` method to `src/scheduler.py` to remove novel and its chapters from memory and storage.
- **Frontend**: Add a "Delete" button to the novel card in `frontend/app/page.tsx` and implement the delete logic.

## Impact
- **Affected Files**:
  - `src/api.py`
  - `src/scheduler.py`
  - `frontend/app/page.tsx`

## ADDED Requirements

### Requirement: Delete Novel
The system SHALL allow users to delete a novel.
- Deleting a novel MUST remove it from the novel list.
- Deleting a novel SHOULD remove its associated chapters (cleanup).

## Tasks

- [ ] Task 1: Backend Delete Implementation
    - [ ] SubTask 1.1: Implement `delete_novel` in `SchedulerEngine` to remove novel and chapters.
    - [ ] SubTask 1.2: Add `DELETE /novels/{id}` endpoint in `src/api.py`.

- [ ] Task 2: Frontend Delete Integration
    - [ ] SubTask 2.1: Update `frontend/app/page.tsx` to include a delete button (with confirmation) on novel cards.
    - [ ] SubTask 2.2: Implement the API call to delete the novel and refresh the list.
