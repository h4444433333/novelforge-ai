import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
import re

class EpochSummary(BaseModel):
    epoch_id: str
    chapter_range: str
    chapter_ids: List[str]
    one_paragraph_summary: str
    delta_conflicts: List[str]
    delta_arcs: Dict[str, str]
    foreshadowing_opened: List[str]
    foreshadowing_resolved: List[str]
    generated_at: str

class LongTermGlobalState(BaseModel):
    main_goal: str
    conflict_evolution: List[str]
    character_arcs: Dict[str, str]
    open_foreshadowing: List[str]
    resolved_foreshadowing: List[str]

class LongTermMemory(BaseModel):
    version: int = 1
    last_compacted_chapter_id: str = ""
    compacted_snapshot_count: int = 0
    epoch_summaries: List[EpochSummary] = Field(default_factory=list)
    global_state: LongTermGlobalState = Field(
        default_factory=lambda: LongTermGlobalState(
            main_goal="",
            conflict_evolution=[],
            character_arcs={},
            open_foreshadowing=[],
            resolved_foreshadowing=[]
        )
    )
    compaction_logs: List[Dict[str, Any]] = Field(default_factory=list)

class NarrativeSnapshot(BaseModel):
    snapshot_id: str
    chapter_id: str
    timestamp: str
    story_state: Dict[str, Any]
    character_states: Dict[str, Any]
    active_plot_threads: List[str]
    resolved_plot_threads: List[str]

class TodoItem(BaseModel):
    todo_id: str
    type: str # PLOT_THREAD, CHARACTER_ARC, WORLD_BUILDING, BRIDGE_CONTENT
    description: str
    origin_chapter: str
    status: str # OPEN, IN_PROGRESS, COMPLETED, DROPPED
    priority: str
    related_entities: List[str]
    suggested_chapter: Optional[str] = None
    created_at: str

