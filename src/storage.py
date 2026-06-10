from pathlib import Path
import json
from typing import Type, TypeVar, Dict, Any, Optional, List
from datetime import datetime
from pydantic import BaseModel
from src.models import Event, ChapterState, Chapter, SchedulerState, Novel, NovelList, ChapterList

T = TypeVar("T", bound=BaseModel)

class JsonStore:
    def load(self, path: Path, model: Type[T]) -> T:
        if not path.exists():
             # Create default if possible, or raise
             pass
        with open(path, 'r') as f:
            data = json.load(f)
        return model(**data)

    def save(self, path: Path, data: BaseModel):
        path.parent.mkdir(parents=True, exist_ok=True)
        # Simple backup
        if path.exists():
            backup_path = path.with_suffix(".json.bak")
            try:
                import shutil
                shutil.copy2(path, backup_path)
            except Exception:
                pass # Don't block save if backup fails
                
        with open(path, 'w') as f:
            f.write(data.model_dump_json(indent=2))

class LegacyJsonStore: # Renaming old one to avoid conflict if any, or just replacing it.
    # The Scheduler uses JsonStore.load(path, Model) pattern in scheduler.py:118
    # But the file content I read showed a DIFFERENT JsonStore implementation!
    # The file content I read has save_chapter, get_chapter etc.
    # But scheduler.py calls self.storage.load(path, SchedulerState)
    pass

class EventLogger:
    def __init__(self, log_file: Path):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event_type: str, chapter_id: str, state: str, **kwargs):
        """Append an event to a JSONL file."""
        event = {
            "ts": datetime.now().isoformat(),
            "type": event_type,
            "chapterId": chapter_id,
            "state": state,
            **kwargs
        }
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")

class CheckpointManager:
    def __init__(self, checkpoint_dir: Path):
        self.checkpoint_dir = Path(checkpoint_dir)
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)

    def save_checkpoint(self, chapter_id: str, state: ChapterState, data: Dict[str, Any]):
        """Save a checkpoint file."""
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"{chapter_id}_{timestamp}_{state.value}.json"
        path = self.checkpoint_dir / filename
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            
    def load_latest_checkpoint(self, chapter_id: str) -> Optional[Dict[str, Any]]:
        """Load the latest checkpoint for a given chapter."""
        # Pattern matches: chapter_id_timestamp_state.json
        files = sorted(self.checkpoint_dir.glob(f"{chapter_id}_*.json"), reverse=True)
        if not files:
            return None
        
        latest_file = files[0]
        with open(latest_file, "r", encoding="utf-8") as f:
            return json.load(f)
