# Spec: Knowledge Graph Visualization

## 1. Goal
Implement a real-time visualization of the novel's entity relationships (Characters, Locations, Events) on the novel details page, as requested by the user.

## 2. Backend Changes (`src/api.py`)
- Add `GET /novels/{id}/graph` endpoint.
- Logic:
  - Load `KnowledgeGraph` for the novel.
  - Convert `kg.entities` to Nodes.
  - Convert `kg.relations` to Links.
  - Return JSON: `{ nodes: [...], links: [...] }`.

## 3. Frontend Changes
- **Install Dependency**: `react-force-graph-2d` (for interactive graph).
- **New Component**: `components/features/KnowledgeGraphViewer.tsx`.
  - Fetches data from `/novels/{id}/graph`.
  - Renders force-directed graph.
  - Auto-refresh every 10s.
- **Update Page**: `app/novels/[id]/page.tsx`.
  - Add `KnowledgeGraphViewer` tab or section.

## 4. Fix Chapter Retry UI
- **Update Page**: `app/chapters/[id]/page.tsx`.
  - If state is `FAILED`, show "Retry" button.
  - On click, call `POST /chapters/{id}/retry`.

## 5. Verification
- Verify graph renders with sample data.
- Verify retry button appears for failed chapters.
