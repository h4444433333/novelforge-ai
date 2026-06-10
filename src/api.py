from fastapi import APIRouter, HTTPException, Query
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from fastapi.responses import PlainTextResponse
import json
import re
from urllib.parse import quote
from collections import deque
from src.scheduler import SchedulerEngine
from src.models import Novel, Chapter, ChapterState, ChapterList
from src.core.author_template_repository import (
    AuthorTemplateRepository,
    AuthorTemplateRepositoryError,
    TemplateNotFoundError,
    TemplateVersionError,
)

router = APIRouter()

# Initialize SchedulerEngine
scheduler = SchedulerEngine()
author_template_repo = AuthorTemplateRepository()

class NovelCreate(BaseModel):
    title: str
    genre: str
    source_title: Optional[str] = None
    genre_tags: List[str] = []
    initial_prompt: Optional[str] = None
    author_profile_id: Optional[str] = None
    author_selection_source: Optional[str] = None
    total_chapters: int

class ChapterCreate(BaseModel):
    title: str
    outline: Optional[str] = None

class BriefEnhanceRequest(BaseModel):
    title: str
    genre: str
    user_prompt: Optional[str] = None

class TitleSuggestRequest(BaseModel):
    title_hint: str
    genre: str


class SkillTemplateImportRequest(BaseModel):
    artifact_version: str = "1.0.0"
    source: str = "author-style-factory"
    operation: str = "upsert"
    profile: Dict[str, Any]
    index_patch: Optional[Dict[str, Any]] = None


class AuthorTemplateRecommendRequest(BaseModel):
    title: Optional[str] = None
    genre: str
    genre_tags: List[str] = []
    user_prompt: Optional[str] = None
    top_k: int = 3


def _tokenize_for_match(text: str) -> List[str]:
    safe = str(text or "").strip().lower()
    if not safe:
        return []
    normalized = re.sub(r"[，。！？、；;,.!?\-_/\\|]+", " ", safe)
    parts = [x.strip() for x in normalized.split() if x.strip()]
    return list(dict.fromkeys(parts))


def _recommend_author_templates(req: AuthorTemplateRecommendRequest) -> Dict[str, Any]:
    top_k = max(1, min(int(req.top_k or 3), 5))
    genre_terms = _tokenize_for_match(req.genre) + [str(x).strip().lower() for x in req.genre_tags if str(x).strip()]
    title_terms = _tokenize_for_match(req.title or "")
    prompt_terms = _tokenize_for_match(req.user_prompt or "")
    demand_terms = list(dict.fromkeys(genre_terms + title_terms + prompt_terms))

    ranked: List[Dict[str, Any]] = []
    for entry in author_template_repo.list_templates():
        genre_affinity = [str(x).strip().lower() for x in entry.genre_affinity if str(x).strip()]
        style_tags = [str(x).strip().lower() for x in entry.style_tags if str(x).strip()]
        affinity_terms = genre_affinity + style_tags

        exact_hits = [term for term in demand_terms if term and term in affinity_terms]
        fuzzy_hits = [
            term for term in demand_terms
            if term and term not in exact_hits and any((term in tag or tag in term) for tag in affinity_terms)
        ]
        score = len(exact_hits) * 2 + len(fuzzy_hits)
        if any(term in genre_affinity for term in genre_terms):
            score += 2

        ranked.append(
            {
                "template_id": entry.template_id,
                "template_name": entry.template_name,
                "version": entry.version,
                "genre_affinity": entry.genre_affinity,
                "style_tags": entry.style_tags,
                "score": score,
                "match_reasons": exact_hits[:4] + fuzzy_hits[:2],
            }
        )

    ranked.sort(
        key=lambda item: (
            -int(item["score"]),
            str(item["template_name"])
        )
    )
    selected = ranked[:top_k]
    for idx, item in enumerate(selected, start=1):
        item["rank"] = idx
        
    # --- 添加 RAG 风格锚点预测 ---
    matched_style_anchor = None
    matched_style_source = None
    rag_refs = []
    try:
        indexer = get_style_indexer()
        genre_str = req.genre
        if req.genre_tags:
            genre_str += " / " + " / ".join(req.genre_tags)
        
        # 用标题和大纲做意图嗅探
        query_text = f"{req.title or ''} {req.user_prompt or ''}".strip()
        if query_text:
            refs = indexer.auto_route_and_search(query_text, genre_str, limit=2)
            if refs:
                rag_refs = refs
                source_file = refs[0].get("source", "")
                matched_style_source = source_file or None
                best_book = source_file.replace(".txt", "")
                # 提取书名（如果命名格式是 "书名_Author.txt"）
                if "_" in best_book:
                    best_book = best_book.split("_")[0]
                matched_style_anchor = best_book
    except Exception as e:
        print(f"Failed to fetch style anchor for recommendation: {e}")

    return {
        "source": "rule_based",
        "top_k": top_k,
        "query": {
            "genre": req.genre,
            "genre_tags": req.genre_tags,
            "title": req.title,
            "user_prompt": req.user_prompt,
        },
        "recommendations": selected,
        "matched_style_anchor": matched_style_anchor,
        "matched_style_source": matched_style_source,
        "rag_refs": rag_refs
    }


