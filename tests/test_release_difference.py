from copy import deepcopy

import pytest

from hinge_recall.comparison import compare
from hinge_recall.documents import read_scenario
from hinge_recall.workflow import run


@pytest.fixture
def case():
    return deepcopy(read_scenario("regular"))


def amend(case, **fields):
    return {**case, **fields}


def test_catalog_correction_downgrades_remaining_parts_to_compatible(case):
    """编码更正后只剩尺寸近似的货号只能按兼容件列明，原厂身份失效。"""
    report = compare(case, amend(case, model="museum-09"))
    action = report["action"]
    assert report["changes"][0]["stage"] == "manufacturer_codes"
    assert action["outcome"] == "relabel"
    assert action["keep"] == ["M08-A", "X38"]
    assert action["withdraw"] == []
    assert action["compatible_only"] == ["M08-A", "X38"]
    assert action["brand_voided"] == ["M08-A"]
    assert action["voided"] == []
    assert action["purchase_handoff"] == []
    assert action["next_desk"] == "stockroom"


def test_load_rule_update_voids_released_parts_and_hands_off_substitute(case):
    """承重规则更新后原先放行的件作废，改为替补或采购交接。"""
    report = compare(case, amend(case, door_kg=20))
    action = report["action"]
    assert report["first_changed_stage"] == "load_approval"
    assert action["outcome"] == "swap-and-source"
    assert action["withdraw"] == ["M08-A"]
    assert action["withdraw_reasons"] == {"M08-A": "load-exceeds-rating"}
    assert action["voided"] == ["M08-A"]
    assert action["keep"] == ["X38"]
    assert action["purchase_handoff"] == [
        {"sku": "M08-A", "reason": "load-exceeds-rating"}
    ]
    assert "M08-A" not in action["keep"]


def test_under_rated_parts_never_enter_the_release(case):
    report = compare(case, amend(case, door_kg=30))
    action = report["action"]
    assert report["after"]["decision"] == "source"
    assert report["decisions_differ"] is True
    assert action["withdraw"] == ["M08-A", "X38"]
    assert action["voided"] == ["M08-A", "X38"]
    assert action["keep"] == []
    assert action["substitutes"] == []
    assert action["outcome"] == "recall-and-source"
    assert action["task"] == "open-external-purchase"
    assert action["next_desk"] == "parts-sourcing"


def test_prepared_ticket_only_swaps_the_broken_part_with_full_substitute():
    """已备料且替补齐全时只替换坏件，不整单换发压住别处。"""
    original = amend(read_scenario("regular"), limit=1)
    report = compare(original, amend(original, door_kg=20))
    action = report["action"]
    assert report["before"]["handoff"]["pick"][0]["sku"] == "M08-A"
    assert action["prepared"] is True
    assert action["substitutes_complete"] is True
    assert action["outcome"] == "swap"
    assert action["withdraw"] == ["M08-A"]
    assert action["substitutes"] == ["X38"]
    assert action["keep"] == []
    assert action["purchase_handoff"] == []


def test_capacity_trim_is_not_a_broken_part(case):
    report = compare(case, amend(case, limit=1))
    action = report["action"]
    assert action["outcome"] == "trim"
    assert action["withdraw"] == ["X38"]
    assert action["withdraw_reasons"] == {"X38": "capacity-trim"}
    assert action["voided"] == []
    assert action["keep"] == ["M08-A"]
    assert action["purchase_handoff"] == []
    assert action["alternates"] == ["X38"]


def test_unprepared_ticket_is_reissued_as_a_whole(case):
    original = amend(case, door_kg=30)
    report = compare(original, case)
    action = report["action"]
    assert original["door_kg"] == 30 and run(original)["result"]["decision"] == "source"
    assert action["prepared"] is False
    assert action["outcome"] == "issue"
    assert action["keep"] == []
    assert action["substitutes"] == ["M08-A", "X38"]


def test_replaying_the_same_correction_twice_yields_one_stable_sheet(case):
    amendment = amend(case, model="museum-09", door_kg=20, limit=1)
    first = compare(case, amendment)["action"]
    second = compare(case, amendment)["action"]
    assert first == second
    assert first["withdraw"] and first["keep"]
    replay = compare(amendment, amendment)["action"]
    assert replay["outcome"] == "no-change"
    assert replay["withdraw"] == []


def test_identical_documents_produce_a_no_change_sheet(case):
    action = compare(case, dict(reversed(tuple(case.items()))))["action"]
    assert action["outcome"] == "no-change"
    assert action["withdraw"] == []
    assert action["substitutes"] == []
    assert action["keep"] == ["M08-A", "X38"]


def test_sheet_exposes_business_lists_through_the_api(client, case):
    response = client.post(
        "/api/compare", json={"original": case, "amendment": amend(case, door_kg=20)}
    )
    assert response.status_code == 200
    action = response.json()["action"]
    assert set(action) >= {
        "withdraw",
        "keep",
        "substitutes",
        "voided",
        "compatible_only",
        "purchase_handoff",
        "outcome",
        "prepared",
        "substitutes_complete",
        "next_desk",
    }
