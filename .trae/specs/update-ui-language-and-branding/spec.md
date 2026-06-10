# Update UI Language and Branding Spec

## Why
The user reported that the current UI is in English and they want it in Chinese. They also want to rename the application from "91Writing" to a custom name (e.g., "墨心写作" or "灵感工坊", I'll use "智笔写作" as a placeholder or ask user, but since user said "改个自己名字", I will pick a generic Chinese name "智笔小说工厂" for now and let them know). Additionally, there was an error when creating a novel, which needs debugging.

## What Changes
- **Localization**: Translate all UI text from English to Chinese.
- **Branding**: Change the app name in the layout and metadata from "91Writing" to "智笔小说工厂".
- **Bug Fix**: Debug the novel creation error (likely CORS or payload issue).

## Impact
- **Affected Files**:
  - `frontend/components/Layout.tsx` (App name)
  - `frontend/app/page.tsx` (Dashboard text)
  - `frontend/app/novels/create/page.tsx` (Form text)
  - `frontend/app/novels/[id]/page.tsx` (Detail text)
  - `frontend/app/chapters/[id]/page.tsx` (Chapter text)
  - `frontend/components/features/SchedulerStatus.tsx` (Status text)
  - `frontend/app/layout.tsx` (Metadata title)
  - `src/main.py` (CORS settings if needed)

## ADDED Requirements

### Requirement: Chinese UI
The system SHALL display all user-facing text in Chinese.

### Requirement: Branding Update
The system SHALL use the name "智笔小说工厂" (Smart Pen Novel Factory) instead of "91Writing".

### Requirement: Error Fix
The novel creation flow SHALL work without errors.

## Tasks

- [ ] Task 1: Localization & Branding
    - [ ] SubTask 1.1: Update Layout and Metadata with new Chinese name.
    - [ ] SubTask 1.2: Translate Dashboard page.
    - [ ] SubTask 1.3: Translate Create Novel page.
    - [ ] SubTask 1.4: Translate Novel Detail and Chapter Detail pages.
    - [ ] SubTask 1.5: Translate Scheduler Status component.

- [ ] Task 2: Debugging Novel Creation
    - [ ] SubTask 2.1: Check backend CORS settings in `src/main.py` and ensure frontend URL is allowed.
    - [ ] SubTask 2.2: Verify payload structure in `frontend/app/novels/create/page.tsx` matches API expectation.
    - [ ] SubTask 2.3: Add better error logging in frontend api client.
