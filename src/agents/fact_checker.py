from typing import Dict, Any, List
import requests
from src.agents.base import BaseAgent
import logging

logger = logging.getLogger(__name__)

class FactCheckerAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        content = context.get('content')
        if not content:
            raise ValueError("Content is required for FactCheckerAgent")
            
        # 1. Extract Entities (using LLM)
        entities = self._extract_entities(content)
        
        # 2. Check Wikipedia
        issues = []
        for entity in entities:
            fact = self._query_wikipedia(entity)
            if fact:
                # 3. Verify with LLM
                check_result = self._verify_consistency(entity, fact, content)
                if check_result:
                    issues.append(check_result)
                    
        return {
            "passed": len(issues) == 0, # Pass if no critical issues. For MVP, we pass but report issues.
            "issues": issues,
            "checked_entities": entities
        }

    def _extract_entities(self, content: str) -> List[str]:
        system_prompt = "从文本中提取需要核实的专有名词（历史人物、地名、科学术语、特定事件）。只返回名词列表，用逗号分隔。"
        prompt = f"文本：{content[:1000]}..." # Limit context
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        # Simple cleanup
        return [e.strip() for e in response.split(',') if e.strip()]

    def _query_wikipedia(self, entity: str) -> str:
        """
        Simple Wikipedia API query.
        """
        try:
            # Using English Wikipedia for broader coverage or Chinese based on config. 
            # Assuming Chinese context.
            url = "https://zh.wikipedia.org/w/api.php"
            params = {
                "action": "query",
                "format": "json",
                "prop": "extracts",
                "exintro": True,
                "explaintext": True,
                "titles": entity
            }
            resp = requests.get(url, params=params, timeout=5)
            data = resp.json()
            pages = data.get("query", {}).get("pages", {})
            for page_id, page in pages.items():
                if page_id != "-1":
                    return page.get("extract", "")[:500] # Return summary
        except Exception as e:
            logger.warning(f"Wiki query failed for {entity}: {e}")
        return ""

    def _verify_consistency(self, entity: str, fact: str, content: str) -> Dict[str, Any]:
        system_prompt = "对比事实和小说内容，判断是否存在严重的事实错误（忽略艺术加工）。"
        prompt = f"""实体：{entity}
事实：{fact}
小说内容片段：...（省略）

如果存在严重错误，请返回JSON {{ "entity": "{entity}", "issue": "错误描述", "severity": "HIGH/MEDIUM" }}。
否则返回 "PASS"。
"""
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        if "PASS" in response:
            return None
        try:
            import json
            import re
            match = re.search(r'\{.*\}', response, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except:
            pass
        return None
