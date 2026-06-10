from typing import Dict, Any, List
import json
import re
from src.agents.base import BaseAgent
from src.core.knowledge_base import CharacterCard, WorldSetting
from datetime import datetime

class ShowrunnerAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # This generic run might need to be split or dispatch based on task
        # For simplicity, we'll implement specific methods and use run as a router or main entry if needed
        pass

    def generate_world_setting(
        self,
        genre: str,
        market_report: Dict[str, Any],
        creative_brief: str = "",
        genre_tags: List[str] = None,
        source_title: str = ""
    ) -> WorldSetting:
        tags_text = ", ".join(genre_tags or [])
        system_prompt = """你是一名顶级的网络文学总策划，擅长构建宏大而自洽的世界观。
请根据题材和市场调研报告，设计一个完整的世界观体系。
包括：力量体系、核心法则、地理环境、势力格局、历史背景。
严禁偏离题材：要保持逻辑合理
"""
        prompt = f"""题材：{genre}
细分标签：{tags_text if tags_text else "无"}
原始书名：{source_title if source_title else "无"}
用户创作意图：{creative_brief if creative_brief else "无"}
市场趋势参考：{json.dumps(market_report, ensure_ascii=False)}

请设计世界观。

输出格式（JSON）：
{{
    "world_name": "世界名称",
    "world_type": "类型（如修仙、赛博）",
    "core_rules": {{ "规则1": "描述", ... }},
    "geography": {{ "区域1": "描述", ... }},
    "factions": [ {{ "name": "势力名", "description": "描述" }}, ... ],
    "history": {{ "事件1": "描述", ... }}
}}
"""
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        
        try:
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            json_str = match.group(1) if match else response
            data = json.loads(json_str)
            
            return WorldSetting(
                world_id=f"WS_{int(datetime.now().timestamp())}",
                world_name=data.get("world_name", "未知世界"),
                world_type=data.get("world_type", genre),
                core_rules=data.get("core_rules", {}),
                geography=data.get("geography", {}),
                factions=data.get("factions", []),
                history=data.get("history", {})
            )
        except Exception as e:
            print(f"World generation failed: {e}")
            return WorldSetting(
                world_id="WS_DEFAULT",
                world_name="默认世界",
                world_type=genre,
                core_rules={}, geography={}, factions=[], history={}
            )

    def generate_characters(
        self,
        genre: str,
        world_setting: WorldSetting,
        market_report: Dict[str, Any],
        creative_brief: str = "",
        source_title: str = ""
    ) -> List[CharacterCard]:
        system_prompt = """你是一名顶级的人设设计师。请根据世界观和市场趋势，设计核心人物阵容（主角、重要配角、反派）。
人物必须有深度，动机合理，且符合市场爽点。
如果用户创作意图中给出了主角姓名或核心角色姓名，必须严格保留这些姓名，不得改名或替换主角。
"""
        prompt = f"""题材：{genre}
书名：{source_title if source_title else "无"}
用户创作意图：{creative_brief if creative_brief else "无"}
世界观：{world_setting.world_name}
市场参考：{json.dumps(market_report, ensure_ascii=False)}

请设计3-5个核心角色。

输出格式（JSON）：
[
    {{
        "name": "姓名",
        "role": "主角/配角/反派",
        "basic_info": {{ "age": 18, "gender": "男" }},
        "personality": {{ "keywords": ["冷酷", "果断"], "description": "..." }},
        "background": {{ "origin": "..." }},
        "abilities": {{ "skill": "..." }},
        "current_state": {{ "status": "ALIVE", "location": "..." }}
    }},
    ...
]
"""
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        
        characters = []
        try:
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            json_str = match.group(1) if match else response
            data = json.loads(json_str)
            
            if isinstance(data, list):
                for i, char_data in enumerate(data):
                    characters.append(CharacterCard(
                        character_id=f"CHAR_{int(datetime.now().timestamp())}_{i}",
                        name=char_data.get("name", "未知角色"),
                        alias=[],
                        basic_info=char_data.get("basic_info", {}),
                        personality=char_data.get("personality", {}),
                        background=char_data.get("background", {}),
                        abilities=char_data.get("abilities", {}),
                        relationships=[],
                        current_state=char_data.get("current_state", {}),
                        major_events=[],
                        update_timestamp=datetime.now().isoformat()
                    ))
        except Exception as e:
            print(f"Character generation failed: {e}")
            
        return characters
