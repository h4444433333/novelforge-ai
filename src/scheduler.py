import time
import logging
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path
from pydantic import BaseModel, Field

from src.models import Chapter, ChapterState, Task, SchedulerState, Novel, NovelList, ChapterList
from src.storage import JsonStore, CheckpointManager, EventLogger
from src.agents.planner import PlannerAgent
from src.agents.writer import WriterAgent
from src.agents.critic import CriticAgent
from src.agents.graph_updater import GraphUpdaterAgent
from src.agents.compliance import ComplianceAgent
from src.agents.final_review import FinalReviewAgent
from src.agents.novel_final_audit import NovelFinalAuditAgent
from src.agents.market_researcher import MarketResearcherAgent
from src.agents.showrunner import ShowrunnerAgent
from src.agents.fact_checker import FactCheckerAgent
from src.llm import DashScopeLLM
from src.core.context_manager import ContextManager, NarrativeSnapshot
from src.core.knowledge_base import KnowledgeBase, CharacterCard
from src.core.knowledge_graph import KnowledgeGraph, Entity, Relation
from src.core.logic_guard import LogicGuard
import random
import json
import re
import shutil
import hashlib

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SchedulerEngine:
    def __init__(self, 
                 storage_path: Path = None, 
                 checkpoint_dir: Path = None,
                 event_log_path: Path = None,
                 llm: Optional[DashScopeLLM] = None):
        from src.config import settings
        self.storage = JsonStore()
        self.checkpoint_manager = CheckpointManager(checkpoint_dir or (settings.RUNTIME_DIR / "checkpoints"))
        self.event_logger = EventLogger(event_log_path or Path("logs/scheduler.events.jsonl"))
        self.storage_path = storage_path or (settings.RUNTIME_DIR / "scheduler_state.json")
        
        # Initialize LLM
        self.llm = llm or DashScopeLLM()
        
        # Initialize agents
        self.planner = PlannerAgent(self.llm)
        self.writer = WriterAgent(self.llm)
        self.critic = CriticAgent(self.llm)
        self.graph_updater = GraphUpdaterAgent(self.llm)
        self.compliance = ComplianceAgent(self.llm)
        self.final_review = FinalReviewAgent(self.llm)
        self.novel_final_audit = NovelFinalAuditAgent(self.llm)
        self.market_researcher = MarketResearcherAgent(self.llm)
        self.showrunner = ShowrunnerAgent(self.llm)
        self.fact_checker = FactCheckerAgent(self.llm)
        
        # Internal state
        self.state = SchedulerState()
        self.chapters: Dict[str, Chapter] = {}
        self.novels: Dict[str, Novel] = {}
        self.scheduler_thread = None
        
        # Core Systems Cache (Lazy loaded per novel)
        self.context_managers: Dict[str, ContextManager] = {}
        self.knowledge_bases: Dict[str, KnowledgeBase] = {}
        self.knowledge_graphs: Dict[str, KnowledgeGraph] = {}
        self.logic_guards: Dict[str, LogicGuard] = {}
        self.auto_recover_max_rounds = 50
        self.auto_recover_cooldown_seconds = 8
        self.auto_recover_reset_limit = 5
        self.logic_retry_max_rounds = 6
        self.compliance_retry_max_rounds = 2
        self.auto_repair_strategy_chain = [
            "minimal_patch",
            "bridge_patch",
            "local_rewrite",
            "constrained_rewrite"
        ]
        self.auto_repair_stagnation_threshold = 1
        self.auto_repair_total_budget = 8
        self.auto_repair_post_review_new_issue_threshold = 2
        self.outline_temperature = 0.45
        self.draft_temperature = 0.85
        self.style_revision_temperature = 0.35
        self.final_polish_temperature = 0.5
        self.style_prompt_gate_level = "prompt"
        self.style_prompt_gate_min_score = 0.62
        self.style_prompt_gate_min_suspense_score = 68
        self.style_revision_max_rounds = 2
        self.style_revision_total_budget = 3
        self.completion_gate_enabled = True
        self.completion_gate_min_mainline_score = 78
        self.completion_gate_min_ending_goal_score = 75
        self.completion_gate_max_unresolved_foreshadow = 2
        self.completion_gate_max_auto_expand_once = 3
        self.completion_gate_max_auto_expand_total = 10
        
        # Load state if exists
        self._load_state()
        
        # Attempt recovery
        self._recover_state()

        if self.state.running:
            self.state.running = False
            self.start()

    def recover(self):
        """
        Public method to trigger recovery scan.
        """
        logger.info("Triggering manual recovery scan...")
        self._recover_state()
        return {"status": "recovery_initiated"}

    def retry_chapter(self, chapter_id: str):
        """
        Manually retry a failed or stuck chapter.
        """
        chapter = self.chapters.get(chapter_id)
        if not chapter:
            logger.error(f"Chapter {chapter_id} not found for retry")
            return {"status": "error", "message": "Chapter not found"}

        # Find existing task or create new one
        task = next((t for t in self.state.queue if t.chapter_id == chapter_id), None)
        
        if not task:
            # If no task exists, create one from current chapter state
            task = Task(chapter_id=chapter_id, state=chapter.state)
            self.state.queue.append(task)
        
        # Reset task metadata
        task.attempt = 0
        task.last_error = None
        
        # If state is FAILED, we might want to reset to previous valid state?
        # For now, we assume retry means "try current state again". 
        # But if current state is FAILED, we can't execute FAILED.
        # We need to know what was the state BEFORE failure.
        # Since we don't track history in Task strictly, we might default to PENDING or check logs.
        # MVP Simplification: If FAILED, reset to OUTLINING (start over) or last known good state if possible.
        # Actually, let's just reset to chapter.state if it's not FAILED.
        # If it IS FAILED, we need user input or default to OUTLINING.
        # Let's assume user calls rollback for FAILED tasks, and retry for transient errors.
        # But if user insists on retry FAILED, we default to PENDING? No, that clears content.
        # Let's just log warning if retrying FAILED state.
        
        if task.state in [ChapterState.FAILED, ChapterState.NEEDS_REVIEW]:
            if chapter.content:
                task.state = ChapterState.DRAFTING
                chapter.state = ChapterState.DRAFTING
            elif chapter.outline:
                task.state = ChapterState.OUTLINING
                chapter.state = ChapterState.OUTLINING
            else:
                task.state = ChapterState.PENDING
                chapter.state = ChapterState.PENDING
            logger.info(f"Retrying chapter {chapter_id}, resetting to {task.state.value}")
        
        self.event_logger.log("MANUAL_RETRY", chapter_id, task.state.value)
        self._save_state()
        return {"status": "retried", "chapter_id": chapter_id, "new_state": task.state.value}

    def rollback_chapter(self, chapter_id: str, target_state: str):
        """
        Manually rollback a chapter to a specific state.
        """
        chapter = self.chapters.get(chapter_id)
        if not chapter:
            return {"status": "error", "message": "Chapter not found"}
            
        try:
            new_state = ChapterState(target_state)
        except ValueError:
            return {"status": "error", "message": f"Invalid state: {target_state}"}

        # Find task
        task = next((t for t in self.state.queue if t.chapter_id == chapter_id), None)
        if not task:
            task = Task(chapter_id=chapter_id, state=new_state)
            self.state.queue.append(task)
        
        # Update state
        prev_state = task.state
        task.state = new_state
        task.attempt = 0
        task.last_error = None
        chapter.state = new_state
        
        self.event_logger.log("MANUAL_ROLLBACK", chapter_id, new_state.value, 
                              prev_state=prev_state.value if prev_state else "None")
        
        self._save_state()
        return {"status": "rolled_back", "chapter_id": chapter_id, "new_state": new_state.value}

    def manual_review_chapter(self, chapter_id: str, content: str, human_feedback: str):
        chapter = self.chapters.get(chapter_id)
        if not chapter:
            return {"status": "error", "message": "Chapter not found"}

        clean_content = (content or "").strip()
        if not clean_content:
            return {"status": "error", "message": "Content is required"}

        chapter.content = clean_content
        chapter.word_count = self._count_text_units(clean_content)
        chapter.human_feedback = ""
        chapter.feedback = ((chapter.feedback or "").strip() + "\n\n已保存人工内容，自动流程将继续修复与校验。").strip()
        chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)

        task = next((t for t in self.state.queue if t.chapter_id == chapter_id), None)
        if not task:
            task = Task(chapter_id=chapter_id, state=ChapterState.CRITIQUING_DRAFT)
            self.state.queue.append(task)
        task.state = ChapterState.CRITIQUING_DRAFT
        task.attempt = 0
        task.last_error = None
        task.artifacts["manual_review_mode"] = False
        chapter.state = ChapterState.CRITIQUING_DRAFT

        self.event_logger.log(
            "MANUAL_REVIEW_SAVE",
            chapter_id,
            chapter.state.value,
            content_length=len(clean_content),
            feedback_length=0
        )
        self._save_state()
        return {
            "status": "saved_and_resumed",
            "chapter_id": chapter_id,
            "new_state": chapter.state.value,
            "word_count": chapter.word_count
        }

    def _extract_feedback_highlights(self, feedback: str, limit: int = 6) -> List[str]:
        if not feedback:
            return []
        lines = []
        for raw in str(feedback).splitlines():
            text = raw.strip().lstrip("-•").strip()
            if len(text) < 6:
                continue
            if any(k in text for k in ["失败", "冲突", "问题", "建议", "违规", "不一致", "需要", "未满足"]):
                lines.append(text)
        if not lines:
            chunks = [x.strip() for x in re.split(r"[。；;\n]", str(feedback)) if x.strip()]
            lines = [x for x in chunks if len(x) >= 8]
        deduped = []
        seen = set()
        for item in lines:
            if item not in seen:
                deduped.append(item)
                seen.add(item)
        return deduped[:limit]

    def _recover_state(self):
        """
        Recover from crash: check for tasks that are IN_PROGRESS but have no active worker.
        For MVP, since we are single-threaded, any task in queue that is not COMPLETED/FAILED
        is effectively 'pending' or 'interrupted'.
        We log a recovery event for them.
        """
        if not self.state.queue:
            return

        self._auto_recover_failed_tasks(trigger="startup")
        recovered_count = 0
        for task in self.state.queue:
            # If task was marked as processing (we might need a 'processing' flag in Task, 
            # but currently we just use the queue order). 
            # Simple recovery: Log that we are seeing this task again.
            if task.state not in [ChapterState.COMPLETED, ChapterState.FAILED]:
                self.event_logger.log("RECOVERY_SCAN", task.chapter_id, task.state.value, msg="Task found on startup")
                recovered_count += 1
        
        if recovered_count > 0:
            logger.info(f"Recovered {recovered_count} tasks from persistence.")

    def _get_core_systems(self, novel_id: str):
        """
        Lazy load or create core systems for a specific novel.
        Ensures data isolation per novel.
        """
        if novel_id not in self.context_managers:
            self.context_managers[novel_id] = ContextManager(novel_id)
            self.knowledge_bases[novel_id] = KnowledgeBase(novel_id)
            self.knowledge_graphs[novel_id] = KnowledgeGraph(novel_id)
            self.logic_guards[novel_id] = LogicGuard(self.knowledge_graphs[novel_id])
            
        return (
            self.context_managers[novel_id],
            self.knowledge_bases[novel_id],
            self.knowledge_graphs[novel_id],
            self.logic_guards[novel_id]
        )

    def _load_state(self):
        try:
            if self.storage_path.exists():
                self.state = self.storage.load(self.storage_path, SchedulerState)
                
                # Load chapters
                chapters_path = self.storage_path.parent / "chapters.json"
                if chapters_path.exists():
                     chapter_list = self.storage.load(chapters_path, ChapterList)
                     self.chapters = {c.id: c for c in chapter_list.chapters}

                # Load novels
                novels_path = self.storage_path.parent / "novels.json"
                if novels_path.exists():
                     novel_list = self.storage.load(novels_path, NovelList)
                     self.novels = {n.id: n for n in novel_list.novels}
        except Exception as e:
            logger.error(f"Failed to load state: {e}")

    def _save_state(self):
        try:
            self.storage.save(self.storage_path, self.state)
            
            # Save chapters
            chapters_path = self.storage_path.parent / "chapters.json"
            self.storage.save(chapters_path, ChapterList(chapters=list(self.chapters.values())))

            # Save novels
            novels_path = self.storage_path.parent / "novels.json"
            self.storage.save(novels_path, NovelList(novels=list(self.novels.values())))
        except Exception as e:
            logger.error(f"Failed to save state: {e}")

    def _save_chapter_context_log(
        self,
        novel: Novel,
        chapter: Chapter,
        current_index: int,
        prev_chapter_context: str,
        historical_review_context: str,
        previous_chapter_detail_context: str,
        continuity_context: str,
        long_term_blocks: Dict[str, str],
        story_constraints: str,
        rhythm_guardrails: str,
        todo_context: str,
        knowledge_context: str
    ):
        if current_index <= 0:
            return
        chapters_in_novel = self.get_chapters_by_novel_id(novel.id)
        prev_chapter = chapters_in_novel[current_index - 1] if current_index - 1 < len(chapters_in_novel) else None
        project_dir = Path("projects") / novel.id
        context_dir = project_dir / "context_log"
        context_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "novel_id": novel.id,
            "current_chapter_id": chapter.id,
            "current_chapter_title": chapter.title,
            "previous_chapter_id": prev_chapter.id if prev_chapter else None,
            "previous_chapter_title": prev_chapter.title if prev_chapter else None,
            "generated_at": datetime.now().isoformat(),
            "prev_context": prev_chapter_context,
            "historical_review_context": historical_review_context,
            "previous_chapter_detail_context": previous_chapter_detail_context,
            "continuity_context": continuity_context,
            "long_term_mainline_context": long_term_blocks.get("long_term_mainline_context", ""),
            "long_term_recent_epochs_context": long_term_blocks.get("long_term_recent_epochs_context", ""),
            "story_constraints": story_constraints,
            "rhythm_guardrails": rhythm_guardrails,
            "todo_context": todo_context,
            "knowledge_context": knowledge_context
        }
        path = context_dir / f"{chapter.title.replace(' ', '')}_{chapter.id}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

    def add_novel(self, novel: Novel):
        if novel.completion_gate_base_total is None:
            novel.completion_gate_base_total = int(novel.total_chapters)
        self.novels[novel.id] = novel
        self._save_state()
        logger.info(f"Added novel {novel.id}")
        
        # Ensure project structure
        project_dir = Path("projects") / novel.id
        (project_dir / "00_config").mkdir(parents=True, exist_ok=True)
        (project_dir / "01_knowledge_base").mkdir(parents=True, exist_ok=True)
        (project_dir / "02_runtime_state").mkdir(parents=True, exist_ok=True)
        (project_dir / "03_workflow").mkdir(parents=True, exist_ok=True)
        (project_dir / "04_dist").mkdir(parents=True, exist_ok=True)
        (project_dir / "05_final_audit").mkdir(parents=True, exist_ok=True)
        (project_dir / "context_log").mkdir(parents=True, exist_ok=True)
        
        # Save novel config
        with open(project_dir / "00_config" / "novel.json", "w", encoding="utf-8") as f:
            f.write(novel.model_dump_json(indent=2))

        # Run Market Research (Async simulation)
        try:
            logger.info(f"Running Market Research for {novel.title} ({novel.genre})...")
            research_topic = novel.genre
            if novel.initial_prompt:
                research_topic = f"{novel.genre}\n创作意图：{novel.initial_prompt}"
            report = self.market_researcher.generate_market_report(research_topic)
            # Save report to KnowledgeBase
            _, kb, _, _ = self._get_core_systems(novel.id)
            report_path = kb.novel_dir / "market_report.json"
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)
            logger.info(f"Market Report saved for {novel.id}")
            
            # Run Showrunner (World & Character Design)
            logger.info(f"Running Showrunner for {novel.title}...")
            world_setting = self.showrunner.generate_world_setting(
                genre=novel.genre,
                market_report=report,
                creative_brief=novel.initial_prompt or "",
                genre_tags=novel.genre_tags,
                source_title=novel.source_title or novel.title
            )
            kb.set_world_setting(world_setting)
            
            characters = self.showrunner.generate_characters(
                novel.genre,
                world_setting,
                report,
                creative_brief=novel.initial_prompt or "",
                source_title=novel.source_title or novel.title
            )
            for char in characters:
                kb.add_character(char)
            self._ensure_anchor_characters(novel, kb)
            logger.info(f"Generated {len(characters)} characters and world setting for {novel.id}")
            
        except Exception as e:
            logger.error(f"Initialization (Market/Showrunner) failed: {e}")

    def delete_novel(self, novel_id: str):
        if novel_id in self.novels:
            del self.novels[novel_id]
            # Also remove associated chapters
            chapters_to_remove = [cid for cid, c in self.chapters.items() if c.novel_id == novel_id]
            for cid in chapters_to_remove:
                del self.chapters[cid]
            
            # Remove tasks from queue related to this novel's chapters
            self.state.queue = [t for t in self.state.queue if t.chapter_id not in chapters_to_remove]

            if novel_id in self.context_managers:
                del self.context_managers[novel_id]
            if novel_id in self.knowledge_bases:
                del self.knowledge_bases[novel_id]
            if novel_id in self.knowledge_graphs:
                del self.knowledge_graphs[novel_id]
            if novel_id in self.logic_guards:
                del self.logic_guards[novel_id]

            project_dir = Path("projects") / novel_id
            if project_dir.exists():
                try:
                    shutil.rmtree(project_dir)
                    logger.info(f"Deleted project directory for novel {novel_id}: {project_dir}")
                except Exception as e:
                    logger.error(f"Failed to delete project directory {project_dir}: {e}")
            
            self._save_state()
            logger.info(f"Deleted novel {novel_id} and associated data")

    def regenerate_world_setting(self, novel_id: str) -> Dict[str, Any]:
        novel = self.novels.get(novel_id)
        if not novel:
            return {"status": "error", "message": "Novel not found"}
        _, kb, _, _ = self._get_core_systems(novel_id)
        try:
            research_topic = novel.genre
            if novel.initial_prompt:
                research_topic = f"{novel.genre}\n创作意图：{novel.initial_prompt}"
            report = self.market_researcher.generate_market_report(research_topic)
            report_path = kb.novel_dir / "market_report.json"
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump(report, f, ensure_ascii=False, indent=2)

            world_setting = self.showrunner.generate_world_setting(
                genre=novel.genre,
                market_report=report,
                creative_brief=novel.initial_prompt or "",
                genre_tags=novel.genre_tags,
                source_title=novel.source_title or novel.title
            )
            kb.set_world_setting(world_setting)
            return {
                "status": "ok",
                "novel_id": novel_id,
                "world_id": world_setting.world_id,
                "world_name": world_setting.world_name,
                "world_type": world_setting.world_type
            }
        except Exception as e:
            logger.error(f"Regenerate world setting failed: {e}")
            return {"status": "error", "message": str(e)}

    def enhance_creation_brief(self, title: str, genre: str, user_prompt: str) -> Dict[str, Any]:
        safe_title = (title or "").strip()
        safe_genre = (genre or "").strip() or "通用"
        safe_prompt = (user_prompt or "").strip()
        base_prompt = (
            f"创作要求：围绕小说《{safe_title}》与题材「{safe_genre}」进行策划。"
            "仅输出写作要求，不输出具体剧情内容。"
            "需覆盖核心冲突设计、人物成长方向、前三章钩子机制、连载节奏与商业化卖点。"
        )
        if safe_prompt:
            base_prompt = (
                f"创作要求：以小说《{safe_title}》和题材「{safe_genre}」为边界。"
                f"用户原始输入：{safe_prompt}。"
                "请在保留用户输入方向的前提下，补全世界观约束、人物动机框架、首章钩子标准与连载策略。"
                "仅描述要求，不给出剧情正文、角色姓名、具体事件走向。"
            )
        system_prompt = (
            "你是资深网文策划编辑。请在保留用户原意的前提下扩写创作要求，"
            "补充可执行细节，提升市场适配度与连载张力。"
            "严格禁止输出具体剧情、角色姓名、章节事件、对白或场景描写。"
            "输出必须是 JSON。"
        )
        prompt = f"""书名：{safe_title}
题材：{safe_genre}
用户原始输入：{safe_prompt if safe_prompt else "（无）"}
基础意图：{base_prompt}

请输出：
{{
  "enhanced_prompt": "扩写后的创作要求，至少260字，只包含要求与标准，不包含具体剧情",
  "summary_points": ["要求要点1", "要求要点2", "要求要点3", "要求要点4"]
}}
"""
        try:
            raw = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            enhanced_prompt = data.get("enhanced_prompt", "").strip() or base_prompt
            summary_points = data.get("summary_points", [])
            if not isinstance(summary_points, list):
                summary_points = []
            return {
                "enhanced_prompt": enhanced_prompt,
                "summary_points": summary_points,
                "base_prompt": base_prompt
            }
        except Exception:
            return {
                "enhanced_prompt": base_prompt,
                "summary_points": [],
                "base_prompt": base_prompt
            }

    def suggest_titles(self, title_hint: str, genre: str) -> Dict[str, Any]:
        hint = (title_hint or "").strip()
        safe_genre = (genre or "").strip() or "通用"
        if not hint:
            return {"candidates": [], "reasoning": "缺少书名提示词"}
        prompt = f"""根据用户提示词与题材，生成多个真正可用的书名候选。
要求：
1. 不要把用户整句原样放进前缀。
2. 每个书名 4-20 字，避免过长或口号化。
3. 强调记忆点、冲突感、画面感或反差感，拒绝平淡词组。
4. 同时覆盖两类风格：高点击爆款向 + 有创意辨识度向。
5. 返回 8 个不重复书名，并按吸引力排序。
6. 禁止输出模板化名字。
7.模仿天才作者去书名习惯

提示词：{hint}
题材：{safe_genre}

输出 JSON：
{{
  "candidates": ["书名1", "书名2", "书名3", "书名4", "书名5", "书名6", "书名7", "书名8"],
  "reasoning": "命名策略简述"
}}
"""
        try:
            system_prompt = """你是顶级网文命名总监，擅长把模糊创意转成抓眼球书名。
命名原则：
- 第一眼抓人：优先冲突、反差、悬念、身份错位、情绪张力。
- 第二眼记住：措辞凝练，读起来有节拍感，避免泛化词和空泛抒情。
- 商业友好：兼顾平台点击率与传播性，避免生僻难检索词。
- 题材对齐：不跑题，不混入与题材无关的世界观词汇。
输出必须是 JSON，不要附加解释。"""
            raw = self.llm.generate(prompt=prompt, system_prompt=system_prompt, temperature=1.15)
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            candidates = data.get("candidates", [])
            if not isinstance(candidates, list):
                candidates = []
            cleaned = []
            for c in candidates:
                name = str(c).strip()
                if not name:
                    continue
                if len(name) > 20:
                    continue
                if name not in cleaned:
                    cleaned.append(name)
            if not cleaned:
                cleaned = [hint[:12]]
            return {
                "candidates": cleaned[:8],
                "reasoning": data.get("reasoning", "")
            }
        except Exception:
            return {
                "candidates": [hint[:12]],
                "reasoning": "fallback"
            }

    def get_novels(self) -> List[Novel]:
        changed = False
        for novel in self.novels.values():
            if self._refresh_novel_completion_status(novel.id):
                changed = True
        if changed:
            self._save_state()
        return list(self.novels.values())

    def get_chapters_by_novel_id(self, novel_id: str) -> List[Chapter]:
        return [c for c in self.chapters.values() if c.novel_id == novel_id]

    def _sort_chapters(self, chapters: List[Chapter]) -> List[Chapter]:
        def chapter_order(chapter: Chapter):
            match = re.search(r"第\s*(\d+)\s*章", chapter.title or "")
            if match:
                return (0, int(match.group(1)))
            return (1, chapter.title or "", chapter.id)
        return sorted(chapters, key=chapter_order)

    def _get_project_dir(self, novel_id: str) -> Path:
        project_dir = Path("projects") / novel_id
        (project_dir / "05_final_audit").mkdir(parents=True, exist_ok=True)
        return project_dir

    def _build_chapter_cards_for_final_audit(self, chapters: List[Chapter]) -> List[Dict[str, Any]]:
        cards: List[Dict[str, Any]] = []
        for chapter in self._sort_chapters(chapters):
            content = str(chapter.content or "")
            head = content[:600]
            tail = content[-600:] if len(content) > 600 else ""
            summary = (head + ("\n...\n" + tail if tail else "")).strip()
            sentences = [x.strip() for x in re.split(r"[。！？\n]", content) if x.strip()]
            key_events = sentences[:3]
            unresolved_clues = [s for s in sentences if any(k in s for k in ["伏笔", "线索", "悬念", "未解", "疑点"])][:3]
            cards.append(
                {
                    "chapter_id": chapter.id,
                    "title": chapter.title,
                    "summary": summary,
                    "key_events": key_events,
                    "unresolved_clues": unresolved_clues,
                    "word_count": chapter.word_count
                }
            )
        return cards

    def _severity_rank(self, severity: str) -> int:
        mapping = {"critical": 0, "blocking_major": 1, "non_blocking_major": 2, "minor": 3}
        return mapping.get(str(severity or "minor"), 3)

    def _chapter_map_snapshot(self, chapters: List[Chapter]) -> Dict[str, Dict[str, str]]:
        snapshot: Dict[str, Dict[str, str]] = {}
        for chapter in chapters:
            snapshot[chapter.id] = {
                "title": chapter.title,
                "content": chapter.content or ""
            }
        return snapshot

    def _to_novel_text(self, chapters: List[Chapter]) -> str:
        parts = []
        for chapter in self._sort_chapters(chapters):
            parts.append(f"## {chapter.title}\n{chapter.content or ''}\n")
        return "\n".join(parts).strip() + "\n"

    def _snapshot_to_text(self, snapshot: Dict[str, Dict[str, str]]) -> str:
        items = []
        for chapter_id, item in snapshot.items():
            items.append(
                {
                    "chapter_id": chapter_id,
                    "title": item.get("title", ""),
                    "content": item.get("content", "")
                }
            )
        def sort_key(item: Dict[str, str]):
            match = re.search(r"第\s*(\d+)\s*章", item.get("title", ""))
            if match:
                return (0, int(match.group(1)))
            return (1, item.get("title", ""), item.get("chapter_id", ""))
        ordered = sorted(items, key=sort_key)
        parts = [f"## {item.get('title', '')}\n{item.get('content', '')}\n" for item in ordered]
        return "\n".join(parts).strip() + "\n"

    def run_novel_final_audit(
        self,
        novel_id: str,
        apply_fixes: bool = True,
        max_issue_attempts: int = 2,
        heuristic_only: bool = False
    ) -> Dict[str, Any]:
        novel = self.novels.get(novel_id)
        if not novel:
            return {"status": "error", "message": "Novel not found"}
        chapters = self._sort_chapters(self.get_chapters_by_novel_id(novel_id))
        if not chapters:
            return {"status": "error", "message": "No chapters found"}
        before_snapshot = self._chapter_map_snapshot(chapters)
        chapter_cards = self._build_chapter_cards_for_final_audit(chapters)
        audit_result = self.novel_final_audit.run(
            {
                "novel_title": novel.title,
                "novel_genre": novel.genre,
                "chapter_cards": chapter_cards,
                "max_issues": 24,
                "heuristic_only": heuristic_only
            }
        )
        issues = [x for x in audit_result.get("issues", []) if isinstance(x, dict)]
        issue_lookup = {str(item.get("issue_id")): item for item in issues if item.get("issue_id")}
        ordered_issues = sorted(issues, key=lambda x: (self._severity_rank(str(x.get("severity", ""))), str(x.get("issue_id", ""))))
        if audit_result.get("execution_plan"):
            planned = []
            for key in audit_result.get("execution_plan", []):
                hit = issue_lookup.get(str(key))
                if hit:
                    planned.append(hit)
            for issue in ordered_issues:
                if issue not in planned:
                    planned.append(issue)
            ordered_issues = planned
        fix_logs: List[Dict[str, Any]] = []
        if apply_fixes:
            for issue in ordered_issues:
                issue_id = str(issue.get("issue_id", ""))
                target_ids = [x for x in issue.get("chapter_ids", []) if x in self.chapters]
                if not target_ids:
                    issue["status"] = "deferred"
                    issue["block_reason"] = "missing_target_chapter"
                    fix_logs.append({"issue_id": issue_id, "status": issue["status"]})
                    continue
                fixed = False
                for _ in range(max_issue_attempts):
                    issue["attempts"] = int(issue.get("attempts", 0)) + 1
                    any_revised = False
                    for chapter_id in target_ids:
                        chapter = self.chapters.get(chapter_id)
                        if not chapter:
                            continue
                        revised = self._attempt_targeted_revision(
                            chapter=chapter,
                            novel=novel,
                            issue_type=f"全书终审问题:{issue.get('type', 'style')}",
                            issues=[issue.get("title", ""), issue.get("evidence", ""), issue.get("rewrite_hint", "")],
                            max_issue_count=3,
                            strategy="bridge_patch"
                        )
                        any_revised = any_revised or revised
                    if any_revised:
                        fixed = True
                        break
                issue["status"] = "fixed" if fixed else "blocked"
                if not fixed:
                    issue["block_reason"] = "max_attempts_exhausted"
                fix_logs.append({"issue_id": issue_id, "status": issue["status"], "attempts": issue.get("attempts", 0)})
        chapters_after = self._sort_chapters(self.get_chapters_by_novel_id(novel_id))
        after_snapshot = self._chapter_map_snapshot(chapters_after)
        changed_ids = [cid for cid in after_snapshot.keys() if before_snapshot.get(cid, {}).get("content", "") != after_snapshot.get(cid, {}).get("content", "")]
        report = {
            "status": "ok",
            "novel_id": novel_id,
            "novel_title": novel.title,
            "generated_at": datetime.now().isoformat(),
            "apply_fixes": apply_fixes,
            "heuristic_only": heuristic_only,
            "summary": audit_result.get("novel_summary", ""),
            "quality_score_before": int(audit_result.get("quality_score_before", 0) or 0),
            "risk_summary": audit_result.get("risk_summary", ""),
            "issues_total": len(issues),
            "issues_fixed": len([x for x in issues if x.get("status") == "fixed"]),
            "issues_blocked": len([x for x in issues if x.get("status") == "blocked"]),
            "issues_deferred": len([x for x in issues if x.get("status") == "deferred"]),
            "issues": issues,
            "fix_logs": fix_logs,
            "changed_chapter_ids": changed_ids,
            "before_snapshot": before_snapshot,
            "after_snapshot": after_snapshot
        }
        project_dir = self._get_project_dir(novel_id)
        audit_dir = project_dir / "05_final_audit"
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        report_path = audit_dir / f"{stamp}_report.json"
        latest_path = audit_dir / "latest_report.json"
        before_path = audit_dir / f"{stamp}_before.txt"
        after_path = audit_dir / f"{stamp}_after.txt"
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        with open(latest_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        with open(before_path, "w", encoding="utf-8") as f:
            f.write(self._snapshot_to_text(before_snapshot))
        with open(after_path, "w", encoding="utf-8") as f:
            f.write(self._to_novel_text(chapters_after))
        self.event_logger.log(
            "NOVEL_FINAL_AUDIT_COMPLETED",
            "system",
            "completed",
            novel_id=novel_id,
            issues_total=report["issues_total"],
            issues_fixed=report["issues_fixed"],
            changed_chapter_count=len(changed_ids)
        )
        self._save_state()
        return report

    def run_completion_gate_scan(self, novel_id: str) -> Dict[str, Any]:
        novel = self.novels.get(novel_id)
        if not novel:
            return {"status": "error", "message": "Novel not found"}
        chapters = self.get_chapters_by_novel_id(novel_id)
        if not chapters:
            return {"status": "error", "message": "No chapters found"}
        result = self._run_completion_gate_scan(novel, chapters)
        result["status"] = "ok"
        result["novel_id"] = novel_id
        result["total_chapters"] = novel.total_chapters
        result["current_chapters"] = len(chapters)
        return result

    def get_latest_novel_final_audit_report(self, novel_id: str) -> Dict[str, Any]:
        if novel_id not in self.novels:
            return {"status": "error", "message": "Novel not found"}
        project_dir = self._get_project_dir(novel_id)
        latest_path = project_dir / "05_final_audit" / "latest_report.json"
        if not latest_path.exists():
            return {"status": "error", "message": "Final audit report not found"}
        with open(latest_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data

    def add_chapter(self, chapter: Chapter):
        if chapter.novel_id not in self.novels:
            logger.warning(f"Adding chapter {chapter.id} for unknown novel {chapter.novel_id}")
        
        self.chapters[chapter.id] = chapter
        task = Task(chapter_id=chapter.id, state=chapter.state)
        self.state.queue.append(task)
        self._save_state()
        logger.info(f"Added chapter {chapter.id} to queue")

    def start(self):
        if self.scheduler_thread and self.scheduler_thread.is_alive():
            logger.info("Scheduler is already running")
            return
        
        self.state.running = True
        self.scheduler_thread = threading.Thread(target=self.run, daemon=True)
        self.scheduler_thread.start()
        self._save_state()
        logger.info("Scheduler started in background thread")

    def stop(self):
        if not self.state.running:
            logger.info("Scheduler is not running")
            return
            
        self.state.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
            self.scheduler_thread = None
        logger.info("Scheduler stopped")
        self._save_state()

    def run(self):
        
        try:
            while self.state.running:
                self._auto_recover_failed_tasks(trigger="runtime")
                # Process queue
                pending_tasks = [t for t in self.state.queue if t.state not in [ChapterState.COMPLETED, ChapterState.FAILED]]
                
                if not pending_tasks:
                    # logger.info("No pending tasks. Waiting...")
                    time.sleep(2)
                    continue

                for task in pending_tasks:
                    # Check if the novel is paused
                    chapter = self.chapters.get(task.chapter_id)
                    if not chapter:
                        continue
                    
                    novel = self.novels.get(chapter.novel_id)
                    if novel and novel.status == "paused":
                        # Skip this task if novel is paused
                        continue

                    self.state.active_chapter_id = task.chapter_id
                    try:
                        self.process_task(task)
                        
                        # Save Workflow Artifacts (as per project structure)
                        project_dir = Path("projects") / novel.id
                        artifact_dir = project_dir / "03_workflow"
                        artifact_path = artifact_dir / f"{chapter.id}_{task.state.value}.json"
                        with open(artifact_path, 'w', encoding='utf-8') as f:
                            json.dump({
                                "chapter_id": chapter.id,
                                "state": task.state.value,
                                "content": chapter.content,
                                "outline": chapter.outline,
                                "feedback": chapter.feedback,
                                "human_feedback": chapter.human_feedback,
                                "review_highlights": chapter.review_highlights,
                                "timestamp": datetime.now().isoformat()
                            }, f, ensure_ascii=False, indent=2)

                    except Exception as e:
                        logger.error(f"Error processing task {task.chapter_id}: {e}")
                        task.attempt += 1
                        task.last_error = str(e)
                        if task.attempt >= task.max_attempts:
                            logger.error(f"Task {task.chapter_id} failed after {task.max_attempts} attempts")
                            self.transition(task, {"status": "failed", "error": str(e)})
                        else:
                            logger.info(f"Retrying task {task.chapter_id} (attempt {task.attempt})")
                            time.sleep(1) # Simple backoff
                    
                    self.state.last_heartbeat = datetime.now()
                    self._save_state()
                
                time.sleep(1)
        except KeyboardInterrupt:
            logger.info("Scheduler stopped by user")
        finally:
            self.state.running = False
            self.state.active_chapter_id = None
            self._save_state()

    def pause_novel(self, novel_id: str):
        if novel_id in self.novels:
            self.novels[novel_id].status = "paused"
            self._save_state()
            logger.info(f"Paused novel {novel_id}")

    def resume_novel(self, novel_id: str):
        if novel_id in self.novels:
            self.novels[novel_id].status = "ongoing"
            self._save_state()
            logger.info(f"Resumed novel {novel_id}")

    def _extract_author_temperature_strategy(self, novel: Novel) -> Dict[str, Any]:
        author_profile = novel.author_profile if isinstance(novel.author_profile, dict) else {}
        strategy = author_profile.get("temperature_strategy")
        return strategy if isinstance(strategy, dict) else {}

    def _extract_author_style_context(self, novel: Novel) -> Dict[str, str]:
        author_profile = novel.author_profile if isinstance(novel.author_profile, dict) else {}
        prompt_blocks = author_profile.get("prompt_blocks") if isinstance(author_profile.get("prompt_blocks"), dict) else {}
        narrative_patterns = author_profile.get("narrative_patterns") if isinstance(author_profile.get("narrative_patterns"), dict) else {}
        lexicon_policy = author_profile.get("lexicon_policy") if isinstance(author_profile.get("lexicon_policy"), dict) else {}
        description = str(author_profile.get("description", "") or "")
        return {
            "author_style_description": description,
            "planner_style_block": str(prompt_blocks.get("planner_style_block", "") or ""),
            "writer_style_block": str(prompt_blocks.get("writer_style_block", "") or ""),
            "revision_style_block": str(prompt_blocks.get("revision_style_block", "") or ""),
            "author_narrative_patterns": json.dumps(narrative_patterns, ensure_ascii=False) if narrative_patterns else "",
            "author_lexicon_policy": json.dumps(lexicon_policy, ensure_ascii=False) if lexicon_policy else "",
        }

    def _resolve_stage_temperature(
        self,
        novel: Novel,
        stage: str,
        default_value: float,
        clamp_range: Tuple[float, float]
    ) -> Dict[str, Any]:
        strategy = self._extract_author_temperature_strategy(novel)
        lo, hi = clamp_range
        source = "default"
        raw_value = strategy.get(stage)
        if isinstance(raw_value, (int, float)):
            source = "template"
            candidate = float(raw_value)
        else:
            candidate = float(default_value)
        effective = max(lo, min(hi, candidate))
        return {
            "stage": stage,
            "effective": effective,
            "raw": candidate,
            "source": source,
            "clamped": abs(effective - candidate) > 1e-9,
            "range": [lo, hi]
        }

    def _record_temperature_trace(self, task: Task, chapter: Chapter, resolved: Dict[str, Any]) -> None:
        trace = task.artifacts.setdefault("temperature_trace", {})
        stage = str(resolved.get("stage", "unknown"))
        trace[stage] = {
            "effective": float(resolved.get("effective", 0.0)),
            "raw": float(resolved.get("raw", 0.0)),
            "source": str(resolved.get("source", "default")),
            "clamped": bool(resolved.get("clamped", False)),
            "range": resolved.get("range", []),
            "updated_at": datetime.now().isoformat()
        }
        self.event_logger.log(
            "TEMPERATURE_APPLIED",
            chapter.id,
            task.state.value,
            stage=stage,
            source=trace[stage]["source"],
            raw=trace[stage]["raw"],
            effective=trace[stage]["effective"],
            clamped=trace[stage]["clamped"]
        )

    def process_task(self, task: Task):
        chapter = self.chapters.get(task.chapter_id)
        if not chapter:
            logger.error(f"Chapter {task.chapter_id} not found")
            return
            
        novel = self.novels.get(chapter.novel_id)
        if not novel:
            logger.error(f"Novel {chapter.novel_id} not found")
            return

        # Log State Entry
        self.event_logger.log("STATE_ENTER", task.chapter_id, task.state.value)

        # Get Core Systems for this novel
        ctx_mgr, kb, kg, logic_guard = self._get_core_systems(novel.id)

        # Get previous chapter context (Legacy + New Context Manager)
        # We still use the simple prev_chapter logic for now as a fallback/immediate context
        prev_chapter_context = ""
        chapters_in_novel = self.get_chapters_by_novel_id(novel.id)
        current_index = -1
        for i, c in enumerate(chapters_in_novel):
            if c.id == chapter.id:
                current_index = i
                break
        
        if current_index > 0:
            prev_chapter = chapters_in_novel[current_index - 1]
            prev_outline = prev_chapter.outline or ""
            prev_tail = self._extract_tail_context(prev_chapter.content, char_limit=1400, min_chars=1000)
            prev_chapter_context = (
                f"前情提要（{prev_chapter.title}）大纲：\n{prev_outline}\n\n"
                f"上一章结尾片段（必须自然衔接）：\n{prev_tail}\n\n"
            )
        historical_review_context = self._build_historical_review_context(chapters_in_novel, current_index, ctx_mgr)
        previous_chapter_detail_context = self._build_previous_chapter_detail_context(chapters_in_novel, current_index)
        continuity_context = self._build_continuity_context(chapters_in_novel, current_index, ctx_mgr)
        long_term_blocks = ctx_mgr.get_long_term_context_blocks(max_epochs=2, max_chars=2200)
        author_style_context = self._extract_author_style_context(novel)

        # Retrieve Knowledge (RAG)
        search_query = (
            f"{novel.genre}\n"
            f"{novel.initial_prompt or ''}\n"
            f"{chapter.title}\n"
            f"{(chapter.outline or '')[:500]}\n"
            f"{prev_chapter_context[:300]}"
        )
        knowledge_context = kb.search(search_query)
        if (not knowledge_context) and kb.world_setting:
            world = kb.world_setting
            knowledge_context = (
                f"世界观：{world.world_name}（{world.world_type}）\n"
                f"核心法则：{json.dumps(world.core_rules, ensure_ascii=False)}\n"
                f"地理：{json.dumps(world.geography, ensure_ascii=False)}\n"
                f"势力：{json.dumps(world.factions, ensure_ascii=False)}\n"
                f"历史：{json.dumps(world.history, ensure_ascii=False)}"
            )
        
        # Retrieve Open Todos
        todos = ctx_mgr.get_open_todos()
        todo_context = "\n".join([f"- {t.description} (Priority: {t.priority})" for t in todos])

        # Retrieve Market Report
        market_trends = ""
        report_path = kb.novel_dir / "market_report.json"
        if report_path.exists():
            try:
                with open(report_path, 'r', encoding='utf-8') as f:
                    report = json.load(f)
                    market_trends = f"市场趋势参考：\n热门元素：{', '.join(report.get('hot_elements', []))}\n读者偏好：{report.get('audience_preferences', '')}\n"
            except:
                pass
        story_constraints = self._build_story_constraints(novel, kb)
        rhythm_guardrails = self._build_rhythm_guardrails(chapter, novel, current_index)
        self._save_chapter_context_log(
            novel=novel,
            chapter=chapter,
            current_index=current_index,
            prev_chapter_context=prev_chapter_context,
            historical_review_context=historical_review_context,
            previous_chapter_detail_context=previous_chapter_detail_context,
            continuity_context=continuity_context,
            long_term_blocks=long_term_blocks,
            story_constraints=story_constraints,
            rhythm_guardrails=rhythm_guardrails,
            todo_context=todo_context,
            knowledge_context=knowledge_context
        )

        logger.info(f"Processing task {task.chapter_id} in state {task.state}")
        
        # Checkpoint before execution
        self.checkpoint_manager.save_checkpoint(chapter.id, chapter.state, chapter.model_dump())

        if task.state == ChapterState.PENDING:
            self.transition(task, {"status": "success", "next_state": ChapterState.OUTLINING})
        
        if task.state == ChapterState.OUTLINING:
            creative_brief = novel.initial_prompt or ""
            outline_temp = self._resolve_stage_temperature(
                novel=novel,
                stage="outlining",
                default_value=getattr(self, "outline_temperature", 0.45),
                clamp_range=(0.35, 0.55)
            )
            self._record_temperature_trace(task=task, chapter=chapter, resolved=outline_temp)
            context = {
                "topic": chapter.title,
                "novel_title": novel.title,
                "novel_genre": novel.genre,
                "creative_brief": creative_brief,
                "prev_context": prev_chapter_context,
                "knowledge_context": knowledge_context,
                "hard_constraints": story_constraints,
                "historical_review_context": historical_review_context,
                "previous_chapter_detail_context": previous_chapter_detail_context,
                "long_term_mainline_context": long_term_blocks.get("long_term_mainline_context", ""),
                "long_term_recent_epochs_context": long_term_blocks.get("long_term_recent_epochs_context", ""),
                "continuity_context": continuity_context,
                "rhythm_guardrails": rhythm_guardrails,
                "todo_context": todo_context,
                "market_trends": market_trends,
                "temperature": outline_temp["effective"],
                "author_style_description": author_style_context.get("author_style_description", ""),
                "planner_style_block": author_style_context.get("planner_style_block", ""),
                "author_narrative_patterns": author_style_context.get("author_narrative_patterns", ""),
                "author_lexicon_policy": author_style_context.get("author_lexicon_policy", "")
            }
            result = self.planner.run(context)
            chapter.outline = result.get("outline")
            self.transition(task, {"status": "success", "next_state": ChapterState.CRITIQUING_PLAN})
            
        if task.state == ChapterState.CRITIQUING_PLAN:
            context = {
                "content": chapter.outline,
                "criteria": "structure, clarity, completeness, adherence to genre",
                "human_feedback": chapter.human_feedback or ""
            }
            result = self.critic.run(context)
            chapter.feedback = result.get("feedback")
            chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
            if result.get("passed"):
                task.artifacts["plan_review_round"] = 0
                chapter.review_highlights = []
                self.transition(task, {"status": "success", "next_state": ChapterState.DRAFTING})
            else:
                review_round = int(task.artifacts.get("plan_review_round", 0)) + 1
                task.artifacts["plan_review_round"] = review_round
                logger.info(f"Plan critique failed: {chapter.feedback}")
                if review_round >= 5:
                    chapter.feedback = f"{chapter.feedback}\n\n已达到大纲评审上限，自动继续到正文阶段。"
                    task.artifacts["plan_review_round"] = 0
                    self.transition(task, {"status": "success", "next_state": ChapterState.DRAFTING})
                else:
                    self.transition(task, {"status": "retry", "next_state": ChapterState.OUTLINING})

        if task.state == ChapterState.DRAFTING:
            target_words = self._calculate_story_size(chapter, novel, prev_chapter_context, chapter.outline or "")
            task.artifacts["target_word_count"] = target_words
            creative_brief = novel.initial_prompt or ""
            draft_temp = self._resolve_stage_temperature(
                novel=novel,
                stage="drafting",
                default_value=getattr(self, "draft_temperature", 0.85),
                clamp_range=(0.75, 0.95)
            )
            self._record_temperature_trace(task=task, chapter=chapter, resolved=draft_temp)
            context = {
                "topic": chapter.title, 
                "outline": chapter.outline,
                "target_word_count": target_words,
                "novel_title": novel.title,
                "novel_genre": novel.genre,
                "creative_brief": creative_brief,
                "prev_context": prev_chapter_context,
                "knowledge_context": knowledge_context,
                "hard_constraints": story_constraints,
                "historical_review_context": historical_review_context,
                "previous_chapter_detail_context": previous_chapter_detail_context,
                "long_term_mainline_context": long_term_blocks.get("long_term_mainline_context", ""),
                "long_term_recent_epochs_context": long_term_blocks.get("long_term_recent_epochs_context", ""),
                "continuity_context": continuity_context,
                "rhythm_guardrails": rhythm_guardrails,
                "todo_context": todo_context,
                "human_feedback": chapter.human_feedback or "",
                "temperature": draft_temp["effective"],
                "author_style_description": author_style_context.get("author_style_description", ""),
                "writer_style_block": author_style_context.get("writer_style_block", ""),
                "author_narrative_patterns": author_style_context.get("author_narrative_patterns", ""),
                "author_lexicon_policy": author_style_context.get("author_lexicon_policy", ""),
            }
            result = self.writer.run(context)
            chapter.content = result.get("content")
            chapter.word_count = self._count_text_units(chapter.content)
            if chapter.word_count < int(target_words * 0.85):
                expand_prompt = (
                    f"请将下面章节正文在不改剧情主线的前提下扩写到至少 {target_words} 字。"
                    "增加环境细节、人物动作、心理活动和冲突推进，保持文风一致。\n\n"
                    f"章节标题：{chapter.title}\n"
                    f"当前正文：\n{chapter.content}\n\n"
                    "请输出扩写后的完整正文。"
                )
                expanded = self.llm.generate(
                    prompt=expand_prompt,
                    system_prompt=f"你正在创作《{novel.title}》，题材：{novel.genre}。",
                    temperature=draft_temp["effective"]
                )
                if expanded:
                    chapter.content = expanded
                    chapter.word_count = self._count_text_units(chapter.content)

            involved_entities = list(kg.entities.keys())
            logic_result = logic_guard.check_consistency(chapter.content, involved_entities)
            if not logic_result.get('passed', True):
                logger.warning(f"Draft quick logic warning: {logic_result.get('conflicts', [])}")
                chapter.feedback = (
                    (chapter.feedback or "") +
                    f"\n逻辑预警（不阻断）: {logic_result.get('conflicts', [])}"
                )
            self.transition(task, {"status": "success", "next_state": ChapterState.CRITIQUING_DRAFT})
            
        if task.state == ChapterState.CRITIQUING_DRAFT:
            context = {
                "content": chapter.content,
                "criteria": "coherence, style, grammar, word count",
                "human_feedback": chapter.human_feedback or ""
            }
            result = self.critic.run(context)
            chapter.feedback = result.get("feedback")
            chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
            if result.get("passed"):
                task.artifacts["draft_review_round"] = 0
                chapter.review_highlights = []
                self.transition(task, {"status": "success", "next_state": ChapterState.LOGIC_VERIFYING})
            else:
                review_round = int(task.artifacts.get("draft_review_round", 0)) + 1
                task.artifacts["draft_review_round"] = review_round
                logger.info(f"Draft critique failed: {chapter.feedback}")
                if review_round >= 5:
                    chapter.feedback = f"{chapter.feedback}\n\n已达到正文评审上限，自动进入后续校验阶段。"
                    task.artifacts["draft_review_round"] = 0
                    self.transition(task, {"status": "success", "next_state": ChapterState.LOGIC_VERIFYING})
                else:
                    revised = self._attempt_targeted_revision(
                        chapter=chapter,
                        novel=novel,
                        issue_type="正文评审修订",
                        issues=[chapter.feedback],
                        max_issue_count=6,
                        human_feedback=chapter.human_feedback or "",
                        task=task
                    )
                    if revised:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.CRITIQUING_DRAFT})
                    else:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.DRAFTING})

        if task.state == ChapterState.LOGIC_VERIFYING:
            involved_entities = list(kg.entities.keys())
            logic_result = logic_guard.check_consistency(chapter.content, involved_entities)
            quality_scan = self._run_story_quality_scan(
                chapter=chapter,
                novel=novel,
                prev_context=prev_chapter_context,
                continuity_context=continuity_context,
                hard_constraints=story_constraints
            )
            critical_story_issues = quality_scan.get("critical", [])
            blocking_major_story_issues = quality_scan.get("blocking_major", [])
            non_blocking_major_story_issues = quality_scan.get("non_blocking_major", [])
            minor_story_issues = quality_scan.get("minor", [])
            scan_error = bool(quality_scan.get("scan_error", False))
            scan_error_code = quality_scan.get("error_code")
            if critical_story_issues or blocking_major_story_issues or non_blocking_major_story_issues or scan_error:
                chapter.feedback = (chapter.feedback or "") + (
                    f"\n连续性与节奏问题: critical={critical_story_issues}, "
                    f"blocking_major={blocking_major_story_issues}, "
                    f"non_blocking_major={non_blocking_major_story_issues}, "
                    f"scan_error={scan_error}, error_code={scan_error_code}"
                )
            if minor_story_issues:
                chapter.feedback = (chapter.feedback or "") + f"\n连续性轻微问题: {minor_story_issues}"

            logger.info("Running Fact Checker...")
            fact_result = self.fact_checker.run({"content": chapter.content})
            fact_issues = fact_result.get("issues", [])
            if fact_issues:
                chapter.feedback = (chapter.feedback or "") + f"\n事实核查问题: {fact_issues}"

            if self._can_pass_logic_gate(
                logic_passed=bool(logic_result.get('passed')),
                critical_story_issues=critical_story_issues,
                blocking_major_story_issues=blocking_major_story_issues,
                scan_error=scan_error
            ):
                prior_total_round = int(task.artifacts.get("auto_repair_total_round", 0))
                if prior_total_round > 0:
                    self.event_logger.log(
                        "AUTO_REPAIR_CONVERGED",
                        task.chapter_id,
                        task.state.value,
                        total_round=prior_total_round,
                        final_strategy=self._get_repair_strategy(task),
                        issue_curve=task.artifacts.get("auto_repair_issue_curve", [])[-8:],
                        final_issue_score=0,
                        output_path="logic_verifying->compliance_reviewing"
                    )
                task.artifacts["logic_retry_round"] = 0
                task.artifacts["auto_repair_total_round"] = 0
                task.artifacts["issue_stagnant_rounds"] = 0
                task.artifacts["last_issue_signatures"] = []
                task.artifacts["repair_strategy_index"] = 0
                task.artifacts["auto_repair_issue_curve"] = []
                task.artifacts["auto_repair_termination_reason"] = "converged"
                self.transition(task, {"status": "success", "next_state": ChapterState.COMPLIANCE_REVIEWING})
            else:
                retry_round = int(task.artifacts.get("logic_retry_round", 0)) + 1
                task.artifacts["logic_retry_round"] = retry_round
                issue_signatures = self._collect_issue_signatures(
                    logic_conflicts=logic_result.get('conflicts', []),
                    critical_story_issues=critical_story_issues,
                    blocking_major_story_issues=blocking_major_story_issues,
                    non_blocking_major_story_issues=non_blocking_major_story_issues,
                    scan_error_code=scan_error_code if scan_error else None
                )
                stagnation_rounds = self._update_issue_stagnation(task, issue_signatures)
                if stagnation_rounds >= self.auto_repair_stagnation_threshold:
                    prev_strategy, upgraded_strategy = self._upgrade_repair_strategy(task)
                    if upgraded_strategy != prev_strategy:
                        self.event_logger.log(
                            "AUTO_REPAIR_STRATEGY_UPGRADE",
                            task.chapter_id,
                            task.state.value,
                            reason="signature_stagnation",
                            from_strategy=prev_strategy,
                            to_strategy=upgraded_strategy,
                            stagnant_rounds=stagnation_rounds,
                            signature_count=len(issue_signatures)
                        )
                current_strategy = self._get_repair_strategy(task)
                total_repair_round = int(task.artifacts.get("auto_repair_total_round", 0)) + 1
                task.artifacts["auto_repair_total_round"] = total_repair_round
                current_score = self._compute_issue_score(
                    logic_conflicts=logic_result.get('conflicts', []),
                    critical_story_issues=critical_story_issues,
                    blocking_major_story_issues=blocking_major_story_issues,
                    non_blocking_major_story_issues=non_blocking_major_story_issues,
                    scan_error=scan_error
                )
                best_score = self._update_best_candidate(
                    task=task,
                    chapter=chapter,
                    logic_conflicts=logic_result.get('conflicts', []),
                    critical_story_issues=critical_story_issues,
                    blocking_major_story_issues=blocking_major_story_issues,
                    non_blocking_major_story_issues=non_blocking_major_story_issues,
                    scan_error=scan_error
                )
                self._append_auto_repair_issue_curve(
                    task=task,
                    round_index=total_repair_round,
                    strategy=current_strategy,
                    issue_score=current_score,
                    logic_conflict_count=len(logic_result.get('conflicts', [])),
                    critical_count=len(critical_story_issues),
                    blocking_major_count=len(blocking_major_story_issues),
                    non_blocking_major_count=len(non_blocking_major_story_issues),
                    scan_error=scan_error,
                    error_code=scan_error_code
                )
                self.event_logger.log(
                    "AUTO_REPAIR_ROUND",
                    task.chapter_id,
                    task.state.value,
                    repair_round=total_repair_round,
                    strategy=current_strategy,
                    signature_count=len(issue_signatures),
                    best_score=best_score,
                    issue_score=current_score,
                    logic_conflict_count=len(logic_result.get('conflicts', [])),
                    critical_count=len(critical_story_issues),
                    blocking_major_count=len(blocking_major_story_issues),
                    non_blocking_major_count=len(non_blocking_major_story_issues),
                    scan_error=scan_error,
                    error_code=scan_error_code,
                    stagnant_rounds=stagnation_rounds
                )
                chapter.feedback = (
                    f"逻辑终审失败: {logic_result.get('conflicts', [])}\n"
                    f"连续性关键问题: {critical_story_issues}\n"
                    f"连续性阻断重大问题: {blocking_major_story_issues}\n"
                    f"连续性非阻断重大问题: {non_blocking_major_story_issues}\n"
                    f"连续性扫描异常: scan_error={scan_error}, error_code={scan_error_code}"
                )
                chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
                if total_repair_round >= self.auto_repair_total_budget:
                    self._finalize_budget_exhausted(task, chapter, best_score)
                    self.transition(task, {"status": "success", "next_state": ChapterState.COMPLIANCE_REVIEWING})
                    return
                task.artifacts["auto_repair_previous_content"] = chapter.content
                task.artifacts["auto_repair_previous_feedback"] = chapter.feedback or ""
                task.artifacts["auto_repair_previous_word_count"] = chapter.word_count
                revised = self._attempt_targeted_revision(
                    chapter=chapter,
                    novel=novel,
                    issue_type="逻辑冲突",
                    issues=(
                        logic_result.get('conflicts', [])
                        + critical_story_issues
                        + blocking_major_story_issues
                        + non_blocking_major_story_issues
                        + ([f"连续性扫描异常:{scan_error_code}"] if scan_error else [])
                    ),
                    max_issue_count=8,
                    human_feedback=chapter.human_feedback or "",
                    strategy=current_strategy,
                    task=task
                )
                if revised:
                    self._validate_repair_candidate(
                        task=task,
                        chapter=chapter,
                        novel=novel,
                        pre_issue_signatures=issue_signatures,
                        prev_context=prev_chapter_context,
                        continuity_context=continuity_context,
                        hard_constraints=story_constraints,
                        repair_strategy=current_strategy
                    )
                if not revised:
                    prev_strategy, upgraded_strategy = self._upgrade_repair_strategy(task)
                    if upgraded_strategy != prev_strategy:
                        self.event_logger.log(
                            "AUTO_REPAIR_STRATEGY_UPGRADE",
                            task.chapter_id,
                            task.state.value,
                            reason="revision_failed",
                            from_strategy=prev_strategy,
                            to_strategy=upgraded_strategy,
                            stagnant_rounds=stagnation_rounds,
                            signature_count=len(issue_signatures)
                        )
                        revised = self._attempt_targeted_revision(
                            chapter=chapter,
                            novel=novel,
                            issue_type="逻辑冲突",
                            issues=(
                                logic_result.get('conflicts', [])
                                + critical_story_issues
                                + blocking_major_story_issues
                                + non_blocking_major_story_issues
                                + ([f"连续性扫描异常:{scan_error_code}"] if scan_error else [])
                            ),
                            max_issue_count=8,
                            human_feedback=chapter.human_feedback or "",
                            strategy=upgraded_strategy,
                            task=task
                        )
                        if revised:
                            self._validate_repair_candidate(
                                task=task,
                                chapter=chapter,
                                novel=novel,
                                pre_issue_signatures=issue_signatures,
                                prev_context=prev_chapter_context,
                                continuity_context=continuity_context,
                                hard_constraints=story_constraints,
                                repair_strategy=upgraded_strategy
                            )
                if retry_round >= self.logic_retry_max_rounds:
                    task.artifacts["auto_repair_termination_reason"] = "logic_retry_max_rounds"
                    self.event_logger.log(
                        "AUTO_REPAIR_TERMINATED",
                        task.chapter_id,
                        task.state.value,
                        reason="logic_retry_max_rounds",
                        logic_retry_round=retry_round,
                        total_round=int(task.artifacts.get("auto_repair_total_round", 0)),
                        final_strategy=self._get_repair_strategy(task),
                        scan_error=scan_error,
                        error_code=scan_error_code,
                        output_path="logic_verifying->compliance_reviewing"
                    )
                    chapter.feedback += "\n\n已达到逻辑终审修复上限，自动采用最佳候选继续流程。"
                    task.artifacts["logic_retry_round"] = 0
                    self.transition(task, {"status": "success", "next_state": ChapterState.COMPLIANCE_REVIEWING})
                else:
                    if revised:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.LOGIC_VERIFYING})
                    else:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.DRAFTING})

        if task.state == ChapterState.COMPLIANCE_REVIEWING:
            logger.info("Running Compliance Check...")
            comp_result = self.compliance.run({"content": chapter.content})
            if comp_result.get("passed"):
                task.artifacts["compliance_retry_round"] = 0
                self.transition(task, {"status": "success", "next_state": ChapterState.REVIEWING})
            else:
                chapter.feedback = f"合规审查失败: {comp_result.get('feedback')}"
                chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
                retry_round = int(task.artifacts.get("compliance_retry_round", 0)) + 1
                task.artifacts["compliance_retry_round"] = retry_round
                revised = self._attempt_targeted_revision(
                    chapter=chapter,
                    novel=novel,
                    issue_type="合规问题",
                    issues=[comp_result.get('feedback')],
                    max_issue_count=3,
                    human_feedback=chapter.human_feedback or "",
                    task=task
                )
                if retry_round >= self.compliance_retry_max_rounds:
                    chapter.feedback += "\n\n已达到合规修复上限，自动采用当前最佳候选继续流程。"
                    task.artifacts["compliance_retry_round"] = 0
                    self.transition(task, {"status": "success", "next_state": ChapterState.REVIEWING})
                else:
                    if revised:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.LOGIC_VERIFYING})
                    else:
                        self.transition(task, {"status": "retry", "next_state": ChapterState.DRAFTING})

        if task.state == ChapterState.REVIEWING:
            style_report = self._run_style_dimension_scoring(chapter=chapter, novel=novel)
            suspense_report = self._run_suspense_llm_audit(chapter=chapter, novel=novel)
            style_gate = self._build_style_prompt_gate(
                style_report=style_report,
                suspense_report=suspense_report,
                novel=novel
            )
            style_audit_snapshot = {
                "style_dimension": style_report,
                "suspense": suspense_report,
                "prompt_gate": style_gate,
                "updated_at": datetime.now().isoformat()
            }
            task.artifacts["style_audit"] = style_audit_snapshot
            chapter.review_highlights = chapter.review_highlights or []
            self.event_logger.log(
                "STYLE_AUDIT_RECORDED",
                task.chapter_id,
                task.state.value,
                prompt_gate_level=style_gate.get("level"),
                prompt_gate_triggered=style_gate.get("triggered"),
                style_score=style_gate.get("scores", {}).get("style_score"),
                suspense_score=style_gate.get("scores", {}).get("suspense_score")
            )

            if style_gate.get("triggered"):
                hints = style_gate.get("hints", [])
                chapter.feedback = (
                    (chapter.feedback or "")
                    + "\n风格提示级门控："
                    + "；".join(hints)
                )
                chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)

                revision_round = int(task.artifacts.get("style_revision_round", 0))
                revision_budget_used = int(task.artifacts.get("style_revision_budget_used", 0))
                revision_round_cap = int(getattr(self, "style_revision_max_rounds", 2))
                revision_budget_cap = int(getattr(self, "style_revision_total_budget", 3))
                can_attempt_style_revision = (
                    revision_round < revision_round_cap
                    and revision_budget_used < revision_budget_cap
                )

                if can_attempt_style_revision:
                    previous_content = str(chapter.content or "")
                    previous_word_count = int(chapter.word_count)
                    previous_feedback = str(chapter.feedback or "")
                    revised = self._attempt_targeted_revision(
                        chapter=chapter,
                        novel=novel,
                        issue_type="风格修订",
                        issues=hints,
                        max_issue_count=4,
                        human_feedback=chapter.human_feedback or "",
                        strategy="minimal_patch",
                        task=task
                    )
                    if revised:
                        regression = self._run_style_revision_logic_regression(
                            chapter=chapter,
                            logic_guard=logic_guard,
                            novel=novel,
                            prev_context=prev_chapter_context,
                            continuity_context=continuity_context,
                            hard_constraints=story_constraints,
                            involved_entities=list(kg.entities.keys())
                        )
                        if regression.get("passed"):
                            task.artifacts["style_revision_round"] = revision_round + 1
                            task.artifacts["style_revision_budget_used"] = revision_budget_used + 1
                            task.artifacts["style_revision_last_regression"] = regression
                            chapter.feedback = (
                                (chapter.feedback or "")
                                + "\n风格修订已通过逻辑回归校验，将进入下一轮复评。"
                            )
                            chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
                            self.event_logger.log(
                                "STYLE_REVISION_ACCEPTED",
                                task.chapter_id,
                                task.state.value,
                                revision_round=task.artifacts["style_revision_round"],
                                revision_budget_used=task.artifacts["style_revision_budget_used"],
                                output_path="reviewing->reviewing"
                            )
                            self.transition(task, {"status": "retry", "next_state": ChapterState.REVIEWING})
                            return

                        chapter.content = previous_content
                        chapter.word_count = previous_word_count
                        chapter.feedback = previous_feedback + (
                            "\n风格修订触发逻辑回归失败，已自动回滚到修订前版本。"
                            f" critical={regression.get('critical_story_issues', [])}"
                            f" blocking_major={regression.get('blocking_major_story_issues', [])}"
                            f" scan_error={regression.get('scan_error', False)}"
                        )
                        chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
                        task.artifacts["style_revision_last_regression"] = regression
                        self.event_logger.log(
                            "STYLE_REVISION_ROLLBACK",
                            task.chapter_id,
                            task.state.value,
                            reason="logic_regression_failed",
                            critical_count=len(regression.get("critical_story_issues", [])),
                            blocking_major_count=len(regression.get("blocking_major_story_issues", [])),
                            scan_error=regression.get("scan_error", False),
                            error_code=regression.get("error_code")
                        )
                    else:
                        chapter.feedback = (chapter.feedback or "") + "\n风格修订尝试失败，保留原稿继续后续审核。"
                        chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
                else:
                    chapter.feedback = (
                        (chapter.feedback or "")
                        + f"\n风格修订预算已达上限(round={revision_round}/{revision_round_cap},"
                        f" budget={revision_budget_used}/{revision_budget_cap})，按提示级继续推进。"
                    )
                    chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)

            logger.info("Running Final Review...")
            final_polish_temp = self._resolve_stage_temperature(
                novel=novel,
                stage="final_polish",
                default_value=getattr(self, "final_polish_temperature", 0.5),
                clamp_range=(0.4, 0.6)
            )
            self._record_temperature_trace(task=task, chapter=chapter, resolved=final_polish_temp)
            review_result = self.final_review.run(
                {
                    "content": chapter.content,
                    "temperature": final_polish_temp["effective"]
                }
            )

            # Extract polished content
            raw_resp = review_result.get("raw_response", "")
            try:
                match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw_resp)
                json_str = match.group(1) if match else raw_resp
                data = json.loads(json_str)
                if "polished_content" in data:
                    chapter.content = data["polished_content"]
            except Exception:
                pass

            graph_sync_result = self._sync_graph_from_content(chapter, kg, refresh_chapter=True)
            if not graph_sync_result["success"]:
                chapter.feedback = (chapter.feedback or "") + f"\n图谱终稿入库失败: {graph_sync_result['error']}"

            self.transition(task, {"status": "success", "next_state": ChapterState.COMPLETED})

            # --- Narrative Stack Integration ---
            # Create a snapshot of the narrative state upon completion
            try:
                # Capture current entities state from KG
                char_states = {}
                for ent in kg.entities.values():
                    if ent.type == "Character":
                        char_states[ent.name] = ent.properties
                
                snapshot = NarrativeSnapshot(
                    snapshot_id=f"SS_{chapter.id}",
                    chapter_id=chapter.id,
                    timestamp=datetime.now().isoformat(),
                    story_state={"summary": f"Completed {chapter.title}"}, # Ideally we extract summary from FinalReview
                    character_states=char_states,
                    active_plot_threads=[], # Need PlotManager to track this
                    resolved_plot_threads=[]
                )
                ctx_mgr.push_snapshot(snapshot)
                logger.info(f"Pushed Narrative Snapshot for {chapter.id}")
                compact_result = ctx_mgr.compact_long_term_memory(
                    chapters=self.get_chapters_by_novel_id(chapter.novel_id),
                    llm=self.llm,
                    chapter_step=5
                )
                if compact_result.get("compacted"):
                    logger.info(f"Long-term memory compacted for range {compact_result.get('range')}")
            except Exception as e:
                logger.error(f"Failed to push narrative snapshot: {e}")
            # -----------------------------------

            self._check_and_create_next_chapter(chapter.novel_id)

        if task.state == ChapterState.NEEDS_REVIEW:
            chapter.feedback = (chapter.feedback or "") + "\n\n检测到历史人工确认状态，已自动恢复纯机器修复流程。"
            chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
            self.transition(task, {"status": "retry", "next_state": ChapterState.LOGIC_VERIFYING})

        # Checkpoint after execution
        self.checkpoint_manager.save_checkpoint(chapter.id, chapter.state, chapter.model_dump())

    def _check_and_create_next_chapter(self, novel_id: str):
        """
        Automatically create the next chapter if total chapters limit is not reached.
        """
        novel = self.novels.get(novel_id)
        if not novel:
            return

        current_chapters = self.get_chapters_by_novel_id(novel_id)
        if len(current_chapters) < novel.total_chapters:
            next_chapter_num = len(current_chapters) + 1
            new_chapter = Chapter(
                novel_id=novel_id,
                title=f"第 {next_chapter_num} 章",
                state=ChapterState.PENDING
            )
            self.add_chapter(new_chapter)
            logger.info(f"Auto-generated next chapter: {new_chapter.title}")
            return
        if self.completion_gate_enabled:
            if novel.completion_gate_base_total is None:
                novel.completion_gate_base_total = int(novel.total_chapters)
            gate_result = self._run_completion_gate_scan(novel, current_chapters)
            if not gate_result.get("passed", True):
                requested = int(gate_result.get("suggested_extra_chapters", 1) or 1)
                expand_by = max(1, min(self.completion_gate_max_auto_expand_once, requested))
                base_total = int(novel.completion_gate_base_total or novel.total_chapters)
                expanded_so_far = max(0, int(novel.total_chapters) - base_total)
                remaining_expand_budget = max(0, self.completion_gate_max_auto_expand_total - expanded_so_far)
                if remaining_expand_budget <= 0:
                    gate_result["passed"] = True
                    gate_result["reason"] = (
                        f"已达到自动扩章上限+{self.completion_gate_max_auto_expand_total}，"
                        "不再自动扩章。"
                    )
                    gate_result["expand_blocked_by_cap"] = True
                else:
                    expand_by = min(expand_by, remaining_expand_budget)
                old_total = int(novel.total_chapters)
                if not gate_result.get("expand_blocked_by_cap"):
                    novel.total_chapters = old_total + expand_by
                    novel.status = "ongoing"
                    next_chapter_num = len(current_chapters) + 1
                    new_chapter = Chapter(
                        novel_id=novel_id,
                        title=f"第 {next_chapter_num} 章",
                        state=ChapterState.PENDING
                    )
                    self.add_chapter(new_chapter)
                    self.event_logger.log(
                        "NOVEL_COMPLETION_GATE_BLOCKED",
                        "system",
                        "ongoing",
                        novel_id=novel_id,
                        old_total_chapters=old_total,
                        new_total_chapters=novel.total_chapters,
                        unresolved_foreshadow_count=gate_result.get("unresolved_foreshadow_count", 0),
                        mainline_closure_score=gate_result.get("mainline_closure_score", 0),
                        ending_goal_score=gate_result.get("ending_goal_score", 0),
                        reason=gate_result.get("reason", ""),
                        source=gate_result.get("source", "unknown"),
                        auto_expand_limit=self.completion_gate_max_auto_expand_total,
                        auto_expand_used=max(0, novel.total_chapters - base_total)
                    )
                    self._save_state()
                    logger.info(
                        f"Completion gate blocked ending. Expanded novel {novel_id} "
                        f"from {old_total} to {novel.total_chapters} chapters."
                    )
                    return
        if self._refresh_novel_completion_status(novel_id):
            self._save_state()

    def _safe_int(self, value: Any, default: int = 0, lo: Optional[int] = None, hi: Optional[int] = None) -> int:
        try:
            parsed = int(value)
        except Exception:
            parsed = default
        if lo is not None:
            parsed = max(lo, parsed)
        if hi is not None:
            parsed = min(hi, parsed)
        return parsed

    def _extract_json_payload(self, raw: str) -> Dict[str, Any]:
        text = str(raw or "").strip()
        if not text:
            return {}
        try:
            return json.loads(text)
        except Exception:
            pass
        block = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if block:
            try:
                return json.loads(block.group(1))
            except Exception:
                return {}
        return {}

    def _safe_bool(self, value: Any, default: bool = False) -> bool:
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"true", "1", "yes", "y", "是"}:
                return True
            if normalized in {"false", "0", "no", "n", "否"}:
                return False
        if isinstance(value, (int, float)):
            return value != 0
        return default

    def _normalize_str_list(self, value: Any, limit: int = 8) -> List[str]:
        if not isinstance(value, list):
            return []
        seen = set()
        out = []
        for item in value:
            text = str(item).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            out.append(text)
            if len(out) >= limit:
                break
        return out

    def _build_completion_knowledge_context(
        self,
        novel: Novel,
        chapters: List[Chapter],
        kb: KnowledgeBase,
        kg: KnowledgeGraph,
        ctx_mgr: ContextManager
    ) -> Dict[str, str]:
        ordered = self._sort_chapters(chapters)
        tail = ordered[-1] if ordered else None
        mention_query = ""
        if tail:
            mentions = self._extract_character_mentions(tail.content or "", limit=8)
            mention_query = " ".join(mentions)
        kb_query = " ".join(
            [x for x in [novel.title, novel.genre, novel.initial_prompt or "", mention_query] if x]
        )[:1200]
        kb_hits = ""
        try:
            kb_hits = kb.search(kb_query) if kb_query else ""
        except Exception:
            kb_hits = ""
        story_constraints = self._build_story_constraints(novel, kb)
        try:
            long_term_blocks = ctx_mgr.get_long_term_context_blocks(max_epochs=3, max_chars=2600)
        except Exception:
            long_term_blocks = {"long_term_mainline_context": "", "long_term_recent_epochs_context": ""}
        open_todos = []
        try:
            open_todos = [t.description for t in ctx_mgr.get_open_todos()[:8]]
        except Exception:
            open_todos = []
        todo_context = "；".join([str(x).strip() for x in open_todos if str(x).strip()]) or "无"
        entities = list(kg.entities.values()) if getattr(kg, "entities", None) else []
        entities = sorted(entities, key=lambda x: (0 if x.type == "Character" else 1, x.name))[:14]
        entity_lines = []
        for ent in entities:
            props = json.dumps(ent.properties, ensure_ascii=False)[:180]
            entity_lines.append(f"- {ent.name}({ent.type})：{props}")
        graph_entities_context = "\n".join(entity_lines) if entity_lines else "无"
        relations = list(getattr(kg, "relations", []) or [])
        relation_lines = []
        for rel in relations[-20:]:
            src = kg.entities.get(rel.source).name if kg.entities.get(rel.source) else rel.source
            tgt = kg.entities.get(rel.target).name if kg.entities.get(rel.target) else rel.target
            relation_lines.append(f"- {src} --{rel.type}--> {tgt}")
        graph_relations_context = "\n".join(relation_lines) if relation_lines else "无"
        return {
            "kb_hits": (kb_hits or "")[:2600],
            "story_constraints": (story_constraints or "")[:2000],
            "long_term_mainline_context": (long_term_blocks.get("long_term_mainline_context", "") or "")[:1800],
            "long_term_recent_epochs_context": (long_term_blocks.get("long_term_recent_epochs_context", "") or "")[:1800],
            "open_todo_context": todo_context[:1200],
            "graph_entities_context": graph_entities_context[:2000],
            "graph_relations_context": graph_relations_context[:2000]
        }

    def _run_completion_gate_scan(self, novel: Novel, chapters: List[Chapter]) -> Dict[str, Any]:
        ordered = self._sort_chapters(chapters)
        ctx_mgr, kb, kg, _ = self._get_core_systems(novel.id)
        chapter_cards = self._build_chapter_cards_for_final_audit(ordered)
        heuristic = self.novel_final_audit.run(
            {
                "novel_title": novel.title,
                "novel_genre": novel.genre,
                "chapter_cards": chapter_cards,
                "max_issues": 30,
                "heuristic_only": True
            }
        )
        heuristic_issues = [x for x in heuristic.get("issues", []) if isinstance(x, dict)]
        unresolved_foreshadow_count = len(
            [
                x for x in heuristic_issues
                if str(x.get("type", "")) == "foreshadow"
                and str(x.get("severity", "")) in {"critical", "blocking_major", "non_blocking_major"}
            ]
        )
        tail_text = "\n\n".join(
            [
                f"{c.title}\n{(c.content or '')[:1800]}"
                for c in ordered[-3:]
            ]
        )
        completion_context = self._build_completion_knowledge_context(
            novel=novel,
            chapters=ordered,
            kb=kb,
            kg=kg,
            ctx_mgr=ctx_mgr
        )
        prompt = (
            "你是长篇网文完结门控评审器。基于给定内容评估是否可以自然完结。仅输出JSON。\n"
            f"小说名：{novel.title}\n"
            f"题材：{novel.genre}\n"
            f"创作意图：{novel.initial_prompt or ''}\n"
            f"计划章节数：{novel.total_chapters}\n"
            f"当前章节数：{len(ordered)}\n"
            f"最近章节内容：\n{tail_text}\n\n"
            f"知识库命中：\n{completion_context['kb_hits']}\n\n"
            f"故事硬约束：\n{completion_context['story_constraints']}\n\n"
            f"长期主线记忆：\n{completion_context['long_term_mainline_context']}\n\n"
            f"近期阶段记忆：\n{completion_context['long_term_recent_epochs_context']}\n\n"
            f"待回收任务：\n{completion_context['open_todo_context']}\n\n"
            f"图谱实体：\n{completion_context['graph_entities_context']}\n\n"
            f"图谱关系：\n{completion_context['graph_relations_context']}\n\n"
            f"启发式未回收伏笔数：{unresolved_foreshadow_count}\n\n"
            "输出格式：\n"
            "{\n"
            "  \"mainline_closure_score\": 0-100,\n"
            "  \"ending_goal_score\": 0-100,\n"
            "  \"suggested_extra_chapters\": 0-5,\n"
            "  \"is_terminal_chapter\": true/false,\n"
            "  \"blocking_threads\": [\"尚未闭环的主线或冲突\"],\n"
            "  \"must_resolve_before_end\": [\"终章前必须交代事项\"],\n"
            "  \"confidence\": 0-100,\n"
            "  \"reason\": \"...\"\n"
            "}\n"
            "要求：如果主线未收束或终章目标未达成，建议补章数大于0。"
        )
        llm_data: Dict[str, Any] = {}
        try:
            llm_raw = self.llm.generate(
                prompt=prompt,
                system_prompt="你是出版级网文完结评审。"
            )
            llm_data = self._extract_json_payload(llm_raw)
        except Exception:
            llm_data = {}
        llm_mainline_score = self._safe_int(llm_data.get("mainline_closure_score"), default=0, lo=0, hi=100)
        llm_ending_goal_score = self._safe_int(llm_data.get("ending_goal_score"), default=0, lo=0, hi=100)
        llm_suggested_extra = self._safe_int(llm_data.get("suggested_extra_chapters"), default=0, lo=0, hi=5)
        llm_is_terminal = self._safe_bool(llm_data.get("is_terminal_chapter"), default=False)
        llm_blocking_threads = self._normalize_str_list(llm_data.get("blocking_threads"), limit=10)
        llm_must_resolve = self._normalize_str_list(llm_data.get("must_resolve_before_end"), limit=10)
        llm_confidence = self._safe_int(llm_data.get("confidence"), default=0, lo=0, hi=100)
        if llm_data:
            mainline_score = llm_mainline_score
            ending_goal_score = llm_ending_goal_score
            suggested_extra = llm_suggested_extra
            is_terminal_chapter = llm_is_terminal
            blocking_threads = llm_blocking_threads
            must_resolve_before_end = llm_must_resolve
            confidence = llm_confidence
            reason = str(llm_data.get("reason", "")).strip() or "完结门控未通过"
            source = "llm"
        else:
            mainline_score = max(0, min(100, 92 - unresolved_foreshadow_count * 12))
            ending_goal_score = max(0, min(100, 90 - unresolved_foreshadow_count * 10))
            suggested_extra = 2 if unresolved_foreshadow_count >= 2 else (1 if unresolved_foreshadow_count == 1 else 0)
            is_terminal_chapter = unresolved_foreshadow_count <= 1 and suggested_extra == 0
            blocking_threads = (
                ["未回收伏笔仍偏多，主线收束不足"] if unresolved_foreshadow_count > self.completion_gate_max_unresolved_foreshadow else []
            )
            must_resolve_before_end = blocking_threads[:]
            confidence = 66
            reason = "启发式判定：未回收伏笔较多，建议扩章收束。"
            source = "heuristic"
        pass_gate = (
            unresolved_foreshadow_count <= self.completion_gate_max_unresolved_foreshadow
            and mainline_score >= self.completion_gate_min_mainline_score
            and ending_goal_score >= self.completion_gate_min_ending_goal_score
            and is_terminal_chapter
            and len(blocking_threads) == 0
        )
        base_total = int(novel.completion_gate_base_total or novel.total_chapters)
        auto_expand_used = max(0, int(novel.total_chapters) - base_total)
        return {
            "passed": pass_gate,
            "unresolved_foreshadow_count": unresolved_foreshadow_count,
            "mainline_closure_score": mainline_score,
            "ending_goal_score": ending_goal_score,
            "suggested_extra_chapters": suggested_extra,
            "is_terminal_chapter": is_terminal_chapter,
            "blocking_threads": blocking_threads,
            "must_resolve_before_end": must_resolve_before_end,
            "confidence": confidence,
            "reason": reason,
            "source": source,
            "thresholds": {
                "max_unresolved_foreshadow": self.completion_gate_max_unresolved_foreshadow,
                "min_mainline_closure_score": self.completion_gate_min_mainline_score,
                "min_ending_goal_score": self.completion_gate_min_ending_goal_score
            },
            "auto_expand": {
                "base_total_chapters": base_total,
                "current_total_chapters": int(novel.total_chapters),
                "max_auto_expand_total": self.completion_gate_max_auto_expand_total,
                "used_auto_expand": auto_expand_used,
                "remaining_auto_expand": max(0, self.completion_gate_max_auto_expand_total - auto_expand_used)
            },
            "signal_details": {
                "foreshadow_issue_count": unresolved_foreshadow_count,
                "llm_or_heuristic_source": source,
                "knowledge_inputs": {
                    "kb_hits_len": len(completion_context["kb_hits"]),
                    "story_constraints_len": len(completion_context["story_constraints"]),
                    "long_term_mainline_len": len(completion_context["long_term_mainline_context"]),
                    "long_term_recent_epochs_len": len(completion_context["long_term_recent_epochs_context"]),
                    "open_todo_len": len(completion_context["open_todo_context"]),
                    "graph_entities_len": len(completion_context["graph_entities_context"]),
                    "graph_relations_len": len(completion_context["graph_relations_context"])
                }
            }
        }

    def _refresh_novel_completion_status(self, novel_id: str) -> bool:
        novel = self.novels.get(novel_id)
        if not novel:
            return False
        current_chapters = self.get_chapters_by_novel_id(novel_id)
        all_completed = (
            len(current_chapters) >= novel.total_chapters
            and all(ch.state == ChapterState.COMPLETED for ch in current_chapters[:novel.total_chapters])
        )
        if all_completed and novel.status != "completed":
            novel.status = "completed"
            self.event_logger.log(
                "NOVEL_COMPLETED",
                "system",
                "completed",
                novel_id=novel_id,
                chapter_count=len(current_chapters)
            )
            return True
        if (not all_completed) and novel.status == "completed":
            novel.status = "ongoing"
            return True
        return False

    def _auto_recover_failed_tasks(self, trigger: str) -> int:
        recovered_count = 0
        now_ts = datetime.now().timestamp()
        for task in self.state.queue:
            if task.state != ChapterState.FAILED:
                continue
            chapter = self.chapters.get(task.chapter_id)
            if not chapter:
                continue
            auto_retry_count = int(task.artifacts.get("auto_retry_count", 0))
            last_auto_recover_at = float(task.artifacts.get("last_auto_recover_at", 0.0))
            if now_ts - last_auto_recover_at < self.auto_recover_cooldown_seconds:
                continue
            if auto_retry_count >= self.auto_recover_max_rounds:
                reset_round = int(task.artifacts.get("auto_recover_reset_round", 0))
                if reset_round < self.auto_recover_reset_limit:
                    resume_state = self._infer_resume_state(chapter)
                    task.state = resume_state
                    task.attempt = 0
                    task.last_error = None
                    task.artifacts["auto_retry_count"] = 0
                    task.artifacts["auto_recover_reset_round"] = reset_round + 1
                    task.artifacts["last_auto_recover_at"] = now_ts
                    chapter.state = resume_state
                    self.event_logger.log(
                        "AUTO_RECOVER_RESET_CYCLE",
                        task.chapter_id,
                        resume_state.value,
                        trigger=trigger,
                        reset_round=task.artifacts["auto_recover_reset_round"]
                    )
                    recovered_count += 1
                elif not task.artifacts.get("giveup_logged_once"):
                    self.event_logger.log(
                        "AUTO_RECOVER_GIVEUP",
                        task.chapter_id,
                        task.state.value,
                        trigger=trigger,
                        retry_round=auto_retry_count
                    )
                    task.artifacts["giveup_logged_once"] = True
                continue
            resume_state = self._infer_resume_state(chapter)
            task.state = resume_state
            task.attempt = 0
            task.last_error = None
            task.artifacts["auto_retry_count"] = auto_retry_count + 1
            task.artifacts["last_auto_recover_at"] = now_ts
            chapter.state = resume_state
            self.event_logger.log(
                "AUTO_RECOVER_FAILED",
                task.chapter_id,
                resume_state.value,
                trigger=trigger,
                retry_round=task.artifacts["auto_retry_count"]
            )
            recovered_count += 1
        if recovered_count > 0:
            self._save_state()
        return recovered_count

    def _infer_resume_state(self, chapter: Chapter) -> ChapterState:
        if chapter.content:
            return ChapterState.CRITIQUING_DRAFT
        if chapter.outline:
            return ChapterState.DRAFTING
        return ChapterState.OUTLINING

    def transition(self, task: Task, result: Dict[str, Any]):
        status = result.get("status")
        next_state = result.get("next_state")
        
        self.event_logger.log("TRANSITION", task.chapter_id, task.state.value, 
                              status=status, next_state=next_state if next_state else "None", 
                              result_summary=str(result)[:100])

        if status == "success" and next_state:
            logger.info(f"Transitioning {task.chapter_id} from {task.state} to {next_state}")
            task.state = next_state
            self.chapters[task.chapter_id].state = next_state
            task.attempt = 0
            
        elif status == "retry" and next_state:
            logger.info(f"Retrying {task.chapter_id} transition from {task.state} to {next_state}")
            task.state = next_state
            self.chapters[task.chapter_id].state = next_state
            task.attempt = 0 
            
        elif status == "failed":
            logger.error(f"Task {task.chapter_id} failed permanently")
            task.state = ChapterState.FAILED
            self.chapters[task.chapter_id].state = ChapterState.FAILED
            task.artifacts["failure_count"] = int(task.artifacts.get("failure_count", 0)) + 1
            task.artifacts["last_failed_at"] = datetime.now().isoformat()

    def get_runtime_overview(self) -> Dict[str, Any]:
        queue = self.state.queue or []
        chapters = self.chapters or {}
        failed_tasks = [t for t in queue if t.state == ChapterState.FAILED]
        needs_review_tasks = [t for t in queue if t.state == ChapterState.NEEDS_REVIEW]
        recoverable_failed = [
            t for t in failed_tasks
            if int(t.artifacts.get("auto_retry_count", 0)) < self.auto_recover_max_rounds
        ]
        blocked_failed = [t for t in failed_tasks if t not in recoverable_failed]
        top_failed_reason = ""
        top_failed_chapter_id = ""
        if failed_tasks:
            first_failed = failed_tasks[0]
            top_failed_reason = first_failed.last_error or ""
            top_failed_chapter_id = first_failed.chapter_id
        active = 0
        waiting = 0
        completed = 0
        for t in queue:
            # First check if it is active, regardless of state
            if t.chapter_id == self.state.active_chapter_id:
                active += 1
            elif t.state == ChapterState.COMPLETED:
                completed += 1
            elif t.state in [ChapterState.FAILED, ChapterState.NEEDS_REVIEW]:
                continue
            else:
                waiting += 1

        return {
            "running": self.state.running,
            "queue_total": len(queue),
            "active_tasks": active,
            "waiting_tasks": waiting,
            "completed_tasks": completed,
            "failed_tasks": len(failed_tasks),
            "recoverable_failed_tasks": len(recoverable_failed),
            "blocked_failed_tasks": len(blocked_failed),
            "needs_review_tasks": len(needs_review_tasks),
            "auto_recover_max_rounds": self.auto_recover_max_rounds,
            "last_heartbeat": self.state.last_heartbeat,
            "active_chapter_id": self.state.active_chapter_id,
            "failed_chapter_ids": [t.chapter_id for t in failed_tasks][:10],
            "top_failed_reason": top_failed_reason,
            "top_failed_chapter_id": top_failed_chapter_id,
            "recovering_hint": (
                "检测到失败任务，调度器会自动恢复并继续写作"
                if self.state.running and len(recoverable_failed) > 0
                else ""
            ),
            "paused_hint": (
                "调度器已停止，任务不会自动继续"
                if not self.state.running
                else ""
            ),
            "review_hint": (
                "检测到历史待人工确认章节，系统会自动恢复并继续修复。"
                if len(needs_review_tasks) > 0
                else ""
            ),
            "chapter_state_snapshot": {
                "pending": len([c for c in chapters.values() if c.state == ChapterState.PENDING]),
                "outlining": len([c for c in chapters.values() if c.state == ChapterState.OUTLINING]),
                "drafting": len([c for c in chapters.values() if c.state == ChapterState.DRAFTING]),
                "critiquing_draft": len([c for c in chapters.values() if c.state == ChapterState.CRITIQUING_DRAFT]),
                "logic_verifying": len([c for c in chapters.values() if c.state == ChapterState.LOGIC_VERIFYING]),
                "reviewing": len([c for c in chapters.values() if c.state == ChapterState.REVIEWING]),
                "completed": len([c for c in chapters.values() if c.state == ChapterState.COMPLETED]),
                "failed": len([c for c in chapters.values() if c.state == ChapterState.FAILED]),
                "needs_review": len([c for c in chapters.values() if c.state == ChapterState.NEEDS_REVIEW]),
            }
        }

    def _calculate_story_size(self, chapter: Chapter, novel: Novel, prev_context: str, outline: str) -> int:
        min_words = 2000
        max_words = 20000
        try:
            chapter_num = int(chapter.title.replace("第 ", "").replace(" 章", ""))
        except:
            chapter_num = 1

        remaining_chapters = max(1, novel.total_chapters - chapter_num + 1)
        default_target = int(5000 + (15000 - 5000) * min(1.0, chapter_num / max(1, novel.total_chapters)))
        if remaining_chapters <= 2:
            default_target = max(default_target, 12000)
        default_target = max(min_words, min(max_words, default_target))

        llm_target = self._decide_story_size_with_llm(chapter, novel, outline, prev_context, default_target)
        if llm_target is not None:
            return max(min_words, min(max_words, llm_target))
        return default_target

    def _decide_story_size_with_llm(
        self,
        chapter: Chapter,
        novel: Novel,
        outline: str,
        prev_context: str,
        default_target: int
    ) -> Optional[int]:
        decision_prompt = f"""请为小说章节决定正文目标字数，只返回 JSON。
要求：范围 2000 到 20000。

小说：{novel.title}
题材：{novel.genre}
章节：{chapter.title}
默认建议：{default_target}
前情摘要：{prev_context[:600]}
本章大纲：{outline[:1200]}

输出格式：
{{"target_word_count": 12000, "reason": "简短原因"}}
"""
        try:
            raw = self.llm.generate(
                prompt=decision_prompt,
                system_prompt="你是网文节奏编辑，擅长按剧情强度分配章节字数。"
            )
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            target = int(data.get("target_word_count", default_target))
            return target
        except Exception:
            return None

    def _count_text_units(self, content: str) -> int:
        if not content:
            return 0
        chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', content))
        latin_words = len(re.findall(r'[A-Za-z0-9_]+', content))
        return chinese_chars + latin_words

    def _extract_tail_context(self, content: str, char_limit: int = 400, min_chars: int = 0) -> str:
        if not content:
            return "（上一章暂无正文）"
        normalized = content.replace("\r\n", "\n").strip()
        paragraphs = [p.strip() for p in normalized.split("\n\n") if p.strip()]
        effective_limit = max(char_limit, min_chars)
        if paragraphs:
            if min_chars > 0:
                selected = []
                total_chars = 0
                for para in reversed(paragraphs):
                    selected.append(para)
                    total_chars += len(para)
                    if total_chars >= min_chars:
                        break
                tail = "\n\n".join(reversed(selected))
            else:
                tail = "\n\n".join(paragraphs[-2:])
        else:
            tail = normalized[-effective_limit:]
        if len(tail) > effective_limit:
            tail = tail[-effective_limit:]
        return tail

    def _extract_anchor_names(self, novel: Novel) -> List[str]:
        text = f"{novel.source_title or ''}\n{novel.title or ''}\n{novel.initial_prompt or ''}"
        names = []
        for m in re.findall(r"(?:主角|女主|男主|主人公)[^\n，。；：:]{0,8}[：: ]?([\u4e00-\u9fff]{2,4})", text):
            names.append(m)
        for m in re.findall(r"[“\"'「『]([\u4e00-\u9fff]{2,4})[”\"'」』]", text):
            names.append(m)
        seen = set()
        ordered = []
        for n in names:
            if n not in seen:
                seen.add(n)
                ordered.append(n)
        return ordered[:5]

    def _ensure_anchor_characters(self, novel: Novel, kb: KnowledgeBase):
        anchor_names = self._extract_anchor_names(novel)
        if not anchor_names:
            return
        existing_names = {c.name for c in kb.characters.values()}
        for idx, name in enumerate(anchor_names):
            if name in existing_names:
                continue
            kb.add_character(CharacterCard(
                character_id=f"ANCHOR_{int(datetime.now().timestamp())}_{idx}",
                name=name,
                alias=[],
                basic_info={"locked": True},
                personality={"description": "来自用户创作约束，需在正文中保持姓名一致。"},
                background={"origin": "由创作意图锚定"},
                abilities={},
                relationships=[],
                current_state={"status": "ALIVE"},
                major_events=[],
                update_timestamp=datetime.now().isoformat()
            ))

    def _build_story_constraints(self, novel: Novel, kb: KnowledgeBase) -> str:
        anchor_names = self._extract_anchor_names(novel)
        world = kb.world_setting
        world_block = ""
        if world:
            world_block = (
                f"世界观：{world.world_name}（{world.world_type}）\n"
                f"核心法则：{json.dumps(world.core_rules, ensure_ascii=False)}\n"
            )
        characters = list(kb.characters.values())[:8]
        char_lines = []
        for c in characters:
            role_hint = c.background.get("origin", "") if isinstance(c.background, dict) else ""
            char_lines.append(f"- {c.name}：{role_hint}")
        anchor_block = "、".join(anchor_names) if anchor_names else "无"
        return (
            f"姓名锚点（必须保持一致，不可改名）：{anchor_block}\n"
            f"{world_block}"
            f"角色卡约束：\n" + "\n".join(char_lines)
        )

    def _build_historical_review_context(
        self,
        chapters_in_novel: List[Chapter],
        current_index: int,
        ctx_mgr: ContextManager
    ) -> str:
        if current_index <= 0:
            return "历史回顾：首章，无历史剧情。"
        history = chapters_in_novel[:current_index]
        recent_for_summary = history[max(0, len(history) - 6):]
        raw_lines = []
        for ch in recent_for_summary:
            raw_lines.append(
                f"[{ch.title}] 大纲：{(ch.outline or '')[:180]}；结尾：{self._extract_tail_context(ch.content, 160)}"
            )
        latest_snapshot = ctx_mgr.get_latest_snapshot()
        snapshot_line = ""
        if latest_snapshot:
            snapshot_line = f"\n最近剧情状态：{json.dumps(latest_snapshot.story_state, ensure_ascii=False)[:300]}"
        open_todos = ctx_mgr.get_open_todos()
        todo_line = ""
        if open_todos:
            todo_line = "\n未收束线索：" + "；".join([t.description for t in open_todos[:6]])
        raw_context = "\n".join(raw_lines) + snapshot_line + todo_line
        if len(raw_context) <= 1200:
            return "历史回顾（简化）:\n" + raw_context
        try:
            prompt = f"""请将以下历史剧情压缩成简化回顾，突出主线推进与关键转折，仅输出中文短段落。
要求：
1) 120-220字；
2) 包含主线目标、最新矛盾、当前局势；
3) 禁止新增设定。

历史材料：
{raw_context[:6000]}
"""
            summary = self.llm.generate(
                prompt=prompt,
                system_prompt="你是网文剧情编辑，擅长做高密度历史回顾。"
            )
            return "历史回顾（简化）:\n" + (summary or raw_context[:800])
        except Exception:
            return "历史回顾（简化）:\n" + raw_context[:800]

    def _extract_character_mentions(self, text: str, limit: int = 8) -> List[str]:
        if not text:
            return []
        names = re.findall(r'[\u4e00-\u9fff]{2,4}', text)
        stopwords = {"我们", "他们", "这里", "这个", "那个", "自己", "什么", "不是", "可以", "已经"}
        freq: Dict[str, int] = {}
        for n in names:
            if n in stopwords:
                continue
            freq[n] = freq.get(n, 0) + 1
        ranked = sorted(freq.items(), key=lambda x: x[1], reverse=True)
        return [name for name, _ in ranked[:limit]]

    def _build_previous_chapter_detail_context(self, chapters_in_novel: List[Chapter], current_index: int) -> str:
        if current_index <= 0:
            return "上章内容概述：首章，无上一章。"
        prev_chapter = chapters_in_novel[current_index - 1]
        prev_outline = prev_chapter.outline or ""
        prev_tail = self._extract_tail_context(prev_chapter.content, 380)
        fallback_characters = self._extract_character_mentions(prev_chapter.content, limit=6)
        summary_json = None
        try:
            prompt = f"""请提炼上一章信息并输出JSON。
上一章标题：{prev_chapter.title}
上一章大纲：{prev_outline[:1400]}
上一章正文：{(prev_chapter.content or '')[:7000]}

输出格式：
{{
  "story_overview": "100字内概述",
  "important_events": ["事件1","事件2","事件3"],
  "key_characters": ["角色A","角色B"]
}}
"""
            raw = self.llm.generate(
                prompt=prompt,
                system_prompt="你是网文编辑，请只提炼已出现信息，禁止虚构。"
            )
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            summary_json = json.loads(payload)
        except Exception:
            summary_json = None
        if not summary_json:
            overview = f"{prev_chapter.title}承接主线推进，重点见大纲与结尾。"
            events = [x for x in [prev_outline[:80], prev_tail[:80]] if x]
            characters = fallback_characters
        else:
            overview = str(summary_json.get("story_overview", "")).strip()
            events = [str(x).strip() for x in summary_json.get("important_events", []) if str(x).strip()][:6]
            characters = [str(x).strip() for x in summary_json.get("key_characters", []) if str(x).strip()][:8]
            if not characters:
                characters = fallback_characters
        return (
            f"上章内容概述（详细）\n"
            f"- 上章标题：{prev_chapter.title}\n"
            f"- 上章故事概述：{overview}\n"
            f"- 上章重要事情：{'；'.join(events) if events else '无'}\n"
            f"- 上章关键角色：{'、'.join(characters) if characters else '无'}\n"
            f"- 上章最后段落：\n{prev_tail}"
        )

    def _build_continuity_context(
        self,
        chapters_in_novel: List[Chapter],
        current_index: int,
        ctx_mgr: ContextManager
    ) -> str:
        if current_index <= 0:
            return "连续性上下文：首章或无前文。"
        recent = chapters_in_novel[max(0, current_index - 3):current_index]
        parts = []
        for ch in recent:
            parts.append(
                f"[{ch.title}] 大纲摘要：{(ch.outline or '')[:280]}\n"
                f"正文收束：{self._extract_tail_context(ch.content, 240)}"
            )
        latest_snapshot = ctx_mgr.get_latest_snapshot()
        snapshot_line = ""
        if latest_snapshot:
            snapshot_line = f"\n最近快照：{json.dumps(latest_snapshot.story_state, ensure_ascii=False)[:400]}"
        open_todos = ctx_mgr.get_open_todos()
        todo_line = ""
        if open_todos:
            todo_line = "\n未收束线索：\n" + "\n".join([f"- {t.description}" for t in open_todos[:8]])
        return "跨章节连续性信息：\n" + "\n\n".join(parts) + snapshot_line + todo_line

    def _build_rhythm_guardrails(self, chapter: Chapter, novel: Novel, chapter_index: int) -> str:
        phase = "前期建钩子"
        if chapter_index >= max(2, novel.total_chapters // 3):
            phase = "中期抬冲突"
        if chapter_index >= max(4, int(novel.total_chapters * 0.7)):
            phase = "后期收束与反转"
        return (
            f"当前连载阶段：{phase}\n"
            "节奏硬要求：\n"
            "1) 本章至少有1个明确冲突升级点。\n"
            "2) 结尾必须有下一章驱动力（悬念/反转/倒计时）。\n"
            "3) 禁止空转场景连续超过2段。\n"
            "4) 每章至少推进一条主线或关键角色关系。"
        )

    def _can_pass_logic_gate(
        self,
        logic_passed: bool,
        critical_story_issues: List[str],
        blocking_major_story_issues: List[str],
        scan_error: bool
    ) -> bool:
        return (
            logic_passed
            and not critical_story_issues
            and not blocking_major_story_issues
            and not scan_error
        )

    def _extract_author_style_context(self, novel: Novel) -> Dict[str, Any]:
        author_profile = novel.author_profile if isinstance(novel.author_profile, dict) else {}
        style_dna = author_profile.get("style_dna") if isinstance(author_profile.get("style_dna"), dict) else {}
        quality_gate = author_profile.get("quality_gate") if isinstance(author_profile.get("quality_gate"), dict) else {}
        return {
            "template_id": str(author_profile.get("template_id", "")),
            "template_name": str(author_profile.get("template_name", "")),
            "style_dna": style_dna,
            "quality_gate": quality_gate
        }

    @staticmethod
    def _split_sentences(content: str) -> List[str]:
        parts = re.split(r"[。！？!?]\s*", str(content or ""))
        return [p.strip() for p in parts if p and p.strip()]

    @staticmethod
    def _score_by_range(value: float, min_v: float, max_v: float, tolerance: float = 0.05) -> float:
        lo = float(min(min_v, max_v))
        hi = float(max(min_v, max_v))
        tol = max(float(tolerance), 0.01)
        if lo <= value <= hi:
            return 1.0
        diff = (lo - value) if value < lo else (value - hi)
        return max(0.0, 1.0 - diff / tol)

    def _run_style_dimension_scoring(self, chapter: Chapter, novel: Novel) -> Dict[str, Any]:
        content = str(chapter.content or "")
        total_chars = max(1, len(content))
        style_ctx = self._extract_author_style_context(novel)
        style_dna = style_ctx.get("style_dna", {})
        quality_gate = style_ctx.get("quality_gate", {})

        dialogue_spans = re.findall(r"“[^”]{1,120}”|\"[^\"]{1,120}\"", content)
        dialogue_chars = sum(len(x) for x in dialogue_spans)
        dialogue_ratio = min(1.0, dialogue_chars / total_chars)

        sentences = self._split_sentences(content)
        sentence_count = max(1, len(sentences))
        lengths = [len(x) for x in sentences] if sentences else [total_chars]
        short_ratio = sum(1 for x in lengths if x <= 18) / sentence_count
        medium_ratio = sum(1 for x in lengths if 19 <= x <= 38) / sentence_count
        long_ratio = max(0.0, 1.0 - short_ratio - medium_ratio)

        sensory_tokens = ["看", "听", "闻", "触", "冷", "热", "疼", "刺", "光", "影", "声"]
        metaphor_tokens = ["仿佛", "犹如", "宛如", "像", "似乎", "好比"]
        sensory_hits = sum(content.count(token) for token in sensory_tokens)
        metaphor_hits = sum(content.count(token) for token in metaphor_tokens)
        sensory_density = min(1.0, sensory_hits / sentence_count)
        metaphor_density = min(1.0, metaphor_hits / sentence_count)

        dna_sentence = style_dna.get("sentence_length_distribution", {})
        expected_short = float(dna_sentence.get("short_ratio", 0.45))
        expected_medium = float(dna_sentence.get("medium_ratio", 0.4))
        expected_long = float(dna_sentence.get("long_ratio", 0.15))
        sentence_diff = (
            abs(short_ratio - expected_short)
            + abs(medium_ratio - expected_medium)
            + abs(long_ratio - expected_long)
        ) / 3.0
        sentence_score = max(0.0, 1.0 - sentence_diff / 0.22)

        dialogue_range = style_dna.get("dialogue_ratio_range", [0.2, 0.45])
        sensory_range = style_dna.get("sensory_density_range", [0.08, 0.25])
        metaphor_range = style_dna.get("metaphor_density_range", [0.01, 0.08])
        dialogue_tolerance = float(quality_gate.get("dialogue_ratio_tolerance", 0.06) or 0.06)

        dialogue_score = self._score_by_range(
            dialogue_ratio,
            float(dialogue_range[0]) if isinstance(dialogue_range, list) and len(dialogue_range) == 2 else 0.2,
            float(dialogue_range[1]) if isinstance(dialogue_range, list) and len(dialogue_range) == 2 else 0.45,
            tolerance=max(0.03, dialogue_tolerance)
        )
        sensory_score = self._score_by_range(
            sensory_density,
            float(sensory_range[0]) if isinstance(sensory_range, list) and len(sensory_range) == 2 else 0.08,
            float(sensory_range[1]) if isinstance(sensory_range, list) and len(sensory_range) == 2 else 0.25,
            tolerance=0.08
        )
        metaphor_score = self._score_by_range(
            metaphor_density,
            float(metaphor_range[0]) if isinstance(metaphor_range, list) and len(metaphor_range) == 2 else 0.01,
            float(metaphor_range[1]) if isinstance(metaphor_range, list) and len(metaphor_range) == 2 else 0.08,
            tolerance=0.05
        )

        avg_sentence_length = sum(lengths) / max(1, len(lengths))
        readability_score = max(0.0, 1.0 - abs(avg_sentence_length - 24.0) / 24.0)
        lexical_diversity = min(1.0, len(set(content)) / max(1, total_chars))

        rhythm_score = round((0.6 * sentence_score + 0.4 * dialogue_score), 4)
        technique_score = round((0.55 * sensory_score + 0.45 * metaphor_score), 4)
        wording_score = round((0.7 * readability_score + 0.3 * lexical_diversity), 4)
        overall_score = round((rhythm_score + technique_score + wording_score) / 3.0, 4)

        return {
            "rhythm_score": rhythm_score,
            "technique_score": technique_score,
            "wording_score": wording_score,
            "overall_score": overall_score,
            "metrics": {
                "dialogue_ratio": round(dialogue_ratio, 4),
                "sentence_length_distribution": {
                    "short_ratio": round(short_ratio, 4),
                    "medium_ratio": round(medium_ratio, 4),
                    "long_ratio": round(long_ratio, 4)
                },
                "sensory_density": round(sensory_density, 4),
                "metaphor_density": round(metaphor_density, 4),
                "avg_sentence_length": round(avg_sentence_length, 2),
                "lexical_diversity": round(lexical_diversity, 4)
            },
            "target": {
                "dialogue_ratio_range": dialogue_range,
                "sensory_density_range": sensory_range,
                "metaphor_density_range": metaphor_range,
                "readability_threshold": float(quality_gate.get("readability_threshold", 0.7) or 0.7)
            },
            "tolerance": {
                "dialogue_ratio_tolerance": dialogue_tolerance
            },
            "scan_error": False,
            "error_code": None
        }

    def _run_suspense_llm_audit(self, chapter: Chapter, novel: Novel) -> Dict[str, Any]:
        content = str(chapter.content or "")
        if not content.strip():
            return {
                "suspense_score": 0,
                "evidence": [],
                "summary": "章节内容为空，无法执行悬念评估。",
                "scan_error": True,
                "error_code": "EMPTY_CONTENT"
            }
        prompt = f"""请作为网文悬念评审，评估以下章节的悬念推进质量，只输出JSON。
小说：{novel.title}
题材：{novel.genre}

章节正文：
{content[:6000]}

输出格式：
{{
  "suspense_score": 0,
  "summary": "一句话结论",
  "evidence": [
    {{"snippet": "证据片段", "reason": "为何支撑评分"}}
  ]
}}
"""
        try:
            raw = self.llm.generate(
                prompt=prompt,
                system_prompt="你是网文悬念评审编辑，擅长识别钩子、延迟揭示和章末驱动。",
                temperature=0.2
            )
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            score = int(max(0, min(100, int(data.get("suspense_score", 0) or 0))))
            evidence_items = []
            for item in data.get("evidence", [])[:3]:
                if not isinstance(item, dict):
                    continue
                snippet = str(item.get("snippet", "")).strip()
                reason = str(item.get("reason", "")).strip()
                if snippet and reason:
                    evidence_items.append({"snippet": snippet[:120], "reason": reason[:120]})
            return {
                "suspense_score": score,
                "summary": str(data.get("summary", "")).strip(),
                "evidence": evidence_items,
                "scan_error": False,
                "error_code": None
            }
        except Exception:
            suspense_tokens = ["却", "忽然", "然而", "谜", "真相", "悬", "反转", "问号", "？", "?", "下一刻"]
            hit_count = sum(content.count(token) for token in suspense_tokens)
            heuristic_score = int(max(35, min(82, 35 + hit_count * 4)))
            tail = self._extract_tail_context(content, char_limit=140, min_chars=100)
            return {
                "suspense_score": heuristic_score,
                "summary": "LLM悬念评估解析失败，使用启发式分值作为降级结果。",
                "evidence": [
                    {
                        "snippet": tail[:120],
                        "reason": "使用章末片段作为悬念证据回退。"
                    }
                ] if tail else [],
                "scan_error": True,
                "error_code": "SUSPENSE_AUDIT_DEGRADED"
            }

    def _build_style_prompt_gate(
        self,
        style_report: Dict[str, Any],
        suspense_report: Dict[str, Any],
        novel: Novel
    ) -> Dict[str, Any]:
        style_ctx = self._extract_author_style_context(novel)
        quality_gate = style_ctx.get("quality_gate", {})
        base_style_threshold = float(getattr(self, "style_prompt_gate_min_score", 0.62))
        template_style_threshold = float(quality_gate.get("style_similarity_threshold", base_style_threshold) or base_style_threshold)
        style_threshold = max(base_style_threshold, template_style_threshold - 0.2)
        suspense_threshold = int(getattr(self, "style_prompt_gate_min_suspense_score", 68))

        style_score = float(style_report.get("overall_score", 0.0) or 0.0)
        suspense_score = int(suspense_report.get("suspense_score", 0) or 0)
        has_template_constraints = bool(
            style_ctx.get("template_id")
            or style_ctx.get("style_dna")
            or style_ctx.get("quality_gate")
        )

        hints: List[str] = []
        if not has_template_constraints:
            return {
                "level": str(getattr(self, "style_prompt_gate_level", "prompt") or "prompt"),
                "triggered": False,
                "hints": [],
                "thresholds": {
                    "style_score": round(style_threshold, 4),
                    "suspense_score": suspense_threshold
                },
                "scores": {
                    "style_score": round(style_score, 4),
                    "suspense_score": suspense_score
                }
            }
        if style_score < style_threshold:
            hints.append(
                f"风格三维综合分 {style_score:.2f} 低于提示阈值 {style_threshold:.2f}，建议执行轻量风格修订。"
            )
        if suspense_score < suspense_threshold:
            hints.append(
                f"悬念分 {suspense_score} 低于提示阈值 {suspense_threshold}，建议增强章末驱动力与问题链。"
            )

        return {
            "level": str(getattr(self, "style_prompt_gate_level", "prompt") or "prompt"),
            "triggered": bool(hints),
            "hints": hints,
            "thresholds": {
                "style_score": round(style_threshold, 4),
                "suspense_score": suspense_threshold
            },
            "scores": {
                "style_score": round(style_score, 4),
                "suspense_score": suspense_score
            }
        }

    def _run_style_revision_logic_regression(
        self,
        chapter: Chapter,
        logic_guard: LogicGuard,
        novel: Novel,
        prev_context: str,
        continuity_context: str,
        hard_constraints: str,
        involved_entities: List[str]
    ) -> Dict[str, Any]:
        logic_result = logic_guard.check_consistency(chapter.content, involved_entities)
        quality_scan = self._run_story_quality_scan(
            chapter=chapter,
            novel=novel,
            prev_context=prev_context,
            continuity_context=continuity_context,
            hard_constraints=hard_constraints
        )
        critical_story_issues = quality_scan.get("critical", [])
        blocking_major_story_issues = quality_scan.get("blocking_major", [])
        scan_error = bool(quality_scan.get("scan_error", False))
        passed = self._can_pass_logic_gate(
            logic_passed=bool(logic_result.get("passed", False)),
            critical_story_issues=critical_story_issues,
            blocking_major_story_issues=blocking_major_story_issues,
            scan_error=scan_error
        )
        return {
            "passed": passed,
            "logic_result": logic_result,
            "quality_scan": quality_scan,
            "critical_story_issues": critical_story_issues,
            "blocking_major_story_issues": blocking_major_story_issues,
            "scan_error": scan_error,
            "error_code": quality_scan.get("error_code")
        }

    def _run_story_quality_scan(
        self,
        chapter: Chapter,
        novel: Novel,
        prev_context: str,
        continuity_context: str,
        hard_constraints: str
    ) -> Dict[str, Any]:
        prompt = f"""请审查以下章节是否存在连续性和节奏问题，仅输出JSON。
小说：{novel.title}
题材：{novel.genre}
上一章上下文：{prev_context[:800]}
跨章节连续性：{continuity_context[:1200]}
硬约束：{hard_constraints[:1200]}

本章正文：
{chapter.content[:6000]}

输出格式：
{{
  "critical": ["会导致设定冲突或主线断裂的问题"],
  "blocking_major": ["会阻断放行的重大问题，如承接断裂、关键伏笔失效、角色动机缺失导致主线无法成立"],
  "non_blocking_major": ["不阻断放行但建议修复的重大问题，如节奏拖沓、表达重复、过渡生硬"],
  "minor": ["可优化项"]
}}
"""
        try:
            raw = self.llm.generate(
                prompt=prompt,
                system_prompt="你是网文总编，擅长识别章节割裂、角色漂移、节奏塌陷。"
            )
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            blocking_major = [str(x) for x in data.get("blocking_major", []) if x][:6]
            non_blocking_major = [str(x) for x in data.get("non_blocking_major", []) if x][:6]
            legacy_major = [str(x) for x in data.get("major", []) if x][:6]
            if not blocking_major and legacy_major:
                blocking_major = legacy_major
            return {
                "critical": [str(x) for x in data.get("critical", []) if x][:5],
                "blocking_major": blocking_major,
                "non_blocking_major": non_blocking_major,
                "minor": [str(x) for x in data.get("minor", []) if x][:6],
                "scan_error": False,
                "error_code": None
            }
        except json.JSONDecodeError as e:
            logger.warning(
                f"Story quality scan parse failed for chapter {chapter.id}: {e}"
            )
            return {
                "critical": [],
                "blocking_major": [],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": True,
                "error_code": "QUALITY_SCAN_PARSE_ERROR"
            }
        except Exception as e:
            logger.warning(
                f"Story quality scan execution failed for chapter {chapter.id}: {e}"
            )
            return {
                "critical": [],
                "blocking_major": [],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": True,
                "error_code": "QUALITY_SCAN_EXECUTION_ERROR"
            }

    def _run_post_repair_full_chapter_review(
        self,
        chapter: Chapter,
        novel: Novel,
        prev_context: str,
        continuity_context: str,
        hard_constraints: str
    ) -> Dict[str, Any]:
        prompt = f"""请对修复后的章节做全章复核，仅输出JSON。
小说：{novel.title}
题材：{novel.genre}
上一章上下文：{prev_context[:900]}
跨章节连续性：{continuity_context[:1400]}
硬约束：{hard_constraints[:1400]}

本章正文：
{chapter.content[:7000]}

输出格式：
{{
  "consistency_issues": ["人物状态、设定、时空连续性问题"],
  "fluency_issues": ["通顺性问题"],
  "transition_issues": ["段落衔接或叙事断裂问题"],
  "tone_issues": ["叙事语气偏移问题"]
}}
"""
        try:
            raw = self.llm.generate(
                prompt=prompt,
                system_prompt="你是网文总编，负责全章一致性与通顺性复核。"
            )
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', raw)
            payload = match.group(1) if match else raw
            data = json.loads(payload)
            return {
                "consistency_issues": [str(x) for x in data.get("consistency_issues", []) if x][:6],
                "fluency_issues": [str(x) for x in data.get("fluency_issues", []) if x][:6],
                "transition_issues": [str(x) for x in data.get("transition_issues", []) if x][:6],
                "tone_issues": [str(x) for x in data.get("tone_issues", []) if x][:6],
                "scan_error": False,
                "error_code": None
            }
        except json.JSONDecodeError:
            return {
                "consistency_issues": [],
                "fluency_issues": [],
                "transition_issues": [],
                "tone_issues": [],
                "scan_error": True,
                "error_code": "POST_REPAIR_REVIEW_PARSE_ERROR"
            }
        except Exception:
            return {
                "consistency_issues": [],
                "fluency_issues": [],
                "transition_issues": [],
                "tone_issues": [],
                "scan_error": True,
                "error_code": "POST_REPAIR_REVIEW_EXECUTION_ERROR"
            }

    def _attempt_targeted_revision(
        self,
        chapter: Chapter,
        novel: Novel,
        issue_type: str,
        issues: List[Any],
        max_issue_count: int = 5,
        human_feedback: str = "",
        strategy: str = "minimal_patch",
        task: Optional[Task] = None
    ) -> bool:
        if not chapter.content:
            return False
        compact_issues = [str(i) for i in (issues or []) if i]
        compact_issues = compact_issues[:max_issue_count]
        if not compact_issues:
            return False
        issue_block = "\n".join([f"- {x}" for x in compact_issues])
        strategy_guidance = {
            "minimal_patch": "优先做最小补丁，仅改动命中的冲突句段。",
            "bridge_patch": "优先补桥接段，补足时间、地点、动机承接。",
            "local_rewrite": "允许局部重写相关段落，但保留其余段落与主线。",
            "constrained_rewrite": "允许受限重写整章，但必须保留关键事件、角色关系和章节目标。"
        }
        guidance = strategy_guidance.get(strategy, strategy_guidance["minimal_patch"])
        prompt = (
            f"请只修复以下{issue_type}，不要改动未涉及片段，不要重写整章。\n"
            f"修复清单：\n{issue_block}\n\n"
            f"当前修复策略：{strategy}，策略要求：{guidance}\n\n"
            "输出要求：\n"
            "1) 保留原有剧情主线与章节结构。\n"
            "2) 尽量最小化修改，仅替换冲突句段。\n"
            "3) 输出修复后的完整正文。\n\n"
            "4) 严禁输出任何解释、注释、修复说明、前言或后记。\n"
            "5) 严禁输出```代码块```或JSON。\n\n"
            f"当前正文：\n{chapter.content}"
        )
        if human_feedback:
            prompt += f"\n\n人工意见（必须优先满足）：\n{human_feedback}"
        try:
            style_revision_temp = self._resolve_stage_temperature(
                novel=novel,
                stage="style_revision",
                default_value=getattr(self, "style_revision_temperature", 0.35),
                clamp_range=(0.25, 0.45)
            )
            if task:
                self._record_temperature_trace(task=task, chapter=chapter, resolved=style_revision_temp)
            revised = self.llm.generate(
                prompt=prompt,
                system_prompt=f"你是小说定点修订编辑，正在修订《{novel.title}》({novel.genre})。",
                temperature=style_revision_temp["effective"]
            )
            revised_clean = self._sanitize_revision_output(revised)
            if revised_clean and len(revised_clean.strip()) >= max(100, int(len(chapter.content) * 0.5)):
                chapter.content = revised_clean.strip()
                chapter.word_count = self._count_text_units(chapter.content)
                return True
            return False
        except Exception as e:
            logger.warning(f"Targeted revision failed for {chapter.id}: {e}")
            return False

    def _sanitize_revision_output(self, raw_text: str) -> str:
        text = str(raw_text or "").strip()
        if not text:
            return ""
        fence = re.search(r"```(?:json|markdown|md|text)?\s*([\s\S]*?)\s*```", text)
        if fence:
            text = fence.group(1).strip()
        if text.startswith("{") and text.endswith("}"):
            try:
                data = json.loads(text)
                for key in ("polished_content", "content", "revised_content", "正文", "text"):
                    value = data.get(key)
                    if isinstance(value, str) and value.strip():
                        text = value.strip()
                        break
            except Exception:
                pass
        if re.match(r"^[（(]\s*注[:：]", text):
            blocks = re.split(r"\n\s*\n", text, maxsplit=1)
            if len(blocks) == 2 and len(blocks[0]) <= 1500:
                text = blocks[1].strip()
        chapter_heading = re.search(r"(?m)^(?:#\s*)?第\s*\d+\s*章", text)
        if chapter_heading and chapter_heading.start() > 0:
            lead = text[:chapter_heading.start()]
            if any(token in lead for token in ["修复", "策略", "说明", "输出", "桥接", "冲突句段"]):
                text = text[chapter_heading.start():].lstrip()
        while True:
            lines = text.splitlines()
            if not lines:
                break
            first = lines[0].strip()
            if not first:
                text = "\n".join(lines[1:]).lstrip()
                continue
            if first.startswith(("注：", "说明：", "修复说明", "以下为修复后正文", "以下是修复后正文", "（注：", "(注:")):
                text = "\n".join(lines[1:]).lstrip()
                continue
            break
        return text.strip()

    def cleanup_revision_pollution(self, novel_id: str) -> Dict[str, Any]:
        novel = self.novels.get(novel_id)
        if not novel:
            return {"status": "error", "message": "Novel not found"}
        chapters = self.get_chapters_by_novel_id(novel_id)
        changed = []
        for chapter in chapters:
            original = str(chapter.content or "")
            cleaned = self._sanitize_revision_output(original)
            if cleaned and cleaned != original:
                chapter.content = cleaned
                chapter.word_count = self._count_text_units(chapter.content)
                changed.append({"chapter_id": chapter.id, "title": chapter.title})
        if changed:
            self._save_state()
        return {"status": "ok", "novel_id": novel_id, "changed_count": len(changed), "changed_chapters": changed}

    def _collect_post_review_signatures(self, review_result: Dict[str, Any]) -> List[str]:
        signatures: List[str] = []
        review_mapping = [
            ("post_repair_consistency", review_result.get("consistency_issues", [])),
            ("post_repair_fluency", review_result.get("fluency_issues", [])),
            ("post_repair_transition", review_result.get("transition_issues", [])),
            ("post_repair_tone", review_result.get("tone_issues", []))
        ]
        for rule, issues in review_mapping:
            for issue in issues or []:
                signatures.append(self._issue_signature({"rule": rule, "description": issue}))
        if review_result.get("scan_error"):
            signatures.append(
                self._issue_signature(
                    {
                        "rule": "post_repair_scan_error",
                        "description": review_result.get("error_code")
                    }
                )
            )
        ordered = []
        seen = set()
        for sign in signatures:
            if sign and sign not in seen:
                ordered.append(sign)
                seen.add(sign)
        return ordered

    def _validate_repair_candidate(
        self,
        task: Task,
        chapter: Chapter,
        novel: Novel,
        pre_issue_signatures: List[str],
        prev_context: str,
        continuity_context: str,
        hard_constraints: str,
        repair_strategy: str
    ) -> bool:
        previous_content = str(task.artifacts.get("auto_repair_previous_content", "") or "")
        previous_feedback = str(task.artifacts.get("auto_repair_previous_feedback", "") or "")
        previous_word_count = int(task.artifacts.get("auto_repair_previous_word_count", chapter.word_count))
        review_result = self._run_post_repair_full_chapter_review(
            chapter=chapter,
            novel=novel,
            prev_context=prev_context,
            continuity_context=continuity_context,
            hard_constraints=hard_constraints
        )
        post_signatures = self._collect_post_review_signatures(review_result)
        pre_signature_set = set(pre_issue_signatures or [])
        introduced_signatures = [x for x in post_signatures if x not in pre_signature_set]
        introduced_count = len(introduced_signatures)
        task.artifacts["auto_repair_last_post_review"] = review_result
        task.artifacts["auto_repair_last_introduced_count"] = introduced_count
        self.event_logger.log(
            "AUTO_REPAIR_POST_REVIEW",
            task.chapter_id,
            task.state.value,
            strategy=repair_strategy,
            introduced_issue_count=introduced_count,
            threshold=self.auto_repair_post_review_new_issue_threshold,
            scan_error=bool(review_result.get("scan_error")),
            error_code=review_result.get("error_code")
        )
        if introduced_count > self.auto_repair_post_review_new_issue_threshold:
            chapter.content = previous_content
            chapter.feedback = previous_feedback
            chapter.word_count = previous_word_count
            prev_strategy, upgraded_strategy = self._upgrade_repair_strategy(task)
            self.event_logger.log(
                "AUTO_REPAIR_CANDIDATE_ROLLBACK",
                task.chapter_id,
                task.state.value,
                reason="new_issue_threshold_exceeded",
                introduced_issue_count=introduced_count,
                threshold=self.auto_repair_post_review_new_issue_threshold,
                from_strategy=prev_strategy,
                to_strategy=upgraded_strategy
            )
            chapter.feedback = (
                (chapter.feedback or "")
                + f"\n\n候选回滚：修复后全章复核新增问题数={introduced_count}，"
                f"超过阈值={self.auto_repair_post_review_new_issue_threshold}，已回滚并升级策略。"
            )
            chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
            return False
        return True

    def _collect_issue_signatures(
        self,
        logic_conflicts: List[Any],
        critical_story_issues: List[Any],
        blocking_major_story_issues: List[Any],
        non_blocking_major_story_issues: List[Any],
        scan_error_code: Optional[str]
    ) -> List[str]:
        signatures: List[str] = []
        for issue in (logic_conflicts or []):
            signatures.append(self._issue_signature(issue))
        for issue in (critical_story_issues or []):
            signatures.append(self._issue_signature({"rule": "critical", "description": issue}))
        for issue in (blocking_major_story_issues or []):
            signatures.append(self._issue_signature({"rule": "blocking_major", "description": issue}))
        for issue in (non_blocking_major_story_issues or []):
            signatures.append(self._issue_signature({"rule": "non_blocking_major", "description": issue}))
        if scan_error_code:
            signatures.append(self._issue_signature({"rule": "scan_error", "description": scan_error_code}))
        ordered = []
        seen = set()
        for sign in signatures:
            if sign and sign not in seen:
                ordered.append(sign)
                seen.add(sign)
        return ordered

    def _issue_signature(self, issue: Any) -> str:
        if isinstance(issue, dict):
            given_signature = str(issue.get("signature", "")).strip()
            if given_signature:
                return given_signature
            issue_text = "|".join([
                str(issue.get("rule", "")).strip(),
                str(issue.get("severity", "")).strip(),
                str(issue.get("description", "")).strip(),
                str(issue.get("evidence_span", "")).strip()
            ])
        else:
            issue_text = str(issue).strip()
        if not issue_text:
            return ""
        return hashlib.sha1(issue_text.encode("utf-8")).hexdigest()[:16]

    def _update_issue_stagnation(self, task: Task, issue_signatures: List[str]) -> int:
        current = sorted(issue_signatures)
        previous = sorted([str(x) for x in task.artifacts.get("last_issue_signatures", []) if x])
        stagnant_rounds = int(task.artifacts.get("issue_stagnant_rounds", 0))
        if current and current == previous:
            stagnant_rounds += 1
        else:
            stagnant_rounds = 0
        task.artifacts["last_issue_signatures"] = current
        task.artifacts["issue_stagnant_rounds"] = stagnant_rounds
        return stagnant_rounds

    def _get_repair_strategy(self, task: Task) -> str:
        index = int(task.artifacts.get("repair_strategy_index", 0))
        index = max(0, min(index, len(self.auto_repair_strategy_chain) - 1))
        task.artifacts["repair_strategy_index"] = index
        return self.auto_repair_strategy_chain[index]

    def _upgrade_repair_strategy(self, task: Task) -> Tuple[str, str]:
        current_index = int(task.artifacts.get("repair_strategy_index", 0))
        current_index = max(0, min(current_index, len(self.auto_repair_strategy_chain) - 1))
        next_index = min(current_index + 1, len(self.auto_repair_strategy_chain) - 1)
        task.artifacts["repair_strategy_index"] = next_index
        return self.auto_repair_strategy_chain[current_index], self.auto_repair_strategy_chain[next_index]

    def _compute_issue_score(
        self,
        logic_conflicts: List[Any],
        critical_story_issues: List[Any],
        blocking_major_story_issues: List[Any],
        non_blocking_major_story_issues: List[Any],
        scan_error: bool
    ) -> int:
        return (
            len(logic_conflicts or []) * 20
            + len(critical_story_issues or []) * 120
            + len(blocking_major_story_issues or []) * 80
            + len(non_blocking_major_story_issues or []) * 10
            + (250 if scan_error else 0)
        )

    def _update_best_candidate(
        self,
        task: Task,
        chapter: Chapter,
        logic_conflicts: List[Any],
        critical_story_issues: List[Any],
        blocking_major_story_issues: List[Any],
        non_blocking_major_story_issues: List[Any],
        scan_error: bool
    ) -> int:
        score = self._compute_issue_score(
            logic_conflicts=logic_conflicts,
            critical_story_issues=critical_story_issues,
            blocking_major_story_issues=blocking_major_story_issues,
            non_blocking_major_story_issues=non_blocking_major_story_issues,
            scan_error=scan_error
        )
        best_score = task.artifacts.get("auto_repair_best_score")
        if best_score is None or score < int(best_score):
            task.artifacts["auto_repair_best_score"] = score
            task.artifacts["auto_repair_best_content"] = chapter.content
            task.artifacts["auto_repair_best_word_count"] = chapter.word_count
            task.artifacts["auto_repair_best_feedback"] = chapter.feedback or ""
            task.artifacts["auto_repair_best_strategy"] = self._get_repair_strategy(task)
            task.artifacts["auto_repair_best_round"] = int(task.artifacts.get("auto_repair_total_round", 0))
            best_score = score
        return int(best_score)

    def _append_auto_repair_issue_curve(
        self,
        task: Task,
        round_index: int,
        strategy: str,
        issue_score: int,
        logic_conflict_count: int,
        critical_count: int,
        blocking_major_count: int,
        non_blocking_major_count: int,
        scan_error: bool,
        error_code: Optional[str]
    ) -> List[Dict[str, Any]]:
        history = [
            item for item in task.artifacts.get("auto_repair_issue_curve", [])
            if isinstance(item, dict)
        ]
        history.append(
            {
                "round": int(round_index),
                "strategy": strategy,
                "issue_score": int(issue_score),
                "logic_conflict_count": int(logic_conflict_count),
                "critical_count": int(critical_count),
                "blocking_major_count": int(blocking_major_count),
                "non_blocking_major_count": int(non_blocking_major_count),
                "scan_error": bool(scan_error),
                "error_code": error_code
            }
        )
        task.artifacts["auto_repair_issue_curve"] = history[-20:]
        return task.artifacts["auto_repair_issue_curve"]

    def _finalize_budget_exhausted(self, task: Task, chapter: Chapter, current_score: int):
        best_content = str(task.artifacts.get("auto_repair_best_content", "") or "")
        best_feedback = str(task.artifacts.get("auto_repair_best_feedback", "") or "")
        best_score = int(task.artifacts.get("auto_repair_best_score", current_score))
        best_strategy = str(task.artifacts.get("auto_repair_best_strategy", self._get_repair_strategy(task)))
        best_round = int(task.artifacts.get("auto_repair_best_round", task.artifacts.get("auto_repair_total_round", 0)))
        if best_content:
            chapter.content = best_content
            chapter.word_count = int(task.artifacts.get("auto_repair_best_word_count", chapter.word_count))
            if best_feedback:
                chapter.feedback = best_feedback
        chapter.feedback = (
            (chapter.feedback or "")
            + f"\n\n自动修复已达总轮次预算({self.auto_repair_total_budget})，"
            f"已选择最佳候选版本并结束自动流程。"
            f"best_score={best_score}, best_round={best_round}, best_strategy={best_strategy}"
        )
        task.artifacts["auto_repair_termination_reason"] = "budget_exhausted"
        chapter.review_highlights = self._extract_feedback_highlights(chapter.feedback)
        self.event_logger.log(
            "AUTO_REPAIR_BUDGET_EXHAUSTED",
            task.chapter_id,
            task.state.value,
            total_round=int(task.artifacts.get("auto_repair_total_round", 0)),
            budget=self.auto_repair_total_budget,
            best_score=best_score,
            best_round=best_round,
            best_strategy=best_strategy,
            terminate_reason="budget_exhausted",
            output_path="logic_verifying->needs_review"
        )

    def _sync_graph_from_content(self, chapter: Chapter, kg: KnowledgeGraph, refresh_chapter: bool = False) -> Dict[str, Any]:
        logger.info("Running Graph Updater...")
        graph_result = self.graph_updater.run({
            "content": chapter.content,
            "chapter_id": chapter.id,
            "chapter_title": chapter.title,
            "chapter_timestamp": datetime.now().isoformat()
        })
        if not graph_result.get("success"):
            return {
                "success": False,
                "error": graph_result.get("error", "unknown error"),
            }

        data = graph_result.get("data", {})
        if refresh_chapter:
            kg.remove_relations_by_chapter(chapter.id, prune_orphan_entities=True)
        entity_count = 0
        relation_count = 0
        for ent in data.get("entities", []):
            kg.add_entity(Entity(**ent))
            entity_count += 1
        for rel in data.get("relations", []):
            if "properties" not in rel or not isinstance(rel["properties"], dict):
                rel["properties"] = {}
            rel["properties"].setdefault("weight", 0.6)
            rel["properties"].setdefault("timestamp", datetime.now().isoformat())
            rel["properties"].setdefault("chapter_id", chapter.id)
            rel["properties"].setdefault("chapter_title", chapter.title)
            kg.add_relation(Relation(**rel))
            relation_count += 1
        logger.info(f"Graph synced for chapter {chapter.id}: +{entity_count} entities, +{relation_count} relations")
        return {"success": True, "entity_count": entity_count, "relation_count": relation_count}
