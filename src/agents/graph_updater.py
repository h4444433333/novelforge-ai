from typing import Dict, Any
import json
import re
from src.agents.base import BaseAgent

class GraphUpdaterAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        content = context.get('content')
        chapter_id = context.get('chapter_id', '')
        chapter_title = context.get('chapter_title', '')
        chapter_timestamp = context.get('chapter_timestamp', '')
        if not content:
            raise ValueError("Content is required for GraphUpdaterAgent")
            
        system_prompt = """你是一个知识图谱专家。你的任务是从小说内容中提取实体（Entity）和关系（Relation）。
请识别以下类型的实体：Character（角色）, Location（地点）, Item（物品）, Event（事件）。
请识别以下类型的关系：KNOWS, LOCATED_AT, PARTICIPATED_IN, CAUSED, OWNS, POSSESSES, ENEMY_OF, ALLY_OF, MENTOR_OF, BLOOD_RELATION, CONFLICT_OF_INTEREST, LOVES, BETRAYS, LEADS。

输出必须是严格的 JSON 格式：
{
    "entities": [
        {"id": "unique_id", "name": "Name", "type": "Type", "properties": {"status": "ALIVE/DEAD", ...}}
    ],
    "relations": [
        {"source": "source_id", "target": "target_id", "type": "RELATION_TYPE", "properties": {"weight": 0.75, "timestamp": "ISO8601", "chapter_id": "xxx", "chapter_title": "第 X 章", "evidence": "证据片段"}}
    ]
}
注意：
1. ID 必须尽量唯一且稳定（例如使用名字拼音或英文名）。
2. 只提取文中明确出现的信息。
3. weight 范围是 0.1 到 1.0，关系越明确越接近 1.0。
4. timestamp、chapter_id、chapter_title 必须使用输入给出的章节信息。
"""
        prompt = f"""章节信息：
chapter_id={chapter_id}
chapter_title={chapter_title}
chapter_timestamp={chapter_timestamp}

请分析以下小说章节内容，提取实体和关系：

{content}
"""
        
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        
        # Simple parsing (robustness improvements needed for production)
        try:
            # Try to find JSON block
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            if match:
                json_str = match.group(1)
            else:
                json_str = response
            
            data = json.loads(json_str)
            return {
                "success": True,
                "data": data
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "raw_response": response
            }
