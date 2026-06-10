import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models import Chapter, ChapterState, Novel, Task
from src.scheduler import SchedulerEngine


class DummyEventLogger:
    def __init__(self):
        self.events = []

    def log(self, event_type, chapter_id, state, **kwargs):
        self.events.append(
            {
                "type": event_type,
                "chapter_id": chapter_id,
                "state": state,
                "details": kwargs
            }
        )


class DummyCheckpointManager:
    def save_checkpoint(self, chapter_id, state, data):
        return None


class DummyContextManager:
    def get_long_term_context_blocks(self, max_epochs=2, max_chars=2200):
        return {}

    def get_open_todos(self):
        return []

    def get_latest_snapshot(self):
        return None


class DummyKnowledgeBase:
    world_setting = None
    novel_dir = Path(".")

    def search(self, query):
        return ""


class DummyKnowledgeGraph:
    def __init__(self):
        self.entities = {}


class SequenceLogicGuard:
    def __init__(self, results):
        self._results = list(results)
        self._index = 0

    def check_consistency(self, content, involved_entities):
        if self._index < len(self._results):
            value = self._results[self._index]
            self._index += 1
            return value
        return self._results[-1]


def _build_scheduler():
    scheduler = SchedulerEngine.__new__(SchedulerEngine)
    scheduler.auto_repair_strategy_chain = [
        "minimal_patch",
        "bridge_patch",
        "local_rewrite",
        "constrained_rewrite"
    ]
    scheduler.auto_repair_total_budget = 3
    scheduler.auto_repair_stagnation_threshold = 1
    scheduler.auto_repair_post_review_new_issue_threshold = 1
    scheduler.event_logger = DummyEventLogger()
    return scheduler


def _build_logic_verify_scheduler(logic_results, quality_results):
    scheduler = _build_scheduler()
    scheduler.logic_retry_max_rounds = 6
    scheduler.compliance_retry_max_rounds = 0
    scheduler.chapters = {}
    scheduler.novels = {}
    scheduler.state = type("StateLike", (), {"queue": [], "active_chapter_id": None})()
    scheduler.checkpoint_manager = DummyCheckpointManager()
    scheduler.fact_checker = type("FactCheckerLike", (), {"run": lambda self, ctx: {"issues": []}})()
    scheduler.compliance = type("ComplianceLike", (), {"run": lambda self, ctx: {"passed": False, "feedback": "人工确认"}})()
    scheduler.final_review = type("FinalReviewLike", (), {"run": lambda self, ctx: {"raw_response": "{}"}})()
    scheduler._save_chapter_context_log = lambda **kwargs: None
    scheduler._build_historical_review_context = lambda *args, **kwargs: ""
    scheduler._build_previous_chapter_detail_context = lambda *args, **kwargs: ""
    scheduler._build_continuity_context = lambda *args, **kwargs: ""
    scheduler._build_story_constraints = lambda *args, **kwargs: ""
    scheduler._extract_tail_context = lambda *args, **kwargs: ""
    scheduler._count_text_units = lambda content: len(content or "")
    scheduler.get_chapters_by_novel_id = lambda novel_id: [
        chapter for chapter in scheduler.chapters.values() if chapter.novel_id == novel_id
    ]

    quality_queue = list(quality_results)

    def _quality_scan(*args, **kwargs):
        if quality_queue:
            return quality_queue.pop(0)
        return quality_results[-1]

    scheduler._run_story_quality_scan = _quality_scan
    scheduler._sync_graph_from_content = lambda chapter, kg, refresh_chapter=False: {"success": True}
    scheduler._check_and_create_next_chapter = lambda novel_id: None
    logic_guard = SequenceLogicGuard(logic_results)
    scheduler._get_core_systems = lambda novel_id: (
        DummyContextManager(),
        DummyKnowledgeBase(),
        DummyKnowledgeGraph(),
        logic_guard
    )
    return scheduler


def test_collect_issue_signatures_uses_existing_signature():
    scheduler = _build_scheduler()
    signatures = scheduler._collect_issue_signatures(
        logic_conflicts=[{"signature": "logic_sig_1", "description": "冲突A"}, "文本问题"],
        critical_story_issues=["关键冲突"],
        blocking_major_story_issues=["阻断问题"],
        non_blocking_major_story_issues=["非阻断问题"],
        scan_error_code="QUALITY_SCAN_PARSE_ERROR"
    )
    assert "logic_sig_1" in signatures
    assert len(signatures) == len(set(signatures))
    assert len(signatures) == 6


def test_issue_stagnation_counter_tracks_repeated_signatures():
    scheduler = _build_scheduler()
    task = Task(chapter_id="c1", state=ChapterState.LOGIC_VERIFYING)
    first_round = scheduler._update_issue_stagnation(task, ["a1", "a2"])
    second_round = scheduler._update_issue_stagnation(task, ["a1", "a2"])
    third_round = scheduler._update_issue_stagnation(task, ["a3"])
    assert first_round == 0
    assert second_round == 1
    assert third_round == 0


