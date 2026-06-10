# Spec: Visualize Agent Outputs & Fix Build

## 1. Goal
1. Fix `Module not found` error for `Tabs`.
2. Visualize intermediate agent outputs (Market Research, World Setting) in the UI.
3. Verify data flow between agents.

## 2. Fix Build Error
- **Root Cause**: `Tabs` component is missing from `frontend/components/ui`.
- **Action**: Create `frontend/components/ui/tabs.tsx` using `radix-ui` (or standard HTML/CSS if radix not installed, but `package.json` has `@radix-ui/react-slot`). Wait, I should check if `radix-ui/react-tabs` is installed. It's NOT in `package.json`.
- **Install**: `npm install @radix-ui/react-tabs`

## 3. Visualize Agent Outputs
- **Backend**:
  - Add `GET /novels/{id}/artifacts` endpoint.
  - Returns `market_report.json`, `world_setting.json`, `characters.json` content.
- **Frontend**:
  - Add "Artifacts" (设定集) tab to `NovelDetailPage`.
  - Render Markdown/JSON content for:
    - Market Research Report
    - World Setting
    - Character Bios

## 4. Verify Data Flow
- `SchedulerEngine.add_novel` calls `MarketResearcher`.
- `MarketResearcher` output saved to `market_report.json`.
- `Showrunner` reads `market_report.json` to generate World/Chars.
- This flow is already in `src/scheduler.py:253-273`.
- I will verify by checking if the files exist in `projects/{id}/01_knowledge_base`.

## 5. Plan
1. Fix Frontend Build (Install Tabs).
2. Create `tabs.tsx`.
3. Implement `GET /novels/{id}/artifacts`.
4. Create `ArtifactsViewer` component.
5. Add to Novel Page.
