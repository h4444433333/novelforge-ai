# Update Web UI and Add Market Researcher Spec

## Why
1.  **Web UI Status**: The backend now supports advanced states like `LOGIC_VERIFYING`, `COMPLIANCE_REVIEWING`, `REVIEWING`, but the frontend `StatusBadge` likely doesn't have mappings for them, so they might show up as gray "Unknown" or raw strings.
2.  **Market Researcher**: The user asked about the "Market Researcher" functionality. This agent is mentioned in `design.md` (implied as trend analysis or similar) but currently missing. Its role is to analyze current trends (simulated or real web search if available) to guide the `PlannerAgent` on what's popular.

## What Changes
- **Frontend (`frontend/components/features/StatusBadge.tsx`)**: Add mappings for new states with appropriate colors/labels.
- **Backend (`src/agents/market_researcher.py`)**: Create a new `MarketResearcherAgent`.
    - **Function**: Generate a "Market Trend Report" based on the novel's genre. Since we don't have real-time web search in the code yet (unless we use the `WebSearch` tool via LLM or simulate it), we will make it generate *simulated* but realistic trends based on the genre using its internal LLM knowledge.
    - **Integration**: The `SchedulerEngine` should call this agent *once* when a novel is created (or manually triggered) and store the report in `KnowledgeBase` or `ContextManager`. The `PlannerAgent` should then read this report.

## Impact
- **UI**: Users see "逻辑校验中", "合规审查中", "终审润色中".
- **Content**: Novel outlines will be more aligned with "market trends" (e.g., "Cyberpunk + Cultivation is hot").

## Tasks

- [ ] Task 1: Web UI Status Update
    - [ ] SubTask 1.1: Update `frontend/components/features/StatusBadge.tsx` to handle new `ChapterState` values.

- [ ] Task 2: Market Researcher Implementation
    - [ ] SubTask 2.1: Create `src/agents/market_researcher.py`.
    - [ ] SubTask 2.2: Add `generate_market_report(genre)` method.
    - [ ] SubTask 2.3: Integrate into `SchedulerEngine`: Run on novel creation (or first run) and save to `ContextManager` or `KnowledgeBase`.
    - [ ] SubTask 2.4: Update `PlannerAgent` to consume the market report.