def test_upgrade_strategy_follows_chain_and_stops_at_last():
    scheduler = _build_scheduler()
    task = Task(chapter_id="c1", state=ChapterState.LOGIC_VERIFYING)
    assert scheduler._get_repair_strategy(task) == "minimal_patch"
    prev_a, next_a = scheduler._upgrade_repair_strategy(task)
    prev_b, next_b = scheduler._upgrade_repair_strategy(task)
    prev_c, next_c = scheduler._upgrade_repair_strategy(task)
    prev_d, next_d = scheduler._upgrade_repair_strategy(task)
    assert (prev_a, next_a) == ("minimal_patch", "bridge_patch")
    assert (prev_b, next_b) == ("bridge_patch", "local_rewrite")
    assert (prev_c, next_c) == ("local_rewrite", "constrained_rewrite")
    assert (prev_d, next_d) == ("constrained_rewrite", "constrained_rewrite")


def test_finalize_budget_exhausted_restores_best_candidate():
    scheduler = _build_scheduler()
    chapter = Chapter(novel_id="n1", title="第1章", content="当前版本")
    chapter.word_count = 4
    task = Task(chapter_id=chapter.id, state=ChapterState.LOGIC_VERIFYING)
    task.artifacts["auto_repair_total_round"] = 3
    task.artifacts["auto_repair_best_score"] = 10
    task.artifacts["auto_repair_best_content"] = "最佳候选正文"
    task.artifacts["auto_repair_best_word_count"] = 6
    task.artifacts["auto_repair_best_feedback"] = "已有反馈"
    task.artifacts["auto_repair_best_strategy"] = "bridge_patch"
    task.artifacts["auto_repair_best_round"] = 2
    scheduler._finalize_budget_exhausted(task, chapter, current_score=30)
    assert chapter.content == "最佳候选正文"
    assert chapter.word_count == 6
    assert "自动修复已达总轮次预算" in (chapter.feedback or "")
    assert scheduler.event_logger.events[-1]["type"] == "AUTO_REPAIR_BUDGET_EXHAUSTED"


def test_collect_post_review_signatures_includes_scan_error():
    scheduler = _build_scheduler()
    signatures = scheduler._collect_post_review_signatures(
        {
            "consistency_issues": ["人物动机断裂"],
            "fluency_issues": ["句式重复"],
            "transition_issues": ["段落跳跃"],
            "tone_issues": ["语气突变"],
            "scan_error": True,
            "error_code": "POST_REPAIR_REVIEW_PARSE_ERROR"
        }
    )
    assert len(signatures) == 5
    assert len(signatures) == len(set(signatures))


def test_validate_repair_candidate_rolls_back_when_new_issues_exceed_threshold():
    scheduler = _build_scheduler()
    chapter = Chapter(novel_id="n1", title="第1章", content="修复后正文")
    chapter.word_count = 10
    chapter.feedback = "修复中反馈"
    task = Task(chapter_id=chapter.id, state=ChapterState.LOGIC_VERIFYING)
    task.artifacts["auto_repair_previous_content"] = "修复前正文"
    task.artifacts["auto_repair_previous_feedback"] = "修复前反馈"
    task.artifacts["auto_repair_previous_word_count"] = 6
    task.artifacts["repair_strategy_index"] = 0

    def _fake_review(*args, **kwargs):
        return {
            "consistency_issues": ["新增设定冲突A"],
            "fluency_issues": ["新增通顺问题B"],
            "transition_issues": [],
            "tone_issues": [],
            "scan_error": False,
            "error_code": None
        }

    scheduler._run_post_repair_full_chapter_review = _fake_review
    accepted = scheduler._validate_repair_candidate(
        task=task,
        chapter=chapter,
        novel=type("NovelLike", (), {"title": "测试小说", "genre": "都市"})(),
        pre_issue_signatures=[],
        prev_context="",
        continuity_context="",
        hard_constraints="",
        repair_strategy="minimal_patch"
    )
    assert accepted is False
    assert chapter.content == "修复前正文"
    assert chapter.feedback is not None and "候选回滚" in chapter.feedback
    assert task.artifacts["repair_strategy_index"] == 1
    assert scheduler.event_logger.events[-1]["type"] == "AUTO_REPAIR_CANDIDATE_ROLLBACK"


