# Enhance Novel Context and Feedback Spec

## Why
The user reported several issues:
1.  **Network Visualization**: They want to visualize the "code graph" mentioned in the code (likely referring to the agent workflow or story structure). For now, I will interpret this as needing better logging or a simple visual representation of the flow, but since they asked for "code graph visualization" specifically, I might need to clarify or provide a simple mermaid diagram in the UI or just better logging. *Correction*: User said "code graph network to be visualizable to troubleshoot". This might be complex. Let's focus on the content issues first.
2.  **Critic Feedback Language**: Critic feedback is in English, but the user wants Chinese.
3.  **Content Relevance**: The "Cyberpunk Cultivation" theme is not being reflected correctly (content is "wrong"). This is likely because the `PlannerAgent` and `WriterAgent` are not receiving the *Novel Genre/Title* context, only the *Chapter Title*.
4.  **Word Count**: Chapters are too short. The `_calculate_story_size` returns 2000, but the actual output might be less because the prompt doesn't enforce it strongly enough or the model cuts off.
5.  **Coherence**: Chapters are not connected. The `WriterAgent` has no knowledge of previous chapters.

## What Changes
- **Context Propagation**:
  - Update `SchedulerEngine.process_task` to fetch the `Novel` object and pass `novel.title`, `novel.genre`, and `novel.prompt` (if available) to all agents.
  - Pass *Previous Chapter Summary* (or full content of last chapter) to `PlannerAgent` and `WriterAgent` to ensure continuity.
- **Critic Agent**: Update prompt to output feedback in Chinese.
- **Writer Agent**: Update prompt to enforce word count and use the novel context (Genre/Style).
- **Planner Agent**: Update prompt to use the novel context and previous chapter context.

## Impact
- **Affected Files**:
  - `src/scheduler.py`
  - `src/agents/planner.py`
  - `src/agents/writer.py`
  - `src/agents/critic.py`

## Tasks

- [ ] Task 1: Context Enhancement in Scheduler
    - [ ] SubTask 1.1: Modify `process_task` in `src/scheduler.py` to retrieve `Novel` metadata.
    - [ ] SubTask 1.2: Retrieve the *previous chapter's* outline or summary to pass to the current chapter's generation context.

- [ ] Task 2: Agent Prompt Updates
    - [ ] SubTask 2.1: Update `PlannerAgent` to accept `novel_context` and `prev_chapter_context`.
    - [ ] SubTask 2.2: Update `WriterAgent` to accept `novel_context` and `prev_chapter_context`.
    - [ ] SubTask 2.3: Update `CriticAgent` to output Chinese feedback.

- [ ] Task 3: Word Count Enforcement
    - [ ] SubTask 3.1: Strengthen the word count instruction in `WriterAgent`.
