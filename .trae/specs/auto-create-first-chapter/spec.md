# Auto-create First Chapter Spec

## Why
The user is confused about whether they need to manually create chapters. While subsequent chapters are auto-generated, the *first* chapter currently requires a manual click. This breaks the "fully automated" expectation. The user should just create a novel and it should start writing immediately.

## What Changes
- **Backend (`src/api.py`)**: Modify `create_novel` endpoint to automatically create the first chapter (Chapter 1) and add it to the scheduler immediately after creating the novel.
- **Frontend**: Remove the "Create First Chapter" empty state button or keep it as a fallback, but the primary flow should be automatic.

## Impact
- **User Experience**: Seamless start. User creates novel -> system immediately starts writing Chapter 1 -> system auto-writes Chapter 2, etc.

## Tasks

- [ ] Task 1: Backend Update
    - [ ] SubTask 1.1: Update `create_novel` in `src/api.py` to instantiate `Chapter(title="第 1 章", ...)` and add it to scheduler.

- [ ] Task 2: Frontend Update
    - [ ] SubTask 2.1: The frontend `CreateNovelPage` already redirects to the detail page. If the backend creates the chapter, the detail page will show it immediately. No major frontend change needed, just verification.
