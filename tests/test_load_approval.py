from copy import deepcopy

import pytest

from hinge_recall.load_approval.contracts import StageInputError
from hinge_recall.load_approval.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "hinge_union": [
        {"sku": "M08-A", "channels": ["maker", "mount"], "rrf": 0.18181818181818182},
        {"sku": "M08-B", "channels": ["maker"], "rrf": 0.08333333333333333},
        {"sku": "X38", "channels": ["mount"], "rrf": 0.08333333333333333},
    ],
    "hinges": [
        {"sku": "M08-A", "code": "MUSEUM08", "pitch": 38, "kg": 18, "stock": 4},
        {"sku": "X38", "code": "UNIV", "pitch": 39, "kg": 25, "stock": 9},
        {"sku": "M08-B", "code": "MUSEUM08", "pitch": 42, "kg": 8, "stock": 6},
    ],
    "door_kg": 18,
    "pitch": 38,
    "tolerance": 1,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_load_approval_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "approved_hinges.0.sku") == "M08-A"
    assert value_at(data, "approved_hinges.0.reserve_kg") == 0
    assert value_at(data, "blocked_hinges.0.reason") == "wrong-mount"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_maker_exact_match_cannot_override_load(inputs):
    change = {"door_kg": 20}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "approved_hinges.0.sku") == "X38"
    assert value_at(data, "blocked_hinges.0.reason") == "load-exceeds-rating"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_shell_sees_missing_stock_as_unavailable(inputs):
    change = {"hinges": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "approved_hinges") == []
    assert value_at(data, "blocked_hinges.0.reason") == "out-of-stock"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_permit_nearer_with_wider_mount_if_load_suffices(inputs):
    change = {"tolerance": 4, "door_kg": 8}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "approved_hinges.1.sku") == "M08-B"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_hinge_union_is_a_contract_failure(inputs):
    inputs.pop("hinge_union")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "load_approval"
    assert invalid.value.fields == [{"field": "hinge_union", "kind": "missing"}]
    assert "hinge_union" in schema()["required"]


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
