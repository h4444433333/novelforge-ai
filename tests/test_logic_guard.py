import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.core.logic_guard import LogicGuard


class FakeKnowledgeGraph:
    def __init__(self, entity_states):
        self.entity_states = entity_states

    def get_entity_state(self, entity_id):
        return self.entity_states.get(entity_id)


def test_logic_guard_outputs_structured_dead_conflict():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "王叔",
                    "type": "Character",
                    "properties": {"status": "DEAD", "location": "王府", "inventory": []},
                },
                "relations": [],
            }
        }
    )
    guard = LogicGuard(kg)
    result = guard.check_consistency("王叔推门而入，神色凝重。", ["char_1"])
    assert result["passed"] is False
    conflict = next(item for item in result["conflicts"] if item["rule"] == "life_status")
    assert conflict["severity"] == "CRITICAL"
    assert conflict["evidence_span"]
    assert conflict["rewrite_hint"]
    assert conflict["signature"]


def test_logic_guard_detects_location_continuity_break():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "王叔",
                    "type": "Character",
                    "properties": {
                        "status": "ALIVE",
                        "location": "王府",
                        "known_locations": ["城门", "茶馆"],
                        "inventory": [],
                    },
                },
                "relations": [],
            }
        }
    )
    guard = LogicGuard(kg)
    result = guard.check_consistency("王叔在城门与巡防营争执不下。", ["char_1"])
    conflict = next(item for item in result["conflicts"] if item["rule"] == "location_continuity")
    assert conflict["severity"] == "MAJOR"
    assert "王府" in conflict["description"]
    assert "城门" in conflict["description"]
    assert conflict["signature"]


def test_logic_guard_detects_unowned_item_usage():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "王叔",
                    "type": "Character",
                    "properties": {"status": "ALIVE", "location": "王府", "inventory": []},
                },
                "relations": [],
            }
        }
    )
    guard = LogicGuard(kg)
    result = guard.check_consistency("王叔驾驶马车冲出长街。", ["char_1"])
    conflict = next(item for item in result["conflicts"] if item["rule"] == "item_ownership")
    assert conflict["severity"] == "MAJOR"
    assert "马车" in conflict["description"]
    assert conflict["evidence_span"]


def test_logic_guard_ignores_valid_transition_and_owned_item():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "王叔",
                    "type": "Character",
                    "properties": {
                        "status": "ALIVE",
                        "location": "王府",
                        "known_locations": ["城门"],
                        "inventory": ["马车"],
                    },
                },
                "relations": [],
            }
        }
    )
    guard = LogicGuard(kg)
    result = guard.check_consistency("王叔从王府来到城门，随后驾驶马车离开。", ["char_1"])
    assert result["passed"] is True
    assert result["conflicts"] == []


def test_logic_guard_dedupes_duplicate_entities_with_same_name():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "林笑笑",
                    "type": "Character",
                    "properties": {"status": "ALIVE", "location": "公寓", "inventory": []},
                },
                "relations": [],
            },
            "char_2": {
                "entity": {
                    "id": "char_2",
                    "name": "林笑笑",
                    "type": "Character",
                    "properties": {"status": "ALIVE", "location": "公寓", "inventory": []},
                },
                "relations": [],
            },
        }
    )
    guard = LogicGuard(kg)
    result = guard.check_consistency("林笑笑驾驶马车离开小区。", ["char_1", "char_2"])
    conflicts = [c for c in result["conflicts"] if c["rule"] == "item_ownership"]
    assert len(conflicts) == 1


def test_logic_guard_ignores_implied_phone_ownership():
    kg = FakeKnowledgeGraph(
        {
            "char_1": {
                "entity": {
                    "id": "char_1",
                    "name": "林笑笑",
                    "type": "Character",
                    "properties": {"status": "ALIVE", "location": "公寓", "inventory": []},
                },
                "relations": [],
            }
        }
    )
    guard = LogicGuard(kg)
    content = "“嗡！嗡！”两人放在口袋里的手机几乎同时震动。林笑笑掏出手机看了一眼。"
    result = guard.check_consistency(content, ["char_1"])
    conflicts = [c for c in result["conflicts"] if c["rule"] == "item_ownership"]
    assert conflicts == []
