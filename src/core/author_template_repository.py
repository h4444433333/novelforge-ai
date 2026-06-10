from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AuthorTemplateRepositoryError(RuntimeError):
    """作者模板仓储通用异常。"""


class TemplateNotFoundError(AuthorTemplateRepositoryError):
    """未找到指定模板。"""


class TemplateVersionError(AuthorTemplateRepositoryError):
    """模板版本不符合预期。"""


class SentenceLengthDistribution(BaseModel):
    short_ratio: float
    medium_ratio: float
    long_ratio: float

    @model_validator(mode="after")
    def validate_distribution(self) -> "SentenceLengthDistribution":
        values = [self.short_ratio, self.medium_ratio, self.long_ratio]
        if any(v < 0 or v > 1 for v in values):
            raise ValueError("句长分布比例必须位于[0,1]")
        total = sum(values)
        if abs(total - 1.0) > 0.03:
            raise ValueError(f"句长分布比例和必须约等于1，当前={total:.4f}")
        return self


class TemperatureStrategy(BaseModel):
    outlining: float
    drafting: float
    style_revision: float
    final_polish: float

    @field_validator("*")
    @classmethod
    def validate_temperature(cls, value: float) -> float:
        if not 0 <= value <= 1:
            raise ValueError("temperature 必须位于[0,1]")
        return value


class GenerationControl(BaseModel):
    temperature_strategy: TemperatureStrategy
    max_rewrite_scope: Optional[str] = None


class StyleDNA(BaseModel):
    sentence_length_distribution: SentenceLengthDistribution
    dialogue_ratio_range: List[float]
    sensory_density_range: List[float]
    metaphor_density_range: List[float]
    rhythm_curve: List[str] = Field(default_factory=list)

    @field_validator("dialogue_ratio_range", "sensory_density_range", "metaphor_density_range")
    @classmethod
    def validate_range(cls, value: List[float]) -> List[float]:
        if len(value) != 2:
            raise ValueError("区间字段必须为[min,max]格式")
        lo, hi = value
        if not (0 <= lo <= hi <= 1):
            raise ValueError("区间字段必须满足 0 <= min <= max <= 1")
        return value


class QualityGate(BaseModel):
    style_similarity_threshold: float
    dialogue_ratio_tolerance: float
    readability_threshold: float
    required_checks: List[str]

    @field_validator("style_similarity_threshold", "dialogue_ratio_tolerance", "readability_threshold")
    @classmethod
    def validate_percentage(cls, value: float) -> float:
        if not 0 <= value <= 1:
            raise ValueError("质量阈值字段必须位于[0,1]")
        return value

    @field_validator("required_checks")
    @classmethod
    def validate_required_checks(cls, value: List[str]) -> List[str]:
        if not value:
            raise ValueError("required_checks 至少包含1项")
        return value


