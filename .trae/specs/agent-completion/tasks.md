# Tasks

- [ ] Task 1: Implement Showrunner Agent
    - [ ] SubTask 1.1: Create `src/agents/showrunner.py` to generate `WorldSetting` and `CharacterCard`s based on Market Report.
    - [ ] SubTask 1.2: Update `SchedulerEngine.add_novel` to invoke `ShowrunnerAgent` and save results to `KnowledgeBase`.

- [ ] Task 2: Implement Fact Checker Agent
    - [ ] SubTask 2.1: Create `src/agents/fact_checker.py` using Wikipedia API (via `requests`).
    - [ ] SubTask 2.2: Update `SchedulerEngine` to include a `FACT_CHECKING` phase (or integrate into `LOGIC_VERIFYING`). Let's integrate into `LOGIC_VERIFYING` to keep the state machine simple but fulfill the functional requirement.

- [ ] Task 3: State Machine Alignment
    - [ ] SubTask 3.1: Ensure `SchedulerEngine` workflow calls `FactChecker` -> `LogicGuard` -> `Compliance`.
