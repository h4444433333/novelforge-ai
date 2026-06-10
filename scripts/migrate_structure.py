import shutil
from pathlib import Path
import json

def migrate():
    data_dir = Path("data")
    projects_dir = Path("projects")
    projects_dir.mkdir(exist_ok=True)
    
    # Migrate Novels
    # Assuming novels are directories in data/novels/
    old_novels_dir = data_dir / "novels"
    if old_novels_dir.exists():
        for novel_dir in old_novels_dir.iterdir():
            if novel_dir.is_dir():
                novel_id = novel_dir.name
                new_project_dir = projects_dir / novel_id
                
                print(f"Migrating {novel_id}...")
                
                # Create structure
                (new_project_dir / "00_config").mkdir(parents=True, exist_ok=True)
                (new_project_dir / "01_knowledge_base" / "graph_store").mkdir(parents=True, exist_ok=True)
                (new_project_dir / "02_runtime_state").mkdir(parents=True, exist_ok=True)
                (new_project_dir / "03_workflow").mkdir(parents=True, exist_ok=True)
                (new_project_dir / "04_dist").mkdir(parents=True, exist_ok=True)
                
                # Move files
                # KB
                for f in ["characters.json", "world_setting.json", "market_report.json"]:
                    if (novel_dir / f).exists():
                        shutil.copy(novel_dir / f, new_project_dir / "01_knowledge_base" / f)
                
                # Graph
                if (novel_dir / "knowledge_graph.json").exists():
                    shutil.copy(novel_dir / "knowledge_graph.json", new_project_dir / "01_knowledge_base" / "graph_store" / "knowledge_graph.json")
                    
                # Context
                for f in ["narrative_stack.json", "todo_list.json"]:
                    if (novel_dir / f).exists():
                        shutil.copy(novel_dir / f, new_project_dir / "02_runtime_state" / f)

    print("Migration complete (files copied). Please verify and then delete 'data/' manually if desired.")

if __name__ == "__main__":
    migrate()