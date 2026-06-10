import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
import numpy as np
from src.llm import DashScopeLLM

class CharacterCard(BaseModel):
    character_id: str
    name: str
    alias: List[str]
    basic_info: Dict[str, Any]
    personality: Dict[str, Any]
    background: Dict[str, Any]
    abilities: Dict[str, Any]
    relationships: List[Dict[str, Any]]
    current_state: Dict[str, Any]
    major_events: List[Dict[str, Any]]
    update_timestamp: str
    embedding: Optional[List[float]] = Field(default=None, exclude=True) # Don't serialize if not needed in JSON dump, but we will save it separately or in-line

class WorldSetting(BaseModel):
    world_id: str
    world_name: str
    world_type: str
    core_rules: Dict[str, Any]
    geography: Dict[str, Any]
    factions: List[Dict[str, Any]]
    history: Dict[str, Any]
    embedding: Optional[List[float]] = Field(default=None, exclude=True)

class KnowledgeBase:
    def __init__(self, novel_id: str, projects_dir: Path = Path("projects")):
        self.novel_id = novel_id
        # Structure: projects/{novel_id}/01_knowledge_base/
        self.novel_dir = projects_dir / novel_id / "01_knowledge_base"
        self.novel_dir.mkdir(parents=True, exist_ok=True)
        
        self.characters: Dict[str, CharacterCard] = {}
        self.world_setting: Optional[WorldSetting] = None
        
        self.chars_path = self.novel_dir / "characters.json"
        self.world_path = self.novel_dir / "world_setting.json"
        
        # Lazy load LLM for embedding
        self.llm = None 
        
        self._load()

    def _get_llm(self):
        if not self.llm:
            self.llm = DashScopeLLM()
        return self.llm

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        if not vec1 or not vec2:
            return 0.0
        v1 = np.array(vec1)
        v2 = np.array(vec2)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return np.dot(v1, v2) / (norm1 * norm2)

    def _load(self):
        if self.chars_path.exists():
            with open(self.chars_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.characters = {item['character_id']: CharacterCard(**item) for item in data}
                # Load embeddings if they exist in the JSON (pydantic handles extra fields if configured, but here we added optional field)
                for item in data:
                    if 'embedding' in item:
                        self.characters[item['character_id']].embedding = item['embedding']
        
        if self.world_path.exists():
            with open(self.world_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.world_setting = WorldSetting(**data)
                if 'embedding' in data:
                    self.world_setting.embedding = data['embedding']

    def _save(self):
        # We manually construct dict to include embedding which is excluded by default pydantic dump if we wanted, 
        # but here we want to save it. So we can use model_dump(exclude_none=True) but include embedding.
        # Actually, let's just make embedding part of the model but optional.
        
        chars_data = []
        for c in self.characters.values():
            d = c.model_dump()
            if c.embedding:
                d['embedding'] = c.embedding
            chars_data.append(d)
            
        with open(self.chars_path, 'w', encoding='utf-8') as f:
            json.dump(chars_data, f, ensure_ascii=False, indent=2)
            
        if self.world_setting:
            d = self.world_setting.model_dump()
            if self.world_setting.embedding:
                d['embedding'] = self.world_setting.embedding
            with open(self.world_path, 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False, indent=2)

    def add_character(self, character: CharacterCard):
        # Generate embedding
        text_repr = f"{character.name} {character.basic_info} {character.personality} {character.background}"
        try:
            character.embedding = self._get_llm().get_embeddings(text_repr)
        except Exception as e:
            print(f"Failed to generate embedding for {character.name}: {e}")
            
        self.characters[character.character_id] = character
        self._save()

    def get_character(self, name_or_id: str) -> Optional[CharacterCard]:
        if name_or_id in self.characters:
            return self.characters[name_or_id]
        # Simple name search
        for char in self.characters.values():
            if char.name == name_or_id or name_or_id in char.alias:
                return char
        return None

    def set_world_setting(self, setting: WorldSetting):
        # Generate embedding
        text_repr = f"{setting.world_name} {setting.core_rules} {setting.geography} {setting.factions}"
        try:
            setting.embedding = self._get_llm().get_embeddings(text_repr)
        except Exception as e:
            print(f"Failed to generate embedding for world setting: {e}")
            
        self.world_setting = setting
        self._save()

    def search(self, query: str) -> str:
        """
        Semantic search using vector embeddings + keyword fallback.
        """
        results = []
        try:
            query_embedding = self._get_llm().get_embeddings(query)
        except:
            query_embedding = None
            
        # Search characters
        char_scores = []
        for char in self.characters.values():
            score = 0.0
            # 1. Keyword match (Base score)
            char_dump = json.dumps(char.model_dump(), ensure_ascii=False)
            if query in char_dump:
                score += 0.3
            
            # 2. Vector match
            if query_embedding and char.embedding:
                sim = self._cosine_similarity(query_embedding, char.embedding)
                score += sim
            
            if score > 0.4: # Threshold
                char_scores.append((score, char))
        
        # Sort by score
        char_scores.sort(key=lambda x: x[0], reverse=True)
        for score, char in char_scores[:3]: # Top 3
            results.append(f"Character ({score:.2f}): {char.name}\n{char.basic_info}\n{char.personality}")

        # Search world
        if self.world_setting:
            score = 0.0
            world_dump = json.dumps(self.world_setting.model_dump(), ensure_ascii=False)
            if query in world_dump:
                score += 0.3
            
            if query_embedding and self.world_setting.embedding:
                sim = self._cosine_similarity(query_embedding, self.world_setting.embedding)
                score += sim
                
            if score > 0.4:
                results.append(f"World Setting ({score:.2f}):\n{self.world_setting.core_rules}")
                
        return "\n\n".join(results)
