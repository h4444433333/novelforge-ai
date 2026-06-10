# Add Tooltips Spec

## Why
The user requested tooltips for every button to explain their function, improving usability and clarity.

## What Changes
- **Component**: Create a reusable `Tooltip` component using Radix UI (or simple CSS if avoiding heavy deps, but Radix is standard in shadcn). Since we already have `class-variance-authority`, we can add `@radix-ui/react-tooltip`.
- **Integration**: Wrap buttons in `frontend/app/page.tsx`, `frontend/app/novels/[id]/page.tsx`, `frontend/app/chapters/[id]/page.tsx`, and `frontend/components/features/SchedulerStatus.tsx` with tooltips.

## Impact
- **User Experience**: Users will see helper text when hovering over buttons like "Start Scheduler", "Delete Novel", "Create Chapter", etc.

## Requirements
- Every actionable button MUST have a tooltip explaining its purpose.
- Tooltip MUST appear on hover.

## Tasks
- [ ] Install `@radix-ui/react-tooltip`.
- [ ] Create `components/ui/tooltip.tsx`.
- [ ] Add tooltips to:
    - Scheduler Status buttons (Start/Stop).
    - Dashboard "Create New Novel" button.
    - Novel Card "Delete" button.
    - Novel Detail "Add Chapter" and "Refresh" buttons.
    - Chapter Detail "Back" button.