class AuthorTemplateProfile(BaseModel):
    model_config = ConfigDict(extra="allow")

    template_id: str
    template_name: str
    version: str = "1.0.0"
    profile: Dict[str, Any]
    style_dna: StyleDNA
    generation_control: GenerationControl
    quality_gate: QualityGate
    few_shot_samples: List[Dict[str, Any]]

    @field_validator("few_shot_samples")
    @classmethod
    def validate_samples(cls, value: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if len(value) < 2:
            raise ValueError("few_shot_samples 至少2条")
        return value


class AuthorTemplateIndexEntry(BaseModel):
    template_id: str
    template_name: str
    genre_affinity: List[str] = Field(default_factory=list)
    style_tags: List[str] = Field(default_factory=list)
    version: str = "1.0.0"
    updated_at: Optional[str] = None


class AuthorTemplateIndex(BaseModel):
    version: str = "1.0.0"
    updated_at: str
    templates: List[AuthorTemplateIndexEntry]


class SkillTemplateArtifact(BaseModel):
    artifact_version: str = "1.0.0"
    source: Literal["author-style-factory"] = "author-style-factory"
    operation: Literal["upsert"] = "upsert"
    profile: AuthorTemplateProfile
    index_patch: Optional[Dict[str, Any]] = None


class AuthorTemplateRepository:
    """作者模板仓储：索引先读、详情按需读取、Skill产物增量导入。"""

    def __init__(self, templates_root: Optional[Path] = None):
        base_root = Path(__file__).resolve().parents[2]
        self.templates_root = templates_root or (
            base_root / ".trae" / "skills" / "author-style-factory" / "assets" / "authors"
        )
        self.index_path = self.templates_root / "index.json"
        self.profiles_dir = self.templates_root / "profiles"

    def load_index(self) -> AuthorTemplateIndex:
        data = self._read_json(self.index_path)
        return AuthorTemplateIndex.model_validate(data)

    def list_templates(self) -> List[AuthorTemplateIndexEntry]:
        return self.load_index().templates

    def load_template(self, template_id: str, version: Optional[str] = None) -> AuthorTemplateProfile:
        index = self.load_index()
        index_item = next((item for item in index.templates if item.template_id == template_id), None)
        if not index_item:
            raise TemplateNotFoundError(f"模板不存在: {template_id}")

        if version and index_item.version != version:
            raise TemplateVersionError(
                f"模板版本不匹配: {template_id}, expected={version}, current={index_item.version}"
            )

        profile_path = self.profiles_dir / f"{template_id}.json"
        if not profile_path.exists():
            raise TemplateNotFoundError(f"模板详情文件不存在: {profile_path}")

        profile = AuthorTemplateProfile.model_validate(self._read_json(profile_path))
        if profile.template_id != template_id:
            raise AuthorTemplateRepositoryError(
                f"模板详情与索引不一致: index={template_id}, profile={profile.template_id}"
            )
        return profile

    def import_skill_artifact(self, artifact_payload: Dict[str, Any]) -> Dict[str, Any]:
        artifact = SkillTemplateArtifact.model_validate(artifact_payload)
        profile = artifact.profile
        template_id = profile.template_id

        current_index = self.load_index()
        existing_map = {item.template_id: item for item in current_index.templates}
        current_item = existing_map.get(template_id)
        current_version = current_item.version if current_item else None
        action = self._resolve_action(current_version=current_version, incoming_version=profile.version)

        entry = self._build_index_entry(profile, artifact.index_patch, current_item)
        existing_map[template_id] = entry

        self.profiles_dir.mkdir(parents=True, exist_ok=True)
        profile_path = self.profiles_dir / f"{template_id}.json"
        old_profile_content = profile_path.read_text(encoding="utf-8") if profile_path.exists() else None

        new_templates = sorted(existing_map.values(), key=lambda x: x.template_id)
        updated_index = AuthorTemplateIndex(
            version=current_index.version,
            updated_at=self._now_iso(),
            templates=new_templates,
        )
        try:
            self._write_json(profile_path, profile.model_dump(mode="json", exclude_none=True))
            self._write_json(self.index_path, updated_index.model_dump(mode="json", exclude_none=True))
        except Exception:
            if old_profile_content is None:
                if profile_path.exists():
                    profile_path.unlink()
            else:
                profile_path.write_text(old_profile_content, encoding="utf-8")
            raise

        return {
            "status": "ok",
            "action": action,
            "template_id": template_id,
            "version": profile.version,
            "profile_path": str(profile_path),
            "index_path": str(self.index_path),
            "validation_report": {
                "required_fields": "passed",
                "ranges": "passed",
                "weights_normalization": "passed",
            },
        }

    def _resolve_action(self, current_version: Optional[str], incoming_version: str) -> str:
        if current_version is None:
            return "created"

        cmp_result = self._compare_version(incoming_version, current_version)
        if cmp_result > 0:
            return "version_upgraded"
        if cmp_result == 0:
            return "overwritten"
        raise TemplateVersionError(
            f"新模板版本不能低于现有版本: incoming={incoming_version}, current={current_version}"
        )

    def _build_index_entry(
        self,
        profile: AuthorTemplateProfile,
        index_patch: Optional[Dict[str, Any]],
        current_item: Optional[AuthorTemplateIndexEntry],
    ) -> AuthorTemplateIndexEntry:
        patch = index_patch or {}
        profile_meta = profile.profile or {}

        if current_item:
            default_genre_affinity = current_item.genre_affinity
            default_style_tags = current_item.style_tags
        else:
            default_genre_affinity = []
            default_style_tags = []

        return AuthorTemplateIndexEntry(
            template_id=profile.template_id,
            template_name=patch.get("template_name", profile.template_name),
            genre_affinity=patch.get("genre_affinity", profile_meta.get("genre_affinity", default_genre_affinity)),
            style_tags=patch.get("style_tags", default_style_tags),
            version=profile.version,
            updated_at=self._now_iso(),
        )

    @staticmethod
    def _compare_version(incoming: str, current: str) -> int:
        in_parts = AuthorTemplateRepository._parse_semver(incoming)
        cur_parts = AuthorTemplateRepository._parse_semver(current)
        if in_parts > cur_parts:
            return 1
        if in_parts == cur_parts:
            return 0
        return -1

    @staticmethod
    def _parse_semver(version: str) -> tuple[int, int, int]:
        parts = version.strip().split(".")
        if len(parts) != 3:
            raise TemplateVersionError(f"版本号必须为 x.y.z 格式: {version}")
        try:
            major, minor, patch = (int(part) for part in parts)
        except ValueError as exc:
            raise TemplateVersionError(f"版本号必须为纯数字语义化版本: {version}") from exc
        return major, minor, patch

    @staticmethod
    def _read_json(path: Path) -> Dict[str, Any]:
        if not path.exists():
            raise AuthorTemplateRepositoryError(f"文件不存在: {path}")
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise AuthorTemplateRepositoryError(f"读取JSON失败: {path} -> {exc}") from exc

    @staticmethod
    def _write_json(path: Path, payload: Dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = path.with_suffix(f"{path.suffix}.tmp")
        temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp_path.replace(path)

    @staticmethod
    def _now_iso() -> str:
        return datetime.now().replace(microsecond=0).isoformat()
