# Complete Implementation of Agent Spec

## Why
The user wants to verify if `agent.md` is fully implemented.
Current status:
- **Market Researcher**: Implemented (`src/agents/market_researcher.py`).
- **Planner (Showrunner)**: Implemented (`src/agents/planner.py`), but `agent.md` calls it "总策划 (Showrunner)" and "剧情架构 (Outliner)". Currently we have a single `PlannerAgent` that does outlining. We should probably split or enhance it. `agent.md` describes a "Showrunner Agent" (Section 3) and "Plot Architect Agent" (Section 4). We currently have `PlannerAgent` which acts as the Plot Architect. The "Showrunner" part (World Building, Character Design) is currently implicit or missing a dedicated agent.
- **Writer**: Implemented (`src/agents/writer.py`).
- **Fact Checker & Compliance (考据与合规)**: `ComplianceAgent` is implemented (`src/agents/compliance.py`), but `FactCheckerAgent` (Section 6.2) using Wikipedia API is **MISSING**.
- **Critic (评论员)**: Implemented (`src/agents/critic.py`).
- **Final Review**: Implemented (`src/agents/final_review.py`).

Missing/Gap:
1.  **Showrunner Agent**: Specifically for "World Building" and "Character Design" at the novel start. Currently `MarketResearcher` runs, but who creates the `characters.json` and `world_setting.json`? We need a `ShowrunnerAgent` to take the market report and generate these.
2.  **Fact Checker Agent**: Needs to be implemented with Wikipedia API (or simulated/mocked if API key is an issue, but spec says "Wikipedia API (Free)").
3.  **Outliner vs Planner**: Our `PlannerAgent` generates the "Beat Sheet", which matches the "Plot Architect" role. We can rename or keep as is, but we need the "Showrunner" to feed it.

## What Changes
- **New Agent**: `ShowrunnerAgent` (`src/agents/showrunner.py`).
    - Input: Market Report, User Requirements.
    - Output: `CharacterCard` list, `WorldSetting`.
    - Integration: Run after `MarketResearcher` in `add_novel`.
- **New Agent**: `FactCheckerAgent` (`src/agents/fact_checker.py`).
    - Input: Draft Content.
    - Output: Fact Check Report.
    - Integration: Run before `ComplianceAgent` in `LOGIC_VERIFYING` or parallel.
- **Scheduler**: Update `add_novel` to run `Showrunner` after `MarketResearcher`. Update `process_task` to run `FactChecker`.

## Impact
- **Completeness**: Aligns with `agent.md`.
- **Initialization**: Novels will start with rich characters/world instead of empty JSONs.
- **Quality**: Content will be fact-checked.

## Tasks

- [ ] Task 1: Implement Showrunner Agent
    - [ ] SubTask 1.1: Create `src/agents/showrunner.py`.
    - [ ] SubTask 1.2: Implement `generate_world_setting` and `generate_characters`.
    - [ ] SubTask 1.3: Integrate into `SchedulerEngine.add_novel`.

- [ ] Task 2: Implement Fact Checker Agent
    - [ ] SubTask 2.1: Create `src/agents/fact_checker.py`.
    - [ ] SubTask 2.2: Integrate Wikipedia API (simple requests).
    - [ ] SubTask 2.3: Integrate into `SchedulerEngine.process_task` (state: `FACT_CHECKING` or part of `LOGIC_VERIFYING`). `agent.md` has `FACT_CHECKING` state. We should probably add it or merge into `LOGIC_VERIFYING`. The user's `scheduler_mvp.md` didn't have it, but `agent.md` does. I will add it as a step inside `LOGIC_VERIFYING` to avoid changing the enum again if possible, or just chain it. Actually `agent.md` 8.1 shows `FACT_CHECKING` as a state. Let's add the state to `ChapterState` model if we want strict alignment, or just run it in the workflow. I'll add it to the workflow sequence in `LOGIC_VERIFYING` for now to minimize state explosion, or better yet, add `FACT_CHECKING` to enum to be 100% compliant. Let's add the state.

