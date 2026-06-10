import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class Entity(BaseModel):
    id: str
    name: str
    type: str # Character, Location, Item, Event
    properties: Dict[str, Any]

class Relation(BaseModel):
    source: str
    target: str
    type: str
    properties: Dict[str, Any]

class KnowledgeGraph:
    def __init__(self, novel_id: str, projects_dir: Path = Path("projects")):
        self.novel_id = novel_id
        # Structure: projects/{novel_id}/01_knowledge_base/graph_store/
        self.novel_dir = projects_dir / novel_id / "01_knowledge_base" / "graph_store"
        self.novel_dir.mkdir(parents=True, exist_ok=True)
        
        self.entities: Dict[str, Entity] = {}
        self.relations: List[Relation] = []
        
        self.graph_path = self.novel_dir / "knowledge_graph.json"
        
        self._load()

    def _load(self):
        if self.graph_path.exists():
            with open(self.graph_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.entities = {item['id']: Entity(**item) for item in data.get('entities', [])}
                self.relations = [Relation(**item) for item in data.get('relations', [])]

    def _save(self):
        data = {
            "entities": [e.model_dump() for e in self.entities.values()],
            "relations": [r.model_dump() for r in self.relations]
        }
        with open(self.graph_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def add_entity(self, entity: Entity):
        self.entities[entity.id] = entity
        self._save()

    def add_relation(self, relation: Relation):
        for r in self.relations:
            if r.source == relation.source and r.target == relation.target and r.type == relation.type:
                old_weight = float(r.properties.get("weight", 0.5))
                new_weight = float(relation.properties.get("weight", old_weight))
                r.properties["weight"] = max(old_weight, new_weight)
                if relation.properties.get("timestamp"):
                    r.properties["timestamp"] = relation.properties.get("timestamp")
                if relation.properties.get("chapter_id"):
                    chapter_ids = r.properties.get("chapter_ids", [])
                    if relation.properties["chapter_id"] not in chapter_ids:
                        chapter_ids.append(relation.properties["chapter_id"])
                    r.properties["chapter_ids"] = chapter_ids
                    r.properties["chapter_id"] = relation.properties["chapter_id"]
                if relation.properties.get("chapter_title"):
                    r.properties["chapter_title"] = relation.properties.get("chapter_title")
                r.properties["observed_count"] = int(r.properties.get("observed_count", 1)) + 1
                self._save()
                return
        relation.properties["observed_count"] = int(relation.properties.get("observed_count", 1))
        if relation.properties.get("chapter_id"):
            relation.properties["chapter_ids"] = [relation.properties["chapter_id"]]
        self.relations.append(relation)
        self._save()

    def remove_relations_by_chapter(self, chapter_id: str, prune_orphan_entities: bool = True):
        if not chapter_id:
            return
        updated_relations: List[Relation] = []
        for rel in self.relations:
            props = rel.properties if isinstance(rel.properties, dict) else {}
            chapter_ids = list(props.get("chapter_ids", []))
            current_chapter_id = props.get("chapter_id")
            touched = False
            if chapter_id in chapter_ids:
                chapter_ids = [c for c in chapter_ids if c != chapter_id]
                touched = True
            if current_chapter_id == chapter_id:
                touched = True
            if touched:
                if chapter_ids:
                    props["chapter_ids"] = chapter_ids
                    props["chapter_id"] = chapter_ids[-1]
                    props["observed_count"] = max(1, int(props.get("observed_count", 1)) - 1)
                    rel.properties = props
                    updated_relations.append(rel)
                elif current_chapter_id != chapter_id:
                    rel.properties = props
                    updated_relations.append(rel)
                continue
            updated_relations.append(rel)
        self.relations = updated_relations
        if prune_orphan_entities:
            self._prune_orphan_entities()
        self._save()

    def _prune_orphan_entities(self):
        used_ids = set()
        for rel in self.relations:
            used_ids.add(rel.source)
            used_ids.add(rel.target)
        self.entities = {eid: ent for eid, ent in self.entities.items() if eid in used_ids}

    def get_entity_state(self, entity_id: str) -> Optional[Dict[str, Any]]:
        entity = self.entities.get(entity_id)
        if not entity:
            return None
        
        # Find relations where this entity is source
        related = []
        for r in self.relations:
            if r.source == entity_id:
                related.append(f"{r.type} -> {self.entities.get(r.target).name if self.entities.get(r.target) else r.target}")
        
        return {
            "entity": entity.model_dump(),
            "relations": related
        }
