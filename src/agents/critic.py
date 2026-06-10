import json
import re
from typing import Dict, Any
from src.agents.base import BaseAgent

class CriticAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        content = context.get('content')
        if not content:
            raise ValueError("Content is required for CriticAgent")
            
        criteria = context.get('criteria', "relevance, coherence, clarity, quality")
        threshold = context.get('threshold', 8)
        human_feedback = context.get('human_feedback', '')
        
        system_prompt = "你是一位严厉的小说主编。你的工作是审核内容并提供建设性的修改意见（用中文）。"
        prompt = f"""请根据以下标准审核小说内容：{criteria}。
        
内容：
{content}

请打分（0-10分，10分为完美）并提供详细的中文反馈。
你必须严格按照以下 JSON 格式输出：
{{
    "score": <int>,
    "feedback": "<string>"
}}
"""
        if human_feedback:
            prompt += f"\n额外要求：请重点核对并回应以下人工意见是否已满足：\n{human_feedback}\n"
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        
        # Try to parse JSON
        try:
            # Clean up potential markdown code blocks
            json_str = response.strip()
            # Remove markdown code blocks if present
            if "```" in json_str:
                # Extract content between first ``` (and optional json) and last ```
                match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', json_str)
                if match:
                    json_str = match.group(1)
            
            result = json.loads(json_str)
            score = result.get("score", 0)
            feedback = result.get("feedback", response)
        except Exception:
            # Fallback if JSON parsing fails
            # Use regex to find score
            score_match = re.search(r'"score":\s*(\d+)', response)
            score = int(score_match.group(1)) if score_match else 0
            feedback = response

        return {
            "content": content,
            "score": score,
            "feedback": feedback,
            "passed": score >= threshold
        }