def test_regression_urban_carriage_conflict_converges_and_records_curve():
    scheduler = _build_logic_verify_scheduler(
        logic_results=[
            {
                "passed": False,
                "conflicts": [
                    {
                        "rule": "item_ownership",
                        "severity": "MAJOR",
                        "description": "都市设定中出现马车冲突",
                        "evidence_span": "王叔驾驶马车冲出长街"
                    }
                ]
            },
            {"passed": True, "conflicts": []}
        ],
        quality_results=[
            {
                "critical": [],
                "blocking_major": [],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": False,
                "error_code": None
            },
            {
                "critical": [],
                "blocking_major": [],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": False,
                "error_code": None
            }
        ]
    )
    chapter = Chapter(novel_id="n1", title="第1章", content="都市夜雨里，王叔驾驶马车冲出长街。", state=ChapterState.LOGIC_VERIFYING)
    novel = Novel(id="n1", title="城芯旧梦", genre="都市", total_chapters=20)
    task = Task(chapter_id=chapter.id, state=ChapterState.LOGIC_VERIFYING)
    scheduler.chapters[chapter.id] = chapter
    scheduler.novels[novel.id] = novel
    revision_calls = []

    def _fake_revision(**kwargs):
        revision_calls.append(kwargs.get("strategy"))
        chapter.content = "都市夜雨里，王叔改为驾驶电车离开长街。"
        chapter.word_count = len(chapter.content)
        return True

    scheduler._attempt_targeted_revision = _fake_revision
    scheduler._validate_repair_candidate = lambda **kwargs: True

    scheduler.process_task(task)
    assert task.state == ChapterState.LOGIC_VERIFYING
    assert task.artifacts["auto_repair_total_round"] == 1
    assert task.artifacts["auto_repair_issue_curve"][0]["logic_conflict_count"] == 1
    assert task.artifacts["auto_repair_issue_curve"][0]["issue_score"] == 20
    assert revision_calls == ["minimal_patch"]

    scheduler.process_task(task)
    assert task.state == ChapterState.COMPLETED
    assert chapter.state == ChapterState.COMPLETED
    assert task.artifacts["auto_repair_termination_reason"] == "converged"
    assert task.artifacts["auto_repair_issue_curve"] == []
    converge_event = next(event for event in scheduler.event_logger.events if event["type"] == "AUTO_REPAIR_CONVERGED")
    assert converge_event["details"]["output_path"] == "logic_verifying->compliance_reviewing"
    assert converge_event["details"]["final_issue_score"] == 0
    assert converge_event["details"]["issue_curve"][0]["issue_score"] == 20


def test_regression_wangshu_transition_break_upgrades_to_bridge_patch():
    scheduler = _build_logic_verify_scheduler(
        logic_results=[
            {"passed": True, "conflicts": []},
            {"passed": True, "conflicts": []},
            {"passed": True, "conflicts": []}
        ],
        quality_results=[
            {
                "critical": [],
                "blocking_major": ["王叔承接断裂：上一段在王府，下一段突然出现在城门外"],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": False,
                "error_code": None
            },
            {
                "critical": [],
                "blocking_major": ["王叔承接断裂：上一段在王府，下一段突然出现在城门外"],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": False,
                "error_code": None
            },
            {
                "critical": [],
                "blocking_major": [],
                "non_blocking_major": [],
                "minor": [],
                "scan_error": False,
                "error_code": None
            }
        ]
    )
    chapter = Chapter(novel_id="n2", title="第2章", content="王叔推门而入，下一段已在城门外对峙。", state=ChapterState.LOGIC_VERIFYING)
    novel = Novel(id="n2", title="王府风云", genre="都市", total_chapters=20)
    task = Task(chapter_id=chapter.id, state=ChapterState.LOGIC_VERIFYING)
    scheduler.chapters[chapter.id] = chapter
    scheduler.novels[novel.id] = novel
    revision_calls = []

    def _fake_revision(**kwargs):
        revision_calls.append(kwargs.get("strategy"))
        chapter.content = "王叔推门而出，沿街疾行至城门外，终于与巡防营对峙。"
        chapter.word_count = len(chapter.content)
        return True

    scheduler._attempt_targeted_revision = _fake_revision
    scheduler._validate_repair_candidate = lambda **kwargs: True

    scheduler.process_task(task)
    scheduler.process_task(task)
    scheduler.process_task(task)

    assert task.state == ChapterState.COMPLETED
    assert revision_calls[:2] == ["minimal_patch", "bridge_patch"]
    upgrade_event = next(event for event in scheduler.event_logger.events if event["type"] == "AUTO_REPAIR_STRATEGY_UPGRADE")
    assert upgrade_event["details"]["reason"] == "signature_stagnation"
    assert upgrade_event["details"]["to_strategy"] == "bridge_patch"
    converge_event = next(event for event in scheduler.event_logger.events if event["type"] == "AUTO_REPAIR_CONVERGED")
    curve = converge_event["details"]["issue_curve"]
    assert len(curve) == 2
    assert curve[0]["blocking_major_count"] == 1
    assert curve[1]["strategy"] == "bridge_patch"
