from typing import Dict, Any
from src.agents.base import BaseAgent

class PlannerAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        topic = context.get('topic')
        novel_title = context.get('novel_title', '未知小说')
        novel_genre = context.get('novel_genre', '通用')
        creative_brief = context.get('creative_brief', '')
        prev_context = context.get('prev_context', '')
        market_trends = context.get('market_trends', '')
        knowledge_context = context.get('knowledge_context', '')
        hard_constraints = context.get('hard_constraints', '')
        historical_review_context = context.get('historical_review_context', '')
        previous_chapter_detail_context = context.get('previous_chapter_detail_context', '')
        long_term_mainline_context = context.get('long_term_mainline_context', '')
        long_term_recent_epochs_context = context.get('long_term_recent_epochs_context', '')
        continuity_context = context.get('continuity_context', '')
        todo_context = context.get('todo_context', '')
        rhythm_guardrails = context.get('rhythm_guardrails', '')
        author_style_description = context.get('author_style_description', '')
        planner_style_block = context.get('planner_style_block', '')
        author_narrative_patterns = context.get('author_narrative_patterns', '')
        author_lexicon_policy = context.get('author_lexicon_policy', '')
        temperature = float(context.get('temperature', 0.45))
        temperature = max(0.35, min(0.55, temperature))
        
        if not topic:
            raise ValueError("Topic is required for PlannerAgent")
            
        system_prompt = f"""你是一位经验丰富的网络小说架构师。你的任务是为小说《{novel_title}》（类型：{novel_genre}）的某一章设计详细的“节拍表”（Beat Sheet）。

这个节拍表将指导作家进行具体的场景描写和对话创作。
请不要生成像教科书或论文那样的大纲，而是要生成充满戏剧冲突、画面感和情感张力的剧情蓝图。

**必须结合前文上下文（如果有），确保剧情连贯。**

{market_trends}

创作意图与用户提示词：
{creative_brief if creative_brief else '（未提供，需根据书名与题材自动补全）'}

世界观与设定约束（必须遵守，不得偏题）：
{knowledge_context if knowledge_context else '（暂无额外设定，严格按题材创作）'}

角色与世界硬约束（禁止违背）：
{hard_constraints if hard_constraints else '（暂无）'}

历史回顾（简化，用于保持主线一致）：
{historical_review_context if historical_review_context else '（暂无）'}

上一章内容概述（详细，用于场景衔接）：
{previous_chapter_detail_context if previous_chapter_detail_context else '（暂无）'}

长期主线记忆（全局）：
{long_term_mainline_context if long_term_mainline_context else '（暂无）'}

长期主线记忆（近期阶段）：
{long_term_recent_epochs_context if long_term_recent_epochs_context else '（暂无）'}

跨章节连续性记忆（必须承接）：
{continuity_context if continuity_context else '（暂无）'}

本章必须推进的线索：
{todo_context if todo_context else '（暂无）'}

节奏护栏（必须满足）：
{rhythm_guardrails if rhythm_guardrails else '（暂无）'}

作者风格目标（必须贴合）：
{author_style_description if author_style_description else '（未指定）'}

作者规划阶段风格指令（必须执行）：
{planner_style_block if planner_style_block else '（未指定）'}

作者叙事手法偏好（参考）：
{author_narrative_patterns if author_narrative_patterns else '（未指定）'}

作者词汇策略（参考）：
{author_lexicon_policy if author_lexicon_policy else '（未指定）'}

你的输出应该包含以下几个部分：
1. **本章目标**：这一章主要推动了什么剧情？
2. **场景列表**：本章包含哪几个场景？每个场景的地点、登场人物、发生事件和冲突点是什么？
3. **关键对白/动作**：提示作家需要着重描写的关键台词或动作。
4. **结尾钩子**：本章如何结尾以吸引读者阅读下一章？"""

        prompt = f"""{prev_context}
        
请为小说章节 "{topic}" 设计一份详细的剧情节拍表。

请确保内容具体、生动，符合“{novel_genre}”小说的风格，避免空洞的理论描述。"""
        
        outline = self.llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature
        )
        
        return {
            "topic": topic,
            "outline": outline
        }
