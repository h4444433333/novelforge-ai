# Update Agent Prompts Spec

## Why
The user reported that the generated content looks like instructions or an outline rather than an actual novel chapter. This is because the current prompts in `PlannerAgent` and `WriterAgent` are generic ("article about...") and do not enforce a narrative style or role-play as a novelist.

## What Changes
- **PlannerAgent**: Update system prompt to act as a "Web Novel Plot Architect". The outline should be a beat sheet for a specific chapter, not a general article outline.
- **WriterAgent**: Update system prompt to act as a "Best-selling Web Novelist". The output must be the actual story content, immersive and detailed, avoiding meta-commentary or instructional text.

## Impact
- **Affected Files**:
  - `src/agents/planner.py`
  - `src/agents/writer.py`

## ADDED Requirements

### Requirement: Narrative Style
The `WriterAgent` SHALL produce content that reads like a novel (dialogue, action, description), NOT like an essay or a summary.

### Requirement: Chapter-Specific Outlining
The `PlannerAgent` SHALL generate a beat sheet specific to the requested chapter number, rather than a whole book outline every time (unless it's the initial setup).

## Tasks

- [ ] Task 1: Update PlannerAgent Prompts
    - [ ] SubTask 1.1: Modify `src/agents/planner.py` to use a prompt that generates a specific chapter beat sheet (Scene, Characters, Conflict, Outcome).

- [ ] Task 2: Update WriterAgent Prompts
    - [ ] SubTask 2.1: Modify `src/agents/writer.py` to use a prompt that enforces "Show, Don't Tell" and immersive storytelling.
    - [ ] SubTask 2.2: Add negative constraints (e.g., "Do not include 'Introduction', 'Conclusion' headers", "Do not write 'In this chapter...'").
