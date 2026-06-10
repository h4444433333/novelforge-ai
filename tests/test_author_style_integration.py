import json
import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import api
from src.main import app
from src.models import ChapterState
from src.core.author_template_repository import AuthorTemplateRepository


def _build_profile(template_id: str, template_name: str, genre_affinity: list[str], style_tags: list[str]) -> dict:
    return {
        "template_id": template_id,
        "template_name": template_name,
        "version": "1.0.0",
        "profile": {
            "genre_affinity": genre_affinity,
            "tone": "克制",
            "description": f"{template_name}风格模板"
        },
        "style_dna": {
            "sentence_length_distribution": {
                "short_ratio": 0.45,
                "medium_ratio": 0.45,
                "long_ratio": 0.10,
            },
            "dialogue_ratio_range": [0.25, 0.55],
            "sensory_density_range": [0.1, 0.3],
            "metaphor_density_range": [0.02, 0.09],
        },
        "generation_control": {
            "temperature_strategy": {
                "outlining": 0.4,
                "drafting": 0.85,
                "style_revision": 0.35,
                "final_polish": 0.5,
            }
        },
        "quality_gate": {
            "style_similarity_threshold": 0.8,
            "dialogue_ratio_tolerance": 0.08,
            "readability_threshold": 0.75,
            "required_checks": ["tone_consistency"],
        },
        "few_shot_samples": [
            {"scene_type": "开场", "text": "A"},
            {"scene_type": "收束", "text": "B"},
        ],
        "style_tags": style_tags,
    }


def _prepare_author_template_repo(tmp_path: Path) -> AuthorTemplateRepository:
    root = tmp_path / "authors"
    profiles = root / "profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    index_payload = {"version": "1.0.0", "updated_at": "2026-03-20T00:00:00", "templates": []}
    (root / "index.json").write_text(json.dumps(index_payload, ensure_ascii=False), encoding="utf-8")
    repo = AuthorTemplateRepository(templates_root=root)
    repo.import_skill_artifact(
        {
            "artifact_version": "1.0.0",
            "source": "author-style-factory",
            "operation": "upsert",
            "profile": _build_profile(
                template_id="manual_style",
                template_name="都市温暖治愈",
                genre_affinity=["都市", "现实"],
                style_tags=["治愈", "日常"],
            ),
            "index_patch": {"genre_affinity": ["都市", "现实"], "style_tags": ["治愈", "日常"]},
        }
    )
    repo.import_skill_artifact(
        {
            "artifact_version": "1.0.0",
            "source": "author-style-factory",
            "operation": "upsert",
            "profile": _build_profile(
                template_id="auto_style",
                template_name="悬疑快节奏反转",
                genre_affinity=["悬疑", "都市"],
                style_tags=["快节奏", "反转"],
            ),
            "index_patch": {"genre_affinity": ["悬疑", "都市"], "style_tags": ["快节奏", "反转"]},
        }
    )
    return repo


class FakeScheduler:
    def __init__(self):
        self.novels = {}
        self.chapters = {}
        self.state = SimpleNamespace(running=False, version="test", last_heartbeat=None, active_chapter_id=None, queue=[])

    def add_novel(self, novel):
        self.novels[novel.id] = novel

    def add_chapter(self, chapter):
        novel = self.novels[chapter.novel_id]
        author = novel.author_profile or {}
        chapter.content = (
            f"写作输出：模板={author.get('template_name', '默认')}，"
            f"来源={author.get('selection_source', 'manual')}"
        )
        chapter.feedback = "审核输出：通过（集成验证）"
        chapter.state = ChapterState.COMPLETED
        chapter.word_count = len(chapter.content)
        self.chapters[chapter.id] = chapter

    def get_novels(self):
        return list(self.novels.values())

    def get_chapters_by_novel_id(self, novel_id):
        return [c for c in self.chapters.values() if c.novel_id == novel_id]


def test_api_manual_and_auto_author_selection_flow_with_writing_review_output(
    tmp_path: Path,
    monkeypatch,
):
    repo = _prepare_author_template_repo(tmp_path)
    scheduler = FakeScheduler()
    monkeypatch.setattr(api, "author_template_repo", repo)
    monkeypatch.setattr(api, "scheduler", scheduler)
    client = TestClient(app)

    manual_resp = client.post(
        "/novels",
        json={
            "title": "手选作者测试",
            "genre": "都市",
            "genre_tags": ["治愈"],
            "author_profile_id": "manual_style",
            "author_selection_source": "manual",
            "total_chapters": 20,
        },
    )
    assert manual_resp.status_code == 200
    manual_novel = manual_resp.json()
    assert manual_novel["author_profile"]["template_id"] == "manual_style"
    assert manual_novel["author_profile"]["selection_source"] == "manual"

    manual_chapters_resp = client.get(f"/novels/{manual_novel['id']}/chapters")
    assert manual_chapters_resp.status_code == 200
    manual_chapter = manual_chapters_resp.json()["chapters"][0]
    assert manual_chapter["state"] == ChapterState.COMPLETED.value
    assert "写作输出" in manual_chapter["content"]
    assert "审核输出：通过" in (manual_chapter.get("feedback") or "")

    recommend_resp = client.post(
        "/author-templates/recommend",
        json={
            "title": "夜雨谜案",
            "genre": "悬疑",
            "genre_tags": ["反转"],
            "user_prompt": "希望节奏快一些",
            "top_k": 1,
        },
    )
    assert recommend_resp.status_code == 200
    rec = recommend_resp.json()["recommendations"][0]
    assert rec["template_id"] == "auto_style"

    auto_resp = client.post(
        "/novels",
        json={
            "title": "自动选作者测试",
            "genre": "悬疑",
            "genre_tags": ["反转"],
            "author_profile_id": rec["template_id"],
            "author_selection_source": "auto_recommend",
            "total_chapters": 20,
        },
    )
    assert auto_resp.status_code == 200
    auto_novel = auto_resp.json()
    assert auto_novel["author_profile"]["template_id"] == "auto_style"
    assert auto_novel["author_profile"]["selection_source"] == "auto_recommend"

    auto_chapters_resp = client.get(f"/novels/{auto_novel['id']}/chapters")
    assert auto_chapters_resp.status_code == 200
    auto_chapter = auto_chapters_resp.json()["chapters"][0]
    assert auto_chapter["state"] == ChapterState.COMPLETED.value
    assert "来源=auto_recommend" in auto_chapter["content"]
    assert "审核输出：通过" in (auto_chapter.get("feedback") or "")
