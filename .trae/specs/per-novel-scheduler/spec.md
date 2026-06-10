# Per-Novel Scheduler Control Spec

## Why
The user pointed out a logical flaw: currently, there is only one global scheduler switch. Stopping it stops ALL novels from being written. It is more reasonable to have a start/stop control for *each* novel independently, so one novel can be paused while another continues.

## What Changes
- **Backend (`src/models.py`)**: Add a `status` field to the `Novel` model (already exists but need to ensure it's used for scheduling logic). Let's use `is_paused` (boolean) for clarity, or reuse `status` ("ongoing", "paused", "completed").
- **Backend (`src/scheduler.py`)**: Modify the `run` loop. Instead of just checking `self.state.running` (global), it should ALSO check if the `novel` associated with a task is NOT paused.
- **Backend (`src/api.py`)**: Add endpoints to pause/resume specific novels. `POST /novels/{id}/pause`, `POST /novels/{id}/resume`.
- **Frontend (`frontend/app/novels/[id]/page.tsx`)**: Add a Play/Pause button *per novel* in the novel detail page.
- **Frontend (`frontend/components/features/SchedulerStatus.tsx`)**: This global status might become less relevant or should just indicate if the *worker thread* is alive. We can keep it as a "System Power" switch but emphasize the per-novel controls.

## Impact
- **Granular Control**: Users can manage multiple novels in parallel with different states.

## Tasks

- [ ] Task 1: Backend Logic Update
    - [ ] SubTask 1.1: Update `SchedulerEngine.run` in `src/scheduler.py` to filter tasks based on novel status.
    - [ ] SubTask 1.2: Add `pause_novel` and `resume_novel` methods to `SchedulerEngine`.
    - [ ] SubTask 1.3: Add API endpoints in `src/api.py`.

- [ ] Task 2: Frontend Integration
    - [ ] SubTask 2.1: Add "Resume/Pause" button to `frontend/app/novels/[id]/page.tsx`.
    - [ ] SubTask 2.2: Update the UI to reflect the novel's specific running state.
