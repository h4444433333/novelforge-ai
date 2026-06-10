import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.author_template_repository import (
    AuthorTemplateRepository,
    TemplateVersionError,
)


def _build_profile(template_id: str, version: str = "1.0.0") -> dict:
    return {
        "template_id": template_id,
        "template_name": "测试模板",
        "version": version,
        "profile": {"genre_affinity": ["都市"], "tone": "克制"},
        "style_dna": {
            "sentence_length_distribution": {
                "short_ratio": 0.45,
                "medium_ratio": 0.45,
                "long_ratio": 0.1,
            },
            "dialogue_ratio_range": [0.3, 0.5],
            "sensory_density_range": [0.1, 0.2],
            "metaphor_density_range": [0.02, 0.08],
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
    }


def _prepare_repo(tmp_path: Path) -> AuthorTemplateRepository:
    root = tmp_path / "authors"
    profiles = root / "profiles"
    profiles.mkdir(parents=True, exist_ok=True)
    index_payload = {"version": "1.0.0", "updated_at": "2026-03-20T00:00:00", "templates": []}
    (root / "index.json").write_text(json.dumps(index_payload, ensure_ascii=False), encoding="utf-8")
    return AuthorTemplateRepository(templates_root=root)


def test_import_skill_artifact_create_and_load(tmp_path: Path):
    repo = _prepare_repo(tmp_path)
    artifact = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": _build_profile("template_a", version="1.0.0"),
        "index_patch": {"style_tags": ["治愈", "日常"]},
    }

    result = repo.import_skill_artifact(artifact)
    assert result["action"] == "created"

    index = repo.load_index()
    assert len(index.templates) == 1
    assert index.templates[0].template_id == "template_a"

    profile = repo.load_template("template_a", version="1.0.0")
    assert profile.template_name == "测试模板"
    assert profile.generation_control.temperature_strategy.drafting == 0.85


def test_import_skill_artifact_reject_lower_version(tmp_path: Path):
    repo = _prepare_repo(tmp_path)
    base_artifact = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": _build_profile("template_b", version="1.2.0"),
    }
    repo.import_skill_artifact(base_artifact)

    lower_artifact = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": _build_profile("template_b", version="1.1.9"),
    }

    with pytest.raises(TemplateVersionError):
        repo.import_skill_artifact(lower_artifact)


def test_import_skill_artifact_validate_weight_normalization(tmp_path: Path):
    repo = _prepare_repo(tmp_path)
    bad_profile = _build_profile("template_c", version="1.0.0")
    bad_profile["style_dna"]["sentence_length_distribution"] = {
        "short_ratio": 0.8,
        "medium_ratio": 0.5,
        "long_ratio": 0.1,
    }
    artifact = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": bad_profile,
    }

    with pytest.raises(Exception):
        repo.import_skill_artifact(artifact)


def test_load_template_on_demand_only_reads_index_and_target_profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    repo = _prepare_repo(tmp_path)
    repo.import_skill_artifact(
        {
            "artifact_version": "1.0.0",
            "source": "author-style-factory",
            "operation": "upsert",
            "profile": _build_profile("template_d", version="1.0.0"),
        }
    )
    repo.import_skill_artifact(
        {
            "artifact_version": "1.0.0",
            "source": "author-style-factory",
            "operation": "upsert",
            "profile": _build_profile("template_e", version="1.0.0"),
        }
    )

    called_paths: list[Path] = []
    original_read_json = AuthorTemplateRepository._read_json

    def _spy_read_json(path: Path):
        called_paths.append(path)
        return original_read_json(path)

    monkeypatch.setattr(AuthorTemplateRepository, "_read_json", staticmethod(_spy_read_json))
    loaded = repo.load_template("template_e")

    assert loaded.template_id == "template_e"
    assert called_paths[0] == repo.index_path
    assert called_paths[1] == repo.profiles_dir / "template_e.json"
    assert all(path.name != "template_d.json" for path in called_paths)


def test_import_skill_artifact_incremental_update_keeps_existing_profile_file(tmp_path: Path):
    repo = _prepare_repo(tmp_path)
    artifact_a = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": _build_profile("template_keep", version="1.0.0"),
        "index_patch": {"style_tags": ["治愈"]},
    }
    repo.import_skill_artifact(artifact_a)
    profile_a_path = repo.profiles_dir / "template_keep.json"
    profile_a_content_before = profile_a_path.read_text(encoding="utf-8")

    artifact_b = {
        "artifact_version": "1.0.0",
        "source": "author-style-factory",
        "operation": "upsert",
        "profile": _build_profile("template_new", version="1.0.0"),
        "index_patch": {"style_tags": ["悬疑"]},
    }
    result = repo.import_skill_artifact(artifact_b)

    index = repo.load_index()
    template_ids = [item.template_id for item in index.templates]
    assert result["action"] == "created"
    assert template_ids == ["template_keep", "template_new"]
    assert profile_a_path.read_text(encoding="utf-8") == profile_a_content_before
