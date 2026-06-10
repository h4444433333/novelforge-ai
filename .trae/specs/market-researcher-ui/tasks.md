# Tasks

- [ ] Task 1: Web UI Status Update
    - [ ] SubTask 1.1: Update `frontend/components/features/StatusBadge.tsx` to handle new `ChapterState` values.

- [ ] Task 2: Market Researcher Implementation
    - [ ] SubTask 2.1: Create `src/agents/market_researcher.py`.
    - [ ] SubTask 2.2: Add `generate_market_report(genre)` method.
    - [ ] SubTask 2.3: Integrate into `SchedulerEngine`: Run on novel creation (or first run) and save to `ContextManager` or `KnowledgeBase`.
    - [ ] SubTask 2.4: Update `PlannerAgent` to consume the market report.
