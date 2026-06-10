from enum import Enum
from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field
import uuid

class ChapterState(str, Enum):
    PENDING = "pending"
    OUTLINING = "outlining"
    CRITIQUING_PLAN = "critiquing_plan"
    DRAFTING = "drafting"
    CRITIQUING_DRAFT = "critiquing_draft"
    LOGIC_VERIFYING = "logic_verifying"
    COMPLIANCE_REVIEWING = "compliance_reviewing"
    REVIEWING = "reviewing"
    COMPLETED = "completed"
    FAILED = "failed"
    NEEDS_REVIEW = "needs_review"
    PAUSED = "paused"

class AgentType(str, Enum):
    SCHEDULER = "scheduler"
    OUTLINER = "outliner"
    WRITER = "writer"
    REVIEWER = "reviewer"

class Chapter(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    novel_id: str
    title: str
    state: ChapterState = ChapterState.PENDING
    outline: Optional[str] = None
    content: str = ""
    word_count: int = 0
    feedback: Optional[str] = None
    human_feedback: Optional[str] = None
    review_highlights: List[str] = Field(default_factory=list)

class Novel(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str
    source_title: Optional[str] = None
    genre: str
    genre_tags: List[str] = []
    initial_prompt: Optional[str] = None
    author_profile: Optional[Dict[str, Any]] = None
    total_chapters: int
    completion_gate_base_total: Optional[int] = None
    status: str = "ongoing"  # ongoing, completed, paused

class NovelList(BaseModel):
    novels: List[Novel]

class ChapterList(BaseModel):
    chapters: List[Chapter]

class Task(BaseModel):
    chapter_id: str
    state: ChapterState  # Using ChapterState as the task state for now, assuming 1:1 mapping
    attempt: int = 0
    max_attempts: int = 3
    priority: str = "HIGH"
    last_error: Optional[str] = None
    artifacts: Dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime = Field(default_factory=datetime.now)

class SchedulerState(BaseModel):
    running: bool = False
    version: str = "mvp-0.1"
    last_heartbeat: datetime = Field(default_factory=datetime.now)
    active_chapter_id: Optional[str] = None
    queue: List[Task] = []

class Event(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.now)
    type: str
    chapter_id: Optional[str] = None
    details: Dict[str, Any] = {}