def _build_author_profile_payload(template_id: Optional[str], selection_source: Optional[str]) -> Optional[Dict[str, Any]]:
    safe_template_id = (template_id or "").strip()
    if not safe_template_id:
        return None
    source = (selection_source or "").strip() or "manual"
    try:
        profile = author_template_repo.load_template(template_id=safe_template_id)
    except TemplateNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except TemplateVersionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AuthorTemplateRepositoryError as e:
        raise HTTPException(status_code=500, detail=str(e))

    return {
        "template_id": profile.template_id,
        "template_name": profile.template_name,
        "version": profile.version,
        "selection_source": source,
        "temperature_strategy": profile.generation_control.temperature_strategy.model_dump(mode="json"),
        "style_dna": profile.style_dna.model_dump(mode="json"),
        "quality_gate": profile.quality_gate.model_dump(mode="json"),
        "description": str((profile.profile or {}).get("description", "")),
        "narrative_patterns": profile.model_dump(mode="json").get("narrative_patterns", {}),
        "lexicon_policy": profile.model_dump(mode="json").get("lexicon_policy", {}),
        "prompt_blocks": profile.model_dump(mode="json").get("prompt_blocks", {}),
    }

@router.post("/novels/preview-title-suggestions")
def preview_title_suggestions(req: TitleSuggestRequest):
    if not req.title_hint.strip():
        raise HTTPException(status_code=400, detail="title_hint is required")
    return scheduler.suggest_titles(req.title_hint, req.genre)

@router.post("/novels/preview-enhanced-brief")
def preview_enhanced_brief(req: BriefEnhanceRequest):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="title is required")
    result = scheduler.enhance_creation_brief(
        title=req.title,
        genre=req.genre,
        user_prompt=req.user_prompt or ""
    )
    return result


@router.get("/author-templates")
def list_author_templates():
    try:
        index = author_template_repo.load_index()
        return index.model_dump(mode="json")
    except AuthorTemplateRepositoryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/author-templates/{template_id}")
def get_author_template(template_id: str, version: Optional[str] = Query(default=None)):
    try:
        profile = author_template_repo.load_template(template_id=template_id, version=version)
        return profile.model_dump(mode="json")
    except TemplateNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except TemplateVersionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AuthorTemplateRepositoryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/author-templates/recommend")
def recommend_author_templates(req: AuthorTemplateRecommendRequest):
    if not str(req.genre or "").strip():
        raise HTTPException(status_code=400, detail="genre is required")
    try:
        return _recommend_author_templates(req)
    except AuthorTemplateRepositoryError as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/author-templates/import-skill-artifact")
def import_author_template_from_skill(req: SkillTemplateImportRequest):
    try:
        result = author_template_repo.import_skill_artifact(req.model_dump(mode="json"))
        return result
    except TemplateVersionError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except AuthorTemplateRepositoryError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/novels", response_model=Novel)
def create_novel(novel_create: NovelCreate):
    author_profile = _build_author_profile_payload(
        template_id=novel_create.author_profile_id,
        selection_source=novel_create.author_selection_source
    )
    novel = Novel(
        title=novel_create.title,
        source_title=novel_create.source_title,
        genre=novel_create.genre,
        genre_tags=novel_create.genre_tags,
        initial_prompt=novel_create.initial_prompt,
        author_profile=author_profile,
        total_chapters=novel_create.total_chapters,
    )
    scheduler.add_novel(novel)
    first_chapter = Chapter(
        novel_id=novel.id,
        title="第 1 章",
        state=ChapterState.PENDING
    )
    scheduler.add_chapter(first_chapter)
    
    return novel

