import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.models import Chapter, Novel
from src.scheduler import SchedulerEngine


class FakeLLM:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def generate(self, prompt, system_prompt):
        if self.error is not None:
            raise self.error
        return self.response


def _build_scheduler_with_llm(llm):
    scheduler = SchedulerEngine.__new__(SchedulerEngine)
    scheduler.llm = llm
    return scheduler


def _build_inputs():
    chapter = Chapter(novel_id="n1", title="第1章", content="正文")
    novel = Novel(title="测试小说", genre="都市", total_chapters=20)
    return chapter, novel


def test_story_quality_scan_returns_structured_result():
    llm = FakeLLM(
        response='{"critical":["设定冲突"],"blocking_major":["承接断裂"],"non_blocking_major":["节奏拖沓"],"minor":["句式重复"]}'
    )
    scheduler = _build_scheduler_with_llm(llm)
    chapter, novel = _build_inputs()

    result = scheduler._run_story_quality_scan(chapter, novel, "", "", "")

    assert result["critical"] == ["设定冲突"]
    assert result["blocking_major"] == ["承接断裂"]
    assert result["non_blocking_major"] == ["节奏拖沓"]
    assert result["minor"] == ["句式重复"]
    assert result["scan_error"] is False
    assert result["error_code"] is None


def test_story_quality_scan_compat_legacy_major_as_blocking():
    llm = FakeLLM(response='{"critical":[],"major":["旧版重大问题"],"minor":[]}')
    scheduler = _build_scheduler_with_llm(llm)
    chapter, novel = _build_inputs()

    result = scheduler._run_story_quality_scan(chapter, novel, "", "", "")

    assert result["blocking_major"] == ["旧版重大问题"]
    assert result["non_blocking_major"] == []
    assert result["scan_error"] is False


def test_story_quality_scan_parse_error_is_observable():
    llm = FakeLLM(response='{"critical": [}')
    scheduler = _build_scheduler_with_llm(llm)
    chapter, novel = _build_inputs()

    result = scheduler._run_story_quality_scan(chapter, novel, "", "", "")

    assert result["scan_error"] is True
    assert result["error_code"] == "QUALITY_SCAN_PARSE_ERROR"
    assert result["critical"] == []
    assert result["blocking_major"] == []


def test_logic_gate_requires_no_critical_no_blocking_major_and_no_scan_error():
    scheduler = _build_scheduler_with_llm(FakeLLM(response="{}"))

    assert scheduler._can_pass_logic_gate(True, [], [], False) is True
    assert scheduler._can_pass_logic_gate(True, ["critical"], [], False) is False
    assert scheduler._can_pass_logic_gate(True, [], ["blocking"], False) is False
    assert scheduler._can_pass_logic_gate(True, [], [], True) is False
    assert scheduler._can_pass_logic_gate(False, [], [], False) is False


def test_style_dimension_scoring_returns_three_dimensions_and_metrics():
    scheduler = _build_scheduler_with_llm(FakeLLM(response="{}"))
    chapter = Chapter(
        novel_id="n1",
        title="第1章",
        content="“你听见了吗？”林渡压低声音。夜雨砸在窗沿，像细碎的钉子。"
    )
    novel = Novel(
        title="测试小说",
        genre="悬疑",
        total_chapters=20,
        author_profile={
            "style_dna": {
                "sentence_length_distribution": {"short_ratio": 0.5, "medium_ratio": 0.35, "long_ratio": 0.15},
                "dialogue_ratio_range": [0.2, 0.5],
                "sensory_density_range": [0.1, 0.5],
                "metaphor_density_range": [0.01, 0.2]
            },
            "quality_gate": {
                "style_similarity_threshold": 0.8,
                "dialogue_ratio_tolerance": 0.08,
                "readability_threshold": 0.7,
                "required_checks": ["suspense_chain"]
            }
        }
    )

    result = scheduler._run_style_dimension_scoring(chapter, novel)

    assert 0 <= result["rhythm_score"] <= 1
    assert 0 <= result["technique_score"] <= 1
    assert 0 <= result["wording_score"] <= 1
    assert 0 <= result["overall_score"] <= 1
    assert "dialogue_ratio" in result["metrics"]
    assert result["scan_error"] is False


def test_style_prompt_gate_is_prompt_level_and_non_blocking_by_design():
    scheduler = _build_scheduler_with_llm(FakeLLM(response="{}"))
    scheduler.style_prompt_gate_level = "prompt"
    scheduler.style_prompt_gate_min_score = 0.62
    scheduler.style_prompt_gate_min_suspense_score = 68

    novel = Novel(
        title="测试小说",
        genre="都市",
        total_chapters=20,
        author_profile={
            "template_id": "urban_warm_healing",
            "style_dna": {
                "sentence_length_distribution": {"short_ratio": 0.45, "medium_ratio": 0.4, "long_ratio": 0.15},
                "dialogue_ratio_range": [0.2, 0.45],
                "sensory_density_range": [0.08, 0.2],
                "metaphor_density_range": [0.01, 0.08]
            },
            "quality_gate": {
                "style_similarity_threshold": 0.82,
                "dialogue_ratio_tolerance": 0.06,
                "readability_threshold": 0.72,
                "required_checks": ["tone_consistency"]
            }
        }
    )
    style_report = {"overall_score": 0.4}
    suspense_report = {"suspense_score": 55}

    gate = scheduler._build_style_prompt_gate(style_report, suspense_report, novel)

    assert gate["level"] == "prompt"
    assert gate["triggered"] is True
    assert len(gate["hints"]) >= 1


def test_style_revision_logic_regression_can_detect_failure():
    scheduler = _build_scheduler_with_llm(FakeLLM(response="{}"))

    class LogicGuardLike:
        def check_consistency(self, content, involved_entities):
            return {"passed": False, "conflicts": ["角色时空冲突"]}

    scheduler._run_story_quality_scan = lambda *args, **kwargs: {
        "critical": ["设定冲突"],
        "blocking_major": [],
        "non_blocking_major": [],
        "minor": [],
        "scan_error": False,
        "error_code": None
    }

    chapter = Chapter(novel_id="n1", title="第1章", content="正文")
    novel = Novel(title="测试小说", genre="玄幻", total_chapters=20)

    result = scheduler._run_style_revision_logic_regression(
        chapter=chapter,
        logic_guard=LogicGuardLike(),
        novel=novel,
        prev_context="",
        continuity_context="",
        hard_constraints="",
        involved_entities=[]
    )

    assert result["passed"] is False
    assert result["critical_story_issues"] == ["设定冲突"]
