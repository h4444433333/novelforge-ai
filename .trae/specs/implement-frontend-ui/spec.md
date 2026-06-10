# Frontend UI Spec

## Why
The backend API is running but the user lacks a visual interface to interact with the multi-agent system. The user needs a dashboard to create novels, manage progress, view generated content, and control the scheduler.

## What Changes
- **Frontend Directory**: Create a new directory `frontend/` within the project root.
- **Tech Stack**: Next.js (App Router), React, Tailwind CSS, shadcn/ui (if possible, or just Tailwind).
- **Features**:
  - **Dashboard**: Overview of novels and system status.
  - **Novel Creation**: Form to input title, genre, and prompt.
  - **Novel Details**: List of chapters with their states (PENDING, DRAFTING, COMPLETED).
  - **Chapter Viewer**: Read the content and feedback of a specific chapter.
  - **Scheduler Control**: Start/Stop/Status buttons for the background scheduler.

## Impact
- **New Code**: A complete frontend application structure.
- **Integration**: Frontend will consume the API running on `http://localhost:8000`.
- **User Experience**: Transition from API/CLI usage to a graphical interface.

## ADDED Requirements

### Requirement: Novel Management
The UI SHALL allow users to:
- List all novels.
- Create a new novel with title, genre, and initial prompt.
- View details of a specific novel.

### Requirement: Chapter Management
The UI SHALL allow users to:
- View the list of chapters for a novel.
- See the status of each chapter (PENDING, OUTLINING, DRAFTING, etc.).
- Read the content of a chapter.

### Requirement: Scheduler Control
The UI SHALL allow users to:
- Start and Stop the scheduler.
- View the current status of the scheduler.