@router.get("/novels", response_model=List[Novel])
def list_novels():
    return scheduler.get_novels()

@router.get("/novels/{id}/export")
def export_novel(id: str, format: str = Query(default="txt", pattern="^(txt|md)$")):
    novel = scheduler.novels.get(id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    chapters = scheduler.get_chapters_by_novel_id(id)
    if not chapters:
        raise HTTPException(status_code=400, detail="No chapters to export")
    def chapter_order(chapter: Chapter):
        match = re.search(r"第\s*(\d+)\s*章", chapter.title or "")
        if match:
            return (0, int(match.group(1)))
        return (1, chapter.title or "")
    ordered = sorted(chapters, key=chapter_order)
    body_parts = [f"# {novel.title}", ""]
    for chapter in ordered:
        title = chapter.title or "未命名章节"
        content = (chapter.content or "").strip()
        if not content:
            continue
        body_parts.append(f"## {title}")
        body_parts.append(content)
        body_parts.append("")
    output = "\n".join(body_parts).strip() + "\n"
    if not output.strip() or output.strip() == f"# {novel.title}":
        raise HTTPException(status_code=400, detail="No chapter content to export")
    ext = "md" if format == "md" else "txt"
    raw_filename = f"{novel.title}.{ext}".replace("/", "_")
    ascii_filename = re.sub(r'[^A-Za-z0-9._-]+', "_", raw_filename).strip("._")
    if (not ascii_filename) or (ascii_filename == ext):
        ascii_filename = f"novel.{ext}"
    encoded_filename = quote(raw_filename)
    return PlainTextResponse(
        content=output,
        media_type="text/markdown; charset=utf-8" if format == "md" else "text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{encoded_filename}"
        }
    )

