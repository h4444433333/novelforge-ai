# Spec: Safeguard Database and Test Environment

## 1. Goal
Prevent test runs from overwriting production database files by separating environments and implementing automatic backups.

## 2. Changes

### 2.1 Configuration (`src/config.py`)
- Add `WRITING_ENV` (default "prod") to `Settings`.
- Add `RUNTIME_DIR` computed property:
  - if `WRITING_ENV == "test"`, return `Path("runtime_test")`
  - else return `Path("runtime")`

### 2.2 Scheduler Engine (`src/scheduler.py`)
- Update `__init__` to use `settings.RUNTIME_DIR` instead of hardcoded `runtime/`.
- Ensure all paths (`chapters.json`, `novels.json`, `events/`, `checkpoints/`) are relative to `RUNTIME_DIR`.

### 2.3 Storage (`src/storage.py`)
- Modify `JsonStore.save` to:
  - Check if file exists.
  - If exists, copy to `{path}.bak`.
  - Then write new content.
- This provides a simple rollback mechanism for accidental overwrites.

### 2.4 Cleanup
- Reset `runtime/chapters.json` to empty list to remove test data.

## 3. Verification
- Verify `runtime/chapters.json` is clean.
- Verify `WRITING_ENV` defaults to "prod".
