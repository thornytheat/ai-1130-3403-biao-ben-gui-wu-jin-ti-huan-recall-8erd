from copy import deepcopy

import pytest

from hinge_recall.hinge_picklist.contracts import StageInputError
from hinge_recall.hinge_picklist.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "approved_hinges": [
        {
            "channels": ["maker", "mount"],
            "rrf": 0.18181818181818182,
            "sku": "M08-A",
            "available": 4,
            "reserve_kg": 0,
        },
        {
            "channels": ["mount"],
            "rrf": 0.08333333333333333,
            "sku": "X38",
            "available": 9,
            "reserve_kg": 7,
        },
    ],
    "blocked_hinges": [{"sku": "M08-B", "reason": "wrong-mount"}],
    "limit": 2,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_hinge_picklist_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "decision") == "pick"
    assert value_at(data, "handoff.pick.0.sku") == "M08-A"
    assert value_at(data, "handoff.desk") == "stockroom"
    assert value_at(data, "handoff.release_checks.0.shop_checks") == [
        "rated-at-required-load"
    ]
    assert value_at(data, "handoff.release_checks.1.shop_checks") == [
        "check-interchangeable-before-issue"
    ]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_cutoff_moves_excess_to_reserve(inputs):
    change = {"limit": 1}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "handoff.reserve") == ["X38"]
    assert value_at(data, "handoff.pick.0.sku") == "M08-A"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_empty_stock_routes_to_external_sourcing(inputs):
    change = {"approved_hinges": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "source"
    assert value_at(data, "handoff.pick") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_rejection_is_valid_after_strict_filter(inputs):
    change = {"blocked_hinges": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "decision") == "pick"
    assert value_at(data, "handoff.rejected") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_approved_hinges_is_a_contract_failure(inputs):
    inputs.pop("approved_hinges")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "hinge_picklist"
    assert invalid.value.fields == [{"field": "approved_hinges", "kind": "missing"}]
    assert "approved_hinges" in schema()["required"]


def test_reinspection_preserves_the_original_document(inputs):
    original = deepcopy(inputs)
    first = inspect(inputs)
    reordered = dict(reversed(tuple(inputs.items())))
    second = inspect({**reordered, "unrelated_document_reference": "R-extern"})
    assert first == second
    assert inputs == original
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64


def test_result_edits_do_not_contaminate_a_second_review(inputs):
    prior = inspect(inputs)
    expected = deepcopy(prior)
    prior["data"].clear()
    prior["observations"].clear()
    assert inspect(inputs) == expected
    assert set(expected["inputs"]) == inputs.keys()
