# Tasks

- [ ] Task 1: Scheduler Core Upgrade
    - [ ] SubTask 1.1: Implement `EventLogger` in `src/storage.py` and integrate into `SchedulerEngine`.
    - [ ] SubTask 1.2: Implement `recover_state` method in `SchedulerEngine` to handle interrupted tasks on startup.
    - [ ] SubTask 1.3: Implement dynamic word count logic in `_calculate_story_size` (Weighted strategy).

- [ ] Task 2: Implement Missing Agents
    - [ ] SubTask 2.1: Create `src/agents/graph_updater.py` (GraphUpdaterAgent) to extract triples from content.
    - [ ] SubTask 2.2: Create `src/agents/compliance.py` (ComplianceAgent) for safety checks.
    - [ ] SubTask 2.3: Create `src/agents/final_review.py` (FinalReviewAgent) for polishing and summary generation.

- [ ] Task 3: Integrate Full Pipeline
    - [ ] SubTask 3.1: Update `SchedulerEngine.process_task` to chain: Drafting -> GraphUpdate -> LogicCheck -> Compliance -> FinalReview.