class ContextManager:
    def __init__(self, novel_id: str, projects_dir: Path = Path("projects")):
        self.novel_id = novel_id
        # Structure: projects/{novel_id}/02_runtime_state/
        self.novel_dir = projects_dir / novel_id / "02_runtime_state"
        self.novel_dir.mkdir(parents=True, exist_ok=True)
        
        self.narrative_stack: List[NarrativeSnapshot] = []
        self.todo_list: List[TodoItem] = []
        
        self.stack_path = self.novel_dir / "narrative_stack.json"
        self.todo_path = self.novel_dir / "todo_list.json"
        self.long_term_path = self.novel_dir / "long_term_memory.json"
        self.long_term_memory = LongTermMemory()
        
        self._load()

    def _load(self):
        if self.stack_path.exists():
            with open(self.stack_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.narrative_stack = [NarrativeSnapshot(**item) for item in data]
        
        if self.todo_path.exists():
            with open(self.todo_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.todo_list = [TodoItem(**item) for item in data]
        if self.long_term_path.exists():
            with open(self.long_term_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.long_term_memory = LongTermMemory(**data)

    def _save(self):
        with open(self.stack_path, 'w', encoding='utf-8') as f:
            json.dump([item.model_dump() for item in self.narrative_stack], f, ensure_ascii=False, indent=2)
            
        with open(self.todo_path, 'w', encoding='utf-8') as f:
            json.dump([item.model_dump() for item in self.todo_list], f, ensure_ascii=False, indent=2)
        with open(self.long_term_path, 'w', encoding='utf-8') as f:
            json.dump(self.long_term_memory.model_dump(), f, ensure_ascii=False, indent=2)

    def push_snapshot(self, snapshot: NarrativeSnapshot):
        self.narrative_stack.append(snapshot)
        self._save()

    def get_latest_snapshot(self) -> Optional[NarrativeSnapshot]:
        return self.narrative_stack[-1] if self.narrative_stack else None

    def add_todo(self, todo: TodoItem):
        self.todo_list.append(todo)
        self._save()

    def get_open_todos(self) -> List[TodoItem]:
        return [t for t in self.todo_list if t.status in ["OPEN", "IN_PROGRESS"]]

    def update_todo_status(self, todo_id: str, status: str):
        for todo in self.todo_list:
            if todo.todo_id == todo_id:
                todo.status = status
                break
        self._save()

    def _extract_json(self, raw: str) -> Dict[str, Any]:
        payload = raw.strip()
        match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', payload)
        if match:
            payload = match.group(1)
        return json.loads(payload)

    def _norm_unique(self, items: List[str]) -> List[str]:
        seen = set()
        out = []
        for item in items:
            s = str(item).strip()
            if not s or s in seen:
                continue
            seen.add(s)
            out.append(s)
        return out

    def compact_long_term_memory(self, chapters: List[Any], llm: Any, chapter_step: int = 5) -> Dict[str, Any]:
        completed_count = len(self.narrative_stack)
        boundary = (completed_count // chapter_step) * chapter_step
        if boundary <= 0 or boundary <= self.long_term_memory.compacted_snapshot_count:
            return {"compacted": False, "reason": "not_enough_new_completed_chapters"}

        start = self.long_term_memory.compacted_snapshot_count
        end = boundary
        segment = self.narrative_stack[start:end]
        if not segment:
            return {"compacted": False, "reason": "empty_segment"}

        chapter_map = {getattr(c, "id", ""): c for c in chapters}
        raw_lines = []
        chapter_ids = []
        for snap in segment:
            ch = chapter_map.get(snap.chapter_id)
            title = getattr(ch, "title", snap.chapter_id) if ch else snap.chapter_id
            outline = getattr(ch, "outline", "") if ch else ""
            content = getattr(ch, "content", "") if ch else ""
            chapter_ids.append(snap.chapter_id)
            raw_lines.append(
                f"[{title}] 大纲:{str(outline)[:220]} 正文收束:{str(content)[-220:]}"
            )
        raw_context = "\n".join(raw_lines)[:9000]
        prompt = f"""请基于以下章节片段生成“5章长期主线记忆块”，仅输出JSON。
要求：只根据材料，不得虚构。

材料：
{raw_context}

输出格式：
{{
  "main_goal": "当前主线目标",
  "one_paragraph_summary": "200-300字总结",
  "delta_conflicts": ["冲突演化1","冲突演化2"],
  "delta_arcs": {{"角色A":"弧线变化","角色B":"弧线变化"}},
  "foreshadowing_opened": ["新伏笔1"],
  "foreshadowing_resolved": ["已回收伏笔1"]
}}
"""
        data = self._extract_json(llm.generate(
            prompt=prompt,
            system_prompt="你是长篇网文主线编辑，擅长长期记忆压缩。"
        ))

        opened = self._norm_unique([str(x) for x in data.get("foreshadowing_opened", [])])
        resolved = self._norm_unique([str(x) for x in data.get("foreshadowing_resolved", [])])
        conflicts = self._norm_unique([str(x) for x in data.get("delta_conflicts", [])])
        arcs = {str(k): str(v) for k, v in (data.get("delta_arcs", {}) or {}).items() if str(k).strip()}

        epoch = EpochSummary(
            epoch_id=f"EPOCH_{end}",
            chapter_range=f"{start + 1}-{end}",
            chapter_ids=chapter_ids,
            one_paragraph_summary=str(data.get("one_paragraph_summary", "")).strip(),
            delta_conflicts=conflicts,
            delta_arcs=arcs,
            foreshadowing_opened=opened,
            foreshadowing_resolved=resolved,
            generated_at=segment[-1].timestamp
        )
        self.long_term_memory.epoch_summaries.append(epoch)

        gs = self.long_term_memory.global_state
        incoming_goal = str(data.get("main_goal", "")).strip()
        if incoming_goal:
            gs.main_goal = incoming_goal
        gs.conflict_evolution = self._norm_unique(gs.conflict_evolution + conflicts)
        gs.character_arcs.update(arcs)
        gs.resolved_foreshadowing = self._norm_unique(gs.resolved_foreshadowing + resolved)
        open_set = [x for x in gs.open_foreshadowing if x not in resolved] + opened
        gs.open_foreshadowing = self._norm_unique(open_set)
        gs.open_foreshadowing = [x for x in gs.open_foreshadowing if x not in gs.resolved_foreshadowing]

        self.long_term_memory.compacted_snapshot_count = end
        self.long_term_memory.last_compacted_chapter_id = segment[-1].chapter_id
        self.long_term_memory.compaction_logs.append({
            "range": epoch.chapter_range,
            "chapter_ids": chapter_ids,
            "generated_at": epoch.generated_at,
            "summary_len": len(epoch.one_paragraph_summary),
            "conflict_count": len(epoch.delta_conflicts)
        })
        self._save()
        return {"compacted": True, "range": epoch.chapter_range, "chapter_ids": chapter_ids}

    def get_long_term_context_blocks(self, max_epochs: int = 2, max_chars: int = 2600) -> Dict[str, str]:
        gs = self.long_term_memory.global_state
        mainline = (
            f"长期主线目标：{gs.main_goal or '无'}\n"
            f"长期冲突演化：{'；'.join(gs.conflict_evolution[-8:]) if gs.conflict_evolution else '无'}\n"
            f"角色弧线：{json.dumps(gs.character_arcs, ensure_ascii=False)[:600]}\n"
            f"未回收伏笔：{'；'.join(gs.open_foreshadowing[-10:]) if gs.open_foreshadowing else '无'}"
        )
        epochs = self.long_term_memory.epoch_summaries[-max_epochs:] if self.long_term_memory.epoch_summaries else []
        epoch_lines = []
        for ep in epochs:
            epoch_lines.append(
                f"[{ep.chapter_range}] {ep.one_paragraph_summary}\n"
                f"冲突：{'；'.join(ep.delta_conflicts[:4]) if ep.delta_conflicts else '无'}\n"
                f"新伏笔：{'；'.join(ep.foreshadowing_opened[:4]) if ep.foreshadowing_opened else '无'}\n"
                f"回收伏笔：{'；'.join(ep.foreshadowing_resolved[:4]) if ep.foreshadowing_resolved else '无'}"
            )
        recent_epochs = "\n\n".join(epoch_lines)
        total = len(mainline) + len(recent_epochs)
        if total > max_chars:
            overflow = total - max_chars
            if len(recent_epochs) > 200:
                recent_epochs = recent_epochs[:max(200, len(recent_epochs) - overflow)]
            else:
                mainline = mainline[:max(400, len(mainline) - overflow)]
        return {
            "long_term_mainline_context": mainline,
            "long_term_recent_epochs_context": recent_epochs
        }
