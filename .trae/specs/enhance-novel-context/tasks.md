# Tasks

- [ ] Task 1: Context Enhancement in Scheduler
    - [ ] SubTask 1.1: Modify `process_task` in `src/scheduler.py` to retrieve `Novel` metadata.
    - [ ] SubTask 1.2: Retrieve the *previous chapter's* outline or summary to pass to the current chapter's generation context.

- [ ] Task 2: Agent Prompt Updates
    - [ ] SubTask 2.1: Update `PlannerAgent` to accept `novel_context` and `prev_chapter_context`.
    - [ ] SubTask 2.2: Update `WriterAgent` to accept `novel_context` and `prev_chapter_context`.
    - [ ] SubTask 2.3: Update `CriticAgent` to output Chinese feedback.

- [ ] Task 3: Word Count Enforcement
    - [ ] SubTask 3.1: Strengthen the word count instruction in `WriterAgent`.
