import hashlib
import re
from typing import List, Dict, Any, Optional
from src.core.knowledge_graph import KnowledgeGraph

class LogicGuard:
    def __init__(self, knowledge_graph: KnowledgeGraph):
        self.kg = knowledge_graph

    def check_consistency(self, content: str, involved_entities: List[str]) -> Dict[str, Any]:
        """
        Check content against logical rules based on knowledge graph state.
        """
        conflicts: List[Dict[str, Any]] = []
        checked_names = set()
        for entity_id in involved_entities:
            entity_state = self.kg.get_entity_state(entity_id)
            if not entity_state:
                continue
                
            props = entity_state['entity']['properties']
            name = entity_state['entity']['name']
            if name in checked_names:
                continue
            checked_names.add(name)
            
            # Rule 1: Life Status
            if props.get('status') == 'DEAD':
                if name in content: 
                    evidence_span = self._extract_evidence_span(content, name)
                    conflicts.append(
                        self._build_issue(
                            rule="life_status",
                            severity="CRITICAL",
                            description=f"Character {name} is DEAD but appears in content.",
                            evidence_span=evidence_span,
                            rewrite_hint=f"说明{name}出场为回忆/幻觉，或改为在世角色执行当前动作。",
                            signature_seed=f"{name}:dead_appears"
                        )
                    )

            current_location = props.get('location')
            location_issue = self.check_location_continuity(content, entity_state['entity'], current_location)
            if location_issue:
                conflicts.append(location_issue)

            inventory = props.get('inventory')
            if not isinstance(inventory, list):
                inventory = []
            item_issue = self.check_item_ownership(content, entity_state['entity'], inventory)
            if item_issue:
                conflicts.append(item_issue)
        conflicts = self._dedupe_conflicts(conflicts)
        return {
            "passed": len(conflicts) == 0,
            "conflicts": conflicts
        }

    def check_location_continuity(self, content: str, entity: Dict[str, Any], previous_location: str) -> Optional[Dict[str, Any]]:
        """
        Check if character moved from previous_location to a new location without explanation.
        Requires extracting location from content (which is hard without NLP).
        For MVP, we assume if 'previous_location' is NOT mentioned, but the character IS mentioned,
        and another location IS mentioned near them, it's a potential jump.
        """
        name = str(entity.get("name", ""))
        if not name or name not in content or not previous_location:
            return None
        if previous_location in content:
            return None

        properties = entity.get("properties", {})
        candidate_locations: List[str] = []
        for key in ["known_locations", "locations", "location_candidates"]:
            value = properties.get(key)
            if isinstance(value, list):
                for loc in value:
                    if isinstance(loc, str) and loc and loc != previous_location and loc not in candidate_locations:
                        candidate_locations.append(loc)

        detected_location = next((loc for loc in candidate_locations if loc in content), None)
        if not detected_location:
            return None

        transition_keywords = ["来到", "到了", "前往", "赶到", "回到", "抵达", "走进", "进入", "从", "离开"]
        if any(keyword in content for keyword in transition_keywords):
            return None

        evidence_span = self._extract_evidence_span(content, detected_location)
        return self._build_issue(
            rule="location_continuity",
            severity="MAJOR",
            description=f"{name}从{previous_location}切换到{detected_location}，但缺少承接描述。",
            evidence_span=evidence_span,
            rewrite_hint=f"补充{name}从{previous_location}移动到{detected_location}的过渡动作或时间承接。",
            signature_seed=f"{name}:{previous_location}:{detected_location}"
        )

    def check_item_ownership(self, content: str, entity: Dict[str, Any], inventory: List[str]) -> Optional[Dict[str, Any]]:
        """
        Check if character uses an item they don't have.
        """
        name = str(entity.get("name", ""))
        if not name or name not in content:
            return None

        normalized_inventory = {str(item) for item in inventory if isinstance(item, str)}
        tracked_items = set(normalized_inventory)
        property_items = entity.get("properties", {}).get("known_items", [])
        if isinstance(property_items, list):
            tracked_items.update({str(item) for item in property_items if isinstance(item, str)})
        tracked_items.update({"马车", "长剑", "手枪", "匕首", "令牌", "钥匙", "对讲机", "药剂", "火把"})

        usage_verbs = ["使用", "拿起", "掏出", "挥舞", "驾驶", "骑上", "点燃", "打开", "举起", "扣动", "端起"]
        for item in tracked_items:
            if item in normalized_inventory:
                continue
            if item not in content:
                continue
            if self._has_implied_ownership(content, item):
                continue
            item_pattern = re.escape(item)
            name_pattern = re.escape(name)
            if not any(
                re.search(name_pattern + r".{0,12}" + re.escape(verb) + r".{0,8}" + item_pattern, content)
                or re.search(name_pattern + r".{0,12}" + item_pattern + r".{0,8}" + re.escape(verb), content)
                for verb in usage_verbs
            ):
                continue
            evidence_span = self._extract_evidence_span(content, item)
            return self._build_issue(
                rule="item_ownership",
                severity="MAJOR",
                description=f"{name}使用了未登记持有的物品：{item}。",
                evidence_span=evidence_span,
                rewrite_hint=f"为{name}补充获得{item}的过程，或改用其已持有物品。",
                signature_seed=f"{name}:{item}:ownership"
            )
        return None

    def _has_implied_ownership(self, content: str, item: str) -> bool:
        item_pattern = re.escape(item)
        implied_patterns = [
            rf"(口袋|身上|手里|手中|背包|包里).{{0,6}}{item_pattern}",
            rf"自己.{{0,4}}{item_pattern}",
            rf"{item_pattern}.{{0,6}}(在|从).{{0,6}}(口袋|身上|手里|背包)"
        ]
        return any(re.search(pattern, content) for pattern in implied_patterns)

    def _extract_evidence_span(self, content: str, token: str, window: int = 16) -> str:
        index = content.find(token)
        if index < 0:
            return token
        start = max(0, index - window)
        end = min(len(content), index + len(token) + window)
        return content[start:end]

    def _build_issue(
        self,
        rule: str,
        severity: str,
        description: str,
        evidence_span: str,
        rewrite_hint: str,
        signature_seed: str
    ) -> Dict[str, Any]:
        signature_raw = f"{rule}|{severity}|{signature_seed}|{evidence_span}"
        signature = hashlib.sha1(signature_raw.encode("utf-8")).hexdigest()[:16]
        return {
            "rule": rule,
            "severity": severity,
            "description": description,
            "evidence_span": evidence_span,
            "rewrite_hint": rewrite_hint,
            "signature": signature,
            "suggestion": rewrite_hint
        }

    def _dedupe_conflicts(self, conflicts: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        deduped: List[Dict[str, Any]] = []
        seen = set()
        for issue in conflicts:
            key = (
                issue.get("rule", ""),
                issue.get("severity", ""),
                issue.get("description", ""),
                issue.get("evidence_span", ""),
                issue.get("rewrite_hint", "")
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(issue)
        return deduped
