from typing import Dict, Any
import logging
import os
import json
from src.agents.base import BaseAgent
from src.rag.style_indexer import StyleIndexer
from src.rag.templates.style_prompt_template import StylePromptBuilder

logger = logging.getLogger(__name__)

class WriterAgent(BaseAgent):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # 初始化风格检索器
        self.style_indexer = StyleIndexer()
        
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        topic = context.get('topic')
        outline = context.get('outline')
        novel_title = context.get('novel_title', '未知小说')
        novel_genre = context.get('novel_genre', '通用')
        creative_brief = context.get('creative_brief', '')
        prev_context = context.get('prev_context', '')
        target_word_count = context.get('target_word_count', 2000)
        knowledge_context = context.get('knowledge_context', '')
        hard_constraints = context.get('hard_constraints', '')
        historical_review_context = context.get('historical_review_context', '')
        previous_chapter_detail_context = context.get('previous_chapter_detail_context', '')
        long_term_mainline_context = context.get('long_term_mainline_context', '')
        long_term_recent_epochs_context = context.get('long_term_recent_epochs_context', '')
        continuity_context = context.get('continuity_context', '')
        todo_context = context.get('todo_context', '')
        rhythm_guardrails = context.get('rhythm_guardrails', '')
        human_feedback = context.get('human_feedback', '')
        author_style_description = context.get('author_style_description', '')
        writer_style_block = context.get('writer_style_block', '')
        author_narrative_patterns = context.get('author_narrative_patterns', '')
        author_lexicon_policy = context.get('author_lexicon_policy', '')
        temperature = float(context.get('temperature', 0.85))
        temperature = max(0.75, min(0.95, temperature))
        
        if not topic or not outline:
            raise ValueError("Topic and outline are required for WriterAgent")
            
        system_prompt = f"""你是一位畅销网络小说作家，正在创作小说《{novel_title}》（类型：{novel_genre}）。
你的任务是根据提供的大纲（节拍表）撰写正文内容。

**写作原则（必须严格遵守）：**
1. **Show, Don't Tell**：不要直接告诉读者角色很生气，而是描写他握紧的拳头和颤抖的声音。
2. **沉浸式体验**：多运用感官描写（视觉、听觉、嗅觉等）来增强代入感。
3. **拒绝说教**：绝对不要出现像“本章介绍了...”、“这个场景展示了...”这样的说明性文字。直接写故事！
4. **格式规范**：直接输出小说正文，不要加任何前言后语，不要加“引言”、“总结”等小标题。
5. **对话自然**：角色的对话要符合其性格，避免书面化。
6. **字数要求**：请务必写够 {target_word_count} 字以上，细节要丰富，不要流水账。
7. **章节衔接**：如果提供了上一章结尾片段，开篇必须自然承接其情绪、时空与动作延续。
8. **设定一致**：必须遵守世界观与人物设定，禁止擅自切换为其他题材。"""

        if creative_brief:
            system_prompt += f"\n9. **创作意图对齐**：优先贴合以下创作意图与卖点：{creative_brief}"

        if knowledge_context:
            system_prompt += f"\n10. **世界观约束**：\n{knowledge_context}"
        if hard_constraints:
            system_prompt += f"\n11. **硬约束（必须执行）**：\n{hard_constraints}\n严禁改动姓名锚点，严禁创建与角色卡冲突的人设。"
        if historical_review_context:
            system_prompt += f"\n12. **历史回顾（简化）**：\n{historical_review_context}"
        if previous_chapter_detail_context:
            system_prompt += f"\n13. **上一章详细上下文**：\n{previous_chapter_detail_context}"
        if long_term_mainline_context:
            system_prompt += f"\n14. **长期主线记忆（全局）**：\n{long_term_mainline_context}"
        if long_term_recent_epochs_context:
            system_prompt += f"\n15. **长期主线记忆（近期阶段）**：\n{long_term_recent_epochs_context}"
        if continuity_context:
            system_prompt += f"\n16. **跨章节承接（必须执行）**：\n{continuity_context}"
        if todo_context:
            system_prompt += f"\n17. **本章待推进线索（必须至少推进一项）**：\n{todo_context}"
        if rhythm_guardrails:
            system_prompt += f"\n18. **节奏护栏（必须满足）**：\n{rhythm_guardrails}"
        if human_feedback:
            system_prompt += f"\n19. **人工修订意见（必须优先满足）**：\n{human_feedback}"

        # ================== RAG 风格片段注入核心逻辑 ==================
        # 1. 根据当前章节的大纲构思，智能路由并检索最匹配的网文风格片段
        style_refs = []
        best_book = None
        try:
            logger.info(f"WriterAgent: Fetching style references for genre '{novel_genre}'")
            # 使用前面设计的二阶段智能路由检索，这里只取2个最精华的片段以控制上下文长度
            style_refs = self.style_indexer.auto_route_and_search(
                concept_query=outline, 
                genre=novel_genre, 
                limit=2
            )
            # 从检索结果中提取出锚点小说名称
            if style_refs:
                best_book = style_refs[0].get("source", "").replace(".txt", "")
        except Exception as e:
            logger.error(f"Failed to fetch style references: {e}")

        # 2. 尝试寻找该锚点小说的专属 DNA (容灾降级的第一级)
        style_dna = None
        if best_book:
            dna_path = f"data/style_dnas/{best_book}_DNA.json"
            if os.path.exists(dna_path):
                try:
                    with open(dna_path, 'r', encoding='utf-8') as f:
                        style_dna = json.load(f)
                    logger.info(f"WriterAgent: Found exact Style DNA for '{best_book}'. Injecting rules.")
                except Exception as e:
                    logger.warning(f"WriterAgent: Failed to load DNA for '{best_book}': {e}")
            else:
                logger.info(f"WriterAgent: No Style DNA found for '{best_book}'. Proceeding with RAG chunks only.")

        # 根据是否命中 RAG，决定是否注入通用的作者模板规则
        if not style_refs:
            if author_style_description:
                system_prompt += f"\n20. **作者风格目标（必须贴合）**：\n{author_style_description}"
            if writer_style_block:
                system_prompt += f"\n21. **作者正文阶段风格指令（必须执行）**：\n{writer_style_block}"
            if author_narrative_patterns:
                system_prompt += f"\n22. **作者叙事手法偏好（参考执行）**：\n{author_narrative_patterns}"
            if author_lexicon_policy:
                system_prompt += f"\n23. **作者词汇策略（必须遵守禁用项）**：\n{author_lexicon_policy}"

        # 3. 组装最终 Prompt (容灾降级的第二、三级)
        if style_refs:
            logger.info(f"WriterAgent: Successfully retrieved {len(style_refs)} style references. Building protected prompt.")
            # 将大纲、标题等组合成一个完整的剧情要求，传给防抄袭模板
            plot_outline = f"{prev_context}\n\n章节标题：{topic}\n\n剧情大纲：\n{outline}"
            
            # 使用 StylePromptBuilder 覆盖原始的简单的 prompt
            # 如果 style_dna 为 None，它会自动降级为只使用 RAG 片段
            prompt = StylePromptBuilder.build_generation_prompt(
                plot_outline=plot_outline,
                style_references=style_refs,
                genre=novel_genre,
                style_dna=style_dna
            )
        else:
            # 降级方案：如果没有检索到（比如没建索引或无该标签语料），回退到原有的裸大纲生成
            logger.warning("WriterAgent: No style references found. Falling back to plain generation.")
            prompt = f"""{prev_context}

章节标题：{topic}

剧情大纲：
{outline}

请根据以上大纲，撰写本章的正文内容（约 {target_word_count} 字）。请直接开始写故事："""
        # ==========================================================
        
        logger.info(f"WriterAgent: Generating via remote LLM...")
        content = self.llm.generate(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature
        )
        
        return {
            "topic": topic,
            "outline": outline,
            "content": content
        }
