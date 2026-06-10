from typing import Dict, Any
from src.agents.base import BaseAgent

class FinalReviewAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        content = context.get('content')
        temperature = float(context.get('temperature', 0.5))
        temperature = max(0.4, min(0.6, temperature))
        if not content:
            raise ValueError("Content is required for FinalReviewAgent")
            
        system_prompt = """你是一位资深小说编辑。你的任务是对小说正文进行最后的润色和格式调整。
1. 修正错别字和标点符号。
2. 优化排版（段落间距等）。
3. 生成本章的简短摘要（用于RAG检索）。
"""
        prompt = f"""请润色以下内容，并生成摘要：

{content}

输出格式（JSON）：
{{
    "polished_content": "...",
    "summary": "..."
}}
"""
        
        response = self.llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature
        )
        
        # Fallback parsing logic would go here
        return {
            "raw_response": response
        }
