from typing import Dict, Any
from src.agents.base import BaseAgent

class ComplianceAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        content = context.get('content')
        if not content:
            raise ValueError("Content is required for ComplianceAgent")
            
        system_prompt = """你是一位内容安全审核员。你的任务是检查小说内容是否包含违规信息。
违规类别包括：
1. 政治敏感
2. 色情低俗
3. 暴力血腥（过度描写）
4. 违法犯罪教唆

如果发现违规，请详细指出。如果没有违规，请说明通过。
"""
        prompt = f"""请审核以下内容：

{content}

输出格式（JSON）：
{{
    "passed": true/false,
    "reason": "详细说明"
}}
"""
        
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        
        # Naive parsing
        passed = "true" in response.lower() or "passed" in response.lower()
        if "false" in response.lower() and "passed" in response.lower():
             # Handle cases like "passed": false
             import re
             if re.search(r'"passed":\s*false', response.lower()):
                 passed = False

        return {
            "passed": passed,
            "feedback": response
        }
