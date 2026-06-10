import json
import re
import hashlib
from typing import Dict, Any, List
from src.agents.base import BaseAgent


class NovelFinalAuditAgent(BaseAgent):
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        novel_title = str(context.get("novel_title", "")).strip()
        novel_genre = str(context.get("novel_genre", "")).strip()
        chapter_cards = context.get("chapter_cards", [])
        max_issues = int(context.get("max_issues", 24))
        heuristic_only = bool(context.get("heuristic_only", False))
        if not novel_title:
            raise ValueError("novel_title is required")
        if not isinstance(chapter_cards, list) or not chapter_cards:
            raise ValueError("chapter_cards is required")
        if heuristic_only:
            return self._heuristic_audit(chapter_cards, max_issues=max_issues)
        card_block = []
        for card in chapter_cards:
            chapter_id = str(card.get("chapter_id", "")).strip()
            title = str(card.get("title", "")).strip()
            summary = str(card.get("summary", "")).strip()
            key_events = card.get("key_events", [])
            unresolved = card.get("unresolved_clues", [])
            text = (
                f"chapter_id={chapter_id}\n"
                f"title={title}\n"
                f"summary={summary}\n"
                f"key_events={json.dumps(key_events, ensure_ascii=False)}\n"
                f"unresolved_clues={json.dumps(unresolved, ensure_ascii=False)}\n"
            )
            card_block.append(text)
        prompt = (
            f"请对整本小说做最终审核，输出严格JSON。\n"
            f"小说名：{novel_title}\n"
            f"题材：{novel_genre}\n"
            f"章节卡片：\n{chr(10).join(card_block)}\n\n"
            "输出格式：\n"
            "{\n"
            "  \"novel_summary\": \"...\",\n"
            "  \"issues\": [\n"
            "    {\n"
            "      \"title\": \"...\",\n"
            "      \"type\": \"world_logic|timeline|character_arc|foreshadow|style\",\n"
            "      \"severity\": \"critical|blocking_major|non_blocking_major|minor\",\n"
            "      \"chapter_ids\": [\"...\"],\n"
            "      \"evidence\": \"...\",\n"
            "      \"rewrite_hint\": \"...\",\n"
            "      \"dependency_ids\": []\n"
            "    }\n"
            "  ],\n"
            "  \"execution_plan\": [\"issue_key_1\", \"issue_key_2\"],\n"
            "  \"quality_score_before\": 0-100,\n"
            "  \"risk_summary\": \"...\"\n"
            "}\n"
            f"要求：issues不超过{max_issues}条，chapter_ids必须来自输入章节。"
        )
        raw = self.llm.generate(
            prompt=prompt,
            system_prompt="你是小说总审编剧顾问，擅长长篇逻辑闭环和跨章节修订规划。"
        )
        payload = self._extract_json(raw)
        issues = self._normalize_issues(payload.get("issues", []), max_issues=max_issues)
        plan = [str(x).strip() for x in payload.get("execution_plan", []) if str(x).strip()]
        result = {
            "novel_summary": str(payload.get("novel_summary", "")).strip(),
            "issues": issues,
            "execution_plan": plan,
            "quality_score_before": self._safe_score(payload.get("quality_score_before")),
            "risk_summary": str(payload.get("risk_summary", "")).strip(),
            "raw_response": raw
        }
        if not result["issues"]:
            return self._heuristic_audit(chapter_cards, max_issues=max_issues)
        return result

    def _extract_json(self, raw: str) -> Dict[str, Any]:
        text = str(raw or "").strip()
        if not text:
            return {}
        try:
            return json.loads(text)
        except Exception:
            pass
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
        if match:
            block = match.group(1)
            try:
                return json.loads(block)
            except Exception:
                return {}
        return {}

    def _safe_score(self, value: Any) -> int:
        try:
            score = int(value)
            return max(0, min(100, score))
        except Exception:
            return 0

    def _normalize_issues(self, issues: List[Any], max_issues: int) -> List[Dict[str, Any]]:
        result: List[Dict[str, Any]] = []
        for item in issues or []:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title", "")).strip()
            evidence = str(item.get("evidence", "")).strip()
            hint = str(item.get("rewrite_hint", "")).strip()
            if not title or not hint:
                continue
            issue_type = str(item.get("type", "style")).strip() or "style"
            severity = str(item.get("severity", "minor")).strip() or "minor"
            chapter_ids = [str(x).strip() for x in item.get("chapter_ids", []) if str(x).strip()]
            dependencies = [str(x).strip() for x in item.get("dependency_ids", []) if str(x).strip()]
            issue_key = hashlib.sha1(f"{title}|{evidence}|{hint}".encode("utf-8")).hexdigest()[:12]
            result.append(
                {
                    "issue_id": issue_key,
                    "title": title,
                    "type": issue_type,
                    "severity": severity,
                    "chapter_ids": chapter_ids,
                    "evidence": evidence,
                    "rewrite_hint": hint,
                    "dependency_ids": dependencies,
                    "status": "pending",
                    "attempts": 0
                }
            )
            if len(result) >= max_issues:
                break
        return result

    def _heuristic_audit(self, chapter_cards: List[Dict[str, Any]], max_issues: int) -> Dict[str, Any]:
        issues: List[Dict[str, Any]] = []
        for card in chapter_cards:
            chapter_id = str(card.get("chapter_id", "")).strip()
            title = str(card.get("title", "")).strip()
            summary = str(card.get("summary", "")).strip()
            word_count = int(card.get("word_count", 0) or 0)
            unresolved = card.get("unresolved_clues", []) or []
            if word_count < 1200:
                issue_key = hashlib.sha1(f"length|{chapter_id}|{word_count}".encode("utf-8")).hexdigest()[:12]
                issues.append(
                    {
                        "issue_id": issue_key,
                        "title": f"{title}篇幅偏短，信息密度可能不足",
                        "type": "style",
                        "severity": "non_blocking_major",
                        "chapter_ids": [chapter_id],
                        "evidence": f"当前字数约 {word_count}",
                        "rewrite_hint": "补充场景动作与情绪过渡，增强章节起承转合。",
                        "dependency_ids": [],
                        "status": "pending",
                        "attempts": 0
                    }
                )
            if not summary:
                issue_key = hashlib.sha1(f"summary|{chapter_id}".encode("utf-8")).hexdigest()[:12]
                issues.append(
                    {
                        "issue_id": issue_key,
                        "title": f"{title}缺少可检索摘要",
                        "type": "foreshadow",
                        "severity": "minor",
                        "chapter_ids": [chapter_id],
                        "evidence": "章节卡片摘要为空",
                        "rewrite_hint": "补充章节摘要并标注关键事件，便于全书索引。",
                        "dependency_ids": [],
                        "status": "pending",
                        "attempts": 0
                    }
                )
            if len(unresolved) >= 3:
                issue_key = hashlib.sha1(f"clue|{chapter_id}|{len(unresolved)}".encode("utf-8")).hexdigest()[:12]
                issues.append(
                    {
                        "issue_id": issue_key,
                        "title": f"{title}未解线索较密集，可能影响收束节奏",
                        "type": "foreshadow",
                        "severity": "blocking_major",
                        "chapter_ids": [chapter_id],
                        "evidence": f"识别到未解线索 {len(unresolved)} 条",
                        "rewrite_hint": "回收至少1条线索或增加明确承诺，避免悬念堆积。",
                        "dependency_ids": [],
                        "status": "pending",
                        "attempts": 0
                    }
                )
            if len(issues) >= max_issues:
                break
        return {
            "novel_summary": "已基于章节卡片完成启发式全书审核。",
            "issues": issues[:max_issues],
            "execution_plan": [x["issue_id"] for x in issues[:max_issues]],
            "quality_score_before": max(0, 100 - len(issues[:max_issues]) * 3),
            "risk_summary": "当前为启发式审核结果，建议在空闲时执行LLM深度审核。",
            "raw_response": ""
        }
