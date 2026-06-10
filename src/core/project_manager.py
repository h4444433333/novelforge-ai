import json
from pathlib import Path
from typing import Dict, Any, List
from datetime import datetime

class ProjectManager:
    def __init__(self, novel_id: str, data_dir: Path = Path("data")):
        self.novel_id = novel_id
        self.events_path = data_dir / "events" / "scheduler.events.jsonl"
        self.chapters_path = data_dir / "chapters.json"
        
    def get_gantt_data(self) -> List[Dict[str, Any]]:
        # Load all chapters to get mapping
        chapters = {}
        if self.chapters_path.exists():
            with open(self.chapters_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                for c in data.get('chapters', []):
                    if c.get('novel_id') == self.novel_id:
                        chapters[c['id']] = c

        if not chapters:
            return []

        # Scan events to find start/end times for each chapter
        timeline = {}
        if self.events_path.exists():
            with open(self.events_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        evt = json.loads(line)
                        cid = evt.get('chapterId')
                        if cid in chapters:
                            ts = evt.get('ts')
                            if cid not in timeline:
                                timeline[cid] = {"start": ts, "end": ts, "states": []}
                            
                            timeline[cid]["end"] = ts # Update end to latest event
                            timeline[cid]["states"].append(evt.get('state'))
                    except:
                        continue
        
        gantt = []
        for cid, info in timeline.items():
            gantt.append({
                "chapter_id": cid,
                "title": chapters[cid].get('title', cid),
                "start_time": info["start"],
                "end_time": info["end"],
                "status": chapters[cid].get('state', 'UNKNOWN')
            })
            
        return gantt