@router.delete("/novels/{id}")
def delete_novel(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    scheduler.delete_novel(id)
    return {"status": "deleted", "id": id}

@router.post("/novels/{id}/pause")
def pause_novel(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    scheduler.pause_novel(id)
    return {"status": "paused", "id": id}

@router.post("/novels/{id}/resume")
def resume_novel(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    scheduler.resume_novel(id)
    return {"status": "resumed", "id": id}

@router.post("/novels/{id}/regenerate-world")
def regenerate_world(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    result = scheduler.regenerate_world_setting(id)
    if result.get("status") != "ok":
        raise HTTPException(status_code=500, detail=result.get("message", "Regenerate failed"))
    return result

from src.core.project_manager import ProjectManager
from src.rag.style_indexer import StyleIndexer

# Lazy initialization for indexer
_style_indexer = None
def get_style_indexer():
    global _style_indexer
    if _style_indexer is None:
        _style_indexer = StyleIndexer()
    return _style_indexer

# ...

@router.get("/novels/{id}/progress")
def get_novel_progress(id: str):
    pm = ProjectManager(id)
    gantt = pm.get_gantt_data()
    return {
        "project_id": id,
        "gantt_data": gantt
    }

@router.get("/novels/{id}/graph")
def get_novel_graph(
    id: str,
    chapter_id: Optional[str] = Query(default=None),
    mode: str = Query(default="upto")
):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")

    try:
        _, kb, kg, _ = scheduler._get_core_systems(id)

        nodes = []
        links = []
        node_names = {}
        relation_type_count = {}

        colors = {
            "Character": "#ef4444",
            "Location": "#3b82f6",
            "Organization": "#10b981",
            "Event": "#f59e0b",
            "Object": "#8b5cf6"
        }

        character_by_name = {}
        for char in kb.characters.values():
            character_by_name[char.name] = char

        for _, ent in kg.entities.items():
            char = character_by_name.get(ent.name)
            description = ""
            if isinstance(ent.properties, dict):
                description = ent.properties.get("description") or ent.properties.get("summary") or ""
            if not description and char:
                description = json.dumps(char.basic_info, ensure_ascii=False)

            current_state = None
            major_events = []
            if isinstance(ent.properties, dict):
                current_state = ent.properties.get("current_state")
                major_events = ent.properties.get("major_events") or []
            if char:
                if not current_state:
                    current_state = char.current_state
                if not major_events:
                    major_events = char.major_events

            nodes.append({
                "id": ent.id,
                "label": ent.name,
                "type": ent.type,
                "color": colors.get(ent.type, "#9ca3af"),
                "val": 10 if ent.type == "Character" else 5,
                "description": description,
                "current_state": current_state,
                "major_events": major_events,
                "properties": ent.properties
            })
            node_names[ent.id] = ent.name

        chapters = scheduler.get_chapters_by_novel_id(id)
        chapter_order_map = {}
        for c in chapters:
            try:
                chapter_order_map[c.id] = int(c.title.replace("第 ", "").replace(" 章", ""))
            except:
                chapter_order_map[c.id] = 0

        selected_order = None
        if chapter_id:
            selected_order = chapter_order_map.get(chapter_id)

        filtered_relations = []
        for rel in kg.relations:
            rel_chapter_id = rel.properties.get("chapter_id") if isinstance(rel.properties, dict) else None
            if not chapter_id:
                filtered_relations.append(rel)
                continue
            if mode == "exact":
                if rel_chapter_id == chapter_id:
                    filtered_relations.append(rel)
            else:
                rel_order = chapter_order_map.get(rel_chapter_id, 0)
                if selected_order is not None and rel_order <= selected_order:
                    filtered_relations.append(rel)

        used_node_ids = set()
        for rel in filtered_relations:
            used_node_ids.add(rel.source)
            used_node_ids.add(rel.target)

        nodes = [n for n in nodes if n["id"] in used_node_ids or not chapter_id]

        for rel in filtered_relations:
            relation_type_count[rel.type] = relation_type_count.get(rel.type, 0) + 1
            links.append({
                "source": rel.source,
                "target": rel.target,
                "label": rel.type,
                "color": "#e5e7eb",
                "properties": rel.properties,
                "weight": (rel.properties or {}).get("weight", 0.6),
                "timestamp": (rel.properties or {}).get("timestamp"),
                "chapter_id": (rel.properties or {}).get("chapter_id"),
                "chapter_title": (rel.properties or {}).get("chapter_title"),
                "source_label": node_names.get(rel.source, rel.source),
                "target_label": node_names.get(rel.target, rel.target)
            })

        return {
            "nodes": nodes,
            "links": links,
            "meta": {
                "node_count": len(nodes),
                "link_count": len(links),
                "relation_type_count": relation_type_count
            }
        }
    except Exception as e:
        return {"nodes": [], "links": [], "meta": {"node_count": 0, "link_count": 0, "relation_type_count": {}}, "error": str(e)}

@router.get("/novels/{id}/artifacts")
def get_novel_artifacts(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")

    try:
        _, kb, _, _ = scheduler._get_core_systems(id)

        artifacts = {"market_report": None, "world_setting": None, "characters": None}

        market_path = kb.novel_dir / "market_report.json"
        world_path = kb.novel_dir / "world_setting.json"
        chars_path = kb.novel_dir / "characters.json"

        if market_path.exists():
            with open(market_path, "r", encoding="utf-8") as f:
                artifacts["market_report"] = json.load(f)
        if world_path.exists():
            with open(world_path, "r", encoding="utf-8") as f:
                artifacts["world_setting"] = json.load(f)
        if chars_path.exists():
            with open(chars_path, "r", encoding="utf-8") as f:
                artifacts["characters"] = json.load(f)

        return artifacts
    except Exception as e:
        return {"error": str(e)}

@router.post("/novels/{id}/chapters", response_model=Chapter)
def add_chapter(id: str, chapter_create: ChapterCreate):
    # Verify novel exists
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    
    # Check if chapter with same title exists
    existing_chapters = scheduler.get_chapters_by_novel_id(id)
    if any(c.title == chapter_create.title for c in existing_chapters):
         # Optional: handle duplicate titles or just proceed
         pass

    chapter = Chapter(
        novel_id=id,
        title=chapter_create.title,
        outline=chapter_create.outline,
        state=ChapterState.PENDING
    )
    
    scheduler.add_chapter(chapter)
    return chapter

@router.get("/novels/{id}/chapters", response_model=ChapterList)
def list_chapters(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    chapters = scheduler.get_chapters_by_novel_id(id)
    return ChapterList(chapters=chapters)

@router.post("/novels/{id}/final-audit")
def run_novel_final_audit(
    id: str,
    apply_fixes: bool = Query(default=True),
    max_issue_attempts: int = Query(default=2, ge=1, le=5),
    heuristic_only: bool = Query(default=False)
):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    result = scheduler.run_novel_final_audit(
        novel_id=id,
        apply_fixes=apply_fixes,
        max_issue_attempts=max_issue_attempts,
        heuristic_only=heuristic_only
    )
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Final audit failed"))
    return result

@router.get("/novels/{id}/final-audit/latest")
def get_latest_novel_final_audit(id: str):
    result = scheduler.get_latest_novel_final_audit_report(id)
    if result.get("status") == "error":
        message = result.get("message", "Final audit report not found")
        status_code = 404 if "not found" in message.lower() else 400
        raise HTTPException(status_code=status_code, detail=message)
    return result

@router.post("/novels/{id}/final-audit/cleanup")
def cleanup_final_audit_pollution(id: str):
    if id not in scheduler.novels:
        raise HTTPException(status_code=404, detail="Novel not found")
    result = scheduler.cleanup_revision_pollution(id)
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Cleanup failed"))
    return result

@router.get("/novels/{id}/completion-gate/scan")
def scan_novel_completion_gate(id: str):
    result = scheduler.run_completion_gate_scan(id)
    if result.get("status") == "error":
        message = result.get("message", "Completion gate scan failed")
        status_code = 404 if "not found" in message.lower() else 400
        raise HTTPException(status_code=status_code, detail=message)
    return result

@router.get("/chapters/{id}", response_model=Chapter)
def get_chapter(id: str):
    chapter = scheduler.chapters.get(id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return chapter

@router.post("/scheduler/start")
def start_scheduler():
    scheduler.start()
    return {"status": "started"}

@router.post("/scheduler/stop")
def stop_scheduler():
    scheduler.stop()
    return {"status": "stopped"}

@router.post("/scheduler/recover")
def recover_scheduler():
    return scheduler.recover()

@router.post("/chapters/{id}/retry")
def retry_chapter(id: str):
    return scheduler.retry_chapter(id)

@router.post("/chapters/{id}/rollback")
def rollback_chapter(id: str, state: str):
    return scheduler.rollback_chapter(id, state)

@router.get("/scheduler/status")
def get_scheduler_status():
    return {
        "running": scheduler.state.running,
        "version": scheduler.state.version,
        "last_heartbeat": scheduler.state.last_heartbeat,
        "active_chapter_id": scheduler.state.active_chapter_id,
        "queue_length": len(scheduler.state.queue)
    }

@router.get("/scheduler/overview")
def get_scheduler_overview():
    return scheduler.get_runtime_overview()

@router.get("/scheduler/logs")
def get_scheduler_logs(
    limit: int = Query(default=200, ge=20, le=1000),
    chapter_id: Optional[str] = Query(default=None),
    keyword: Optional[str] = Query(default=None)
):
    log_file = scheduler.event_logger.log_file
    if not log_file.exists():
        return {"logs": [], "path": str(log_file), "total": 0}

    lines = deque(maxlen=limit * 5)
    with open(log_file, "r", encoding="utf-8") as f:
        for line in f:
            lines.append(line)

    logs = []
    kw = keyword.lower().strip() if keyword else ""
    for line in lines:
        raw = line.strip()
        if not raw:
            continue
        try:
            item = json.loads(raw)
        except Exception:
            continue
        if chapter_id and item.get("chapterId") != chapter_id:
            continue
        if kw:
            haystack = " ".join([
                str(item.get("type", "")),
                str(item.get("state", "")),
                str(item.get("chapterId", "")),
                str(item.get("msg", "")),
                str(item.get("result_summary", ""))
            ]).lower()
            if kw not in haystack:
                continue
        logs.append(item)

    return {
        "logs": logs[-limit:],
        "path": str(log_file),
        "total": len(logs)
    }
