from typing import Dict, Any, List
from src.agents.base import BaseAgent
from duckduckgo_search import DDGS
import json
import re
import logging
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class MarketResearcherAgent(BaseAgent):
    blocked_path_keywords = [
        "login", "signin", "signup", "register", "passport", "account",
        "captcha", "oauth", "sso", "paywall", "subscribe", "member"
    ]
    blocked_text_keywords = [
        "登录后查看", "请先登录", "扫码登录", "注册后查看", "会员可见",
        "订阅后阅读", "内容仅对会员开放", "访问受限", "403 forbidden", "access denied"
    ]
    low_quality_domains = {
        "zhihu.com", "xiaohongshu.com", "weibo.com", "tieba.baidu.com"
    }

    def clean_text(self, text: str) -> str:
        cleaned = (text or "").replace("\u00a0", " ").replace("\ufeff", "")
        cleaned = cleaned.replace("�", "")
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned

    def text_quality_score(self, text: str) -> float:
        if not text:
            return 0.0
        cleaned = self.clean_text(text)
        if not cleaned:
            return 0.0
        valid = sum(
            1 for ch in cleaned
            if ch.isalnum() or '\u4e00' <= ch <= '\u9fff' or ch in "，。！？；：“”‘’（）()、,.!?;:- "
        )
        return valid / max(len(cleaned), 1)

    def is_login_or_blocked_url(self, url: str) -> bool:
        if not url:
            return True
        lower_url = url.lower()
        parsed = urlparse(lower_url)
        if parsed.scheme not in {"http", "https"}:
            return True
        if any(k in parsed.path for k in self.blocked_path_keywords):
            return True
        if any(k in lower_url for k in self.blocked_path_keywords):
            return True
        domain = (parsed.netloc or "").replace("www.", "")
        if any(domain.endswith(d) for d in self.low_quality_domains):
            return True
        return False

    def is_login_or_blocked_page(self, title: str, text: str) -> bool:
        target = f"{title} {text}".lower()
        return any(k.lower() in target for k in self.blocked_text_keywords)

    def normalize_source(self, source: Dict[str, str]) -> Dict[str, str]:
        return {
            "title": self.clean_text(source.get("title", "")),
            "snippet": self.clean_text(source.get("snippet", "")),
            "url": (source.get("url", "") or "").strip(),
            "excerpt": self.clean_text(source.get("excerpt", "")),
        }

    def _normalize_url_key(self, url: str) -> str:
        raw = (url or "").strip().strip("`").strip()
        if not raw:
            return ""
        try:
            parsed = urlparse(raw)
            netloc = (parsed.netloc or "").lower().replace("www.", "")
            path = (parsed.path or "/").rstrip("/") or "/"
            return f"{netloc}{path}"
        except Exception:
            return raw.lower().rstrip("/")

    def _validate_evidence(self, evidence_rows: List[Dict[str, Any]], valid_sources: List[Dict[str, str]]) -> Dict[str, Any]:
        source_map = {}
        for src in valid_sources:
            key = self._normalize_url_key(src.get("url", ""))
            if key:
                source_map[key] = src

        verified = []
        unverified = []
        for row in evidence_rows or []:
            source_url = (row.get("source_url") or "").strip().strip("`").strip()
            quote = self.clean_text(row.get("quote", ""))
            key = self._normalize_url_key(source_url)
            src = source_map.get(key)
            if not src:
                unverified.append({
                    "insight": row.get("insight", ""),
                    "source_url": source_url,
                    "reason": "source_not_in_fetched_sources"
                })
                continue
            haystacks = [
                self.clean_text(src.get("title", "")),
                self.clean_text(src.get("snippet", "")),
                self.clean_text(src.get("excerpt", ""))
            ]
            if quote and any(quote in h for h in haystacks):
                verified.append({
                    "insight": row.get("insight", ""),
                    "source_url": src.get("url", source_url),
                    "quote": quote
                })
            else:
                unverified.append({
                    "insight": row.get("insight", ""),
                    "source_url": src.get("url", source_url),
                    "reason": "quote_not_locatable_in_fetched_text"
                })
        return {
            "verified": verified,
            "unverified": unverified
        }

    def search_web(self, query: str, max_results: int = 8) -> List[Dict[str, str]]:
        results = []
        try:
            with DDGS() as ddgs:
                for r in ddgs.text(query, max_results=max_results):
                    source = {
                        "title": r.get('title', ''),
                        "snippet": r.get('body', ''),
                        "url": r.get('href', '')
                    }
                    normalized = self.normalize_source(source)
                    if self.is_login_or_blocked_url(normalized["url"]):
                        continue
                    if self.text_quality_score(normalized["title"] + normalized["snippet"]) < 0.65:
                        continue
                    results.append(normalized)
        except Exception as e:
            logger.error(f"DDG Search failed: {e}")
        return results

    def fetch_web_excerpt(self, url: str) -> str:
        if not url:
            return ""
        if self.is_login_or_blocked_url(url):
            return ""
        try:
            resp = requests.get(
                url,
                timeout=8,
                headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) AppleWebKit/537.36"}
            )
            if resp.status_code != 200:
                return ""
            content_type = resp.headers.get("Content-Type", "").lower()
            if "text/html" not in content_type:
                return ""
            html = resp.text
            soup = BeautifulSoup(html, "html.parser")
            page_title = self.clean_text(soup.title.get_text(" ", strip=True) if soup.title else "")
            paragraphs = [self.clean_text(p.get_text(" ", strip=True)) for p in soup.find_all("p")]
            paragraphs = [p for p in paragraphs if len(p) >= 30 and self.text_quality_score(p) >= 0.7]
            excerpt = " ".join(paragraphs[:8]).strip()
            excerpt = self.clean_text(excerpt[:1200])
            if self.is_login_or_blocked_page(page_title, excerpt):
                return ""
            if self.text_quality_score(excerpt) < 0.7:
                return ""
            return excerpt
        except Exception as e:
            logger.warning(f"Fetch web excerpt failed for {url}: {e}")
            return ""

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        genre = context.get('genre')
        if not genre:
            raise ValueError("Genre is required for MarketResearcherAgent")
        logger.info(f"Market research started: genre={genre}")

        query_candidates = [
            f"{genre} 网文 市场趋势 2025 2026",
            f"{genre} 小说 读者偏好 爽点 避雷",
            f"{genre} 小说 平台 热门标签 爆款要素",
            f"{genre} 网络文学 创新方向 内容供给缺口"
        ]
        merged: List[Dict[str, str]] = []
        seen_urls = set()
        for q in query_candidates:
            logger.info(f"Searching web for: {q}")
            rows = self.search_web(q, max_results=6)
            logger.info(f"Search result count: query={q}, count={len(rows)}")
            for r in rows:
                url = (r.get("url") or "").strip()
                title = (r.get("title") or "").strip()
                if not url and not title:
                    continue
                dedupe_key = url or title
                if dedupe_key in seen_urls:
                    continue
                seen_urls.add(dedupe_key)
                merged.append(r)
        merged = merged[:12]
        logger.info(f"Merged candidate sources: {len(merged)}")

        valid_sources = []
        filtered_count = 0
        for item in merged:
            excerpt = self.fetch_web_excerpt(item.get("url", ""))
            normalized = self.normalize_source({
                "title": item.get("title", ""),
                "snippet": item.get("snippet", ""),
                "url": item.get("url", ""),
                "excerpt": excerpt
            })
            if not normalized["url"] or not normalized["title"]:
                filtered_count += 1
                continue
            if self.is_login_or_blocked_url(normalized["url"]):
                filtered_count += 1
                continue
            if self.is_login_or_blocked_page(normalized["title"], normalized["snippet"] + " " + normalized["excerpt"]):
                filtered_count += 1
                continue
            if self.text_quality_score(normalized["title"] + normalized["snippet"] + normalized["excerpt"]) < 0.7:
                filtered_count += 1
                continue
            if len(normalized["excerpt"]) < 120:
                filtered_count += 1
                continue
            valid_sources.append(normalized)
        valid_sources = valid_sources[:8]
        logger.info(f"Valid sources selected: {len(valid_sources)}, filtered={filtered_count}")

        search_context = ""
        if valid_sources:
            search_context = "以下为联网检索与网页正文摘录：\n"
            for i, res in enumerate(valid_sources):
                search_context += (
                    f"{i+1}. 标题: {res.get('title', '')}\n"
                    f"   链接: {res.get('url', '')}\n"
                    f"   搜索摘要: {res.get('snippet', '')}\n"
                    f"   正文摘录: {res.get('excerpt', '')}\n\n"
                )
        else:
            search_context = "（联网检索无结果，以下报告基于模型知识推断，可信度较低）"

        system_prompt = """你是一位资深网络文学市场分析师。请基于联网检索资料输出可执行、可验证、细节充分的报告。
要求：
1) 优先使用给定来源，不要凭空捏造数据。
2) 给出平台偏好、读者分层、题材融合机会、高风险雷区。
3) 输出中的 evidence 必须引用来源链接和关键信息。
4) 如果无法验证来源或引文，请将 evidence 置空，不要编造 quote。
"""
        prompt = f"""请为“{genre}”流派的小说生成一份市场趋势报告。

{search_context}

输出格式（JSON）：
{{
    "trends": ["趋势1", "趋势2", "趋势3"],
    "hot_elements": ["热门元素1", "热门元素2", "热门元素3"],
    "audience_preferences": "分层读者偏好描述（至少120字）",
    "innovation_suggestions": "创新建议（至少120字）",
    "risk_alerts": ["雷区1", "雷区2"],
    "content_gaps": ["供给缺口1", "供给缺口2"],
    "evidence": [
        {{"insight": "结论", "source_url": "https://...", "quote": "来源中的关键句"}}
    ]
}}
"""
        
        response = self.llm.generate(prompt=prompt, system_prompt=system_prompt)
        logger.info("Market research LLM response received")

        try:
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            json_str = match.group(1) if match else response
            data = json.loads(json_str)
            validated = self._validate_evidence(data.get("evidence", []), valid_sources)
            data["evidence"] = validated["verified"]
            data["unverified_evidence"] = validated["unverified"]
            data["evidence_validation"] = {
                "verified_count": len(validated["verified"]),
                "unverified_count": len(validated["unverified"]),
                "policy": "quote must be locatable in fetched snippet/excerpt and source_url must be fetched"
            }
            data["research_meta"] = {
                "query_count": len(query_candidates),
                "source_count": len(valid_sources),
                "search_engine": "duckduckgo"
            }
            data["sources"] = valid_sources
            logger.info("Market research finished with structured JSON output")
            return data
        except Exception:
            logger.warning("Market research JSON parse failed, fallback to raw_report")
            return {
                "raw_report": response,
                "trends": [],
                "hot_elements": [],
                "audience_preferences": "解析失败，请查看 raw_report",
                "innovation_suggestions": "",
                "risk_alerts": [],
                "content_gaps": [],
                "evidence": [],
                "research_meta": {
                    "query_count": len(query_candidates),
                    "source_count": len(valid_sources),
                    "search_engine": "duckduckgo"
                },
                "sources": valid_sources
            }

    def generate_market_report(self, genre: str) -> Dict[str, Any]:
        return self.run({"genre": genre})
