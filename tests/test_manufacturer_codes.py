from copy import deepcopy

import pytest

from hinge_recall.manufacturer_codes.contracts import StageInputError
from hinge_recall.manufacturer_codes.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "model": "museum-08",
    "hinges": [
        {"sku": "M08-A", "code": "MUSEUM08", "pitch": 38, "kg": 18, "stock": 4},
        {"sku": "X38", "code": "UNIV", "pitch": 39, "kg": 25, "stock": 9},
        {"sku": "M08-B", "code": "MUSEUM08", "pitch": 42, "kg": 8, "stock": 6},
    ],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_manufacturer_codes_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "maker_hits") == ["M08-A", "M08-B"]
    assert value_at(data, "canonical_code") == "MUSEUM08"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_separators_do_not_erase_leading_zero(inputs):
    change = {"model": "Museum-008"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "maker_hits") == []
    assert value_at(data, "canonical_code") == "MUSEUM008"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_case_and_dash_find_both_batches(inputs):
    change = {"model": "muSEUm 08"}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "maker_hits") == ["M08-A", "M08-B"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_absent_manufacturer_catalog(inputs):
    change = {"hinges": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "maker_hits") == []
    assert value_at(data, "catalog_codes") == 0
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_model_is_a_contract_failure(inputs):
    inputs.pop("model")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "manufacturer_codes"
    assert invalid.value.fields == [{"field": "model", "kind": "missing"}]
    assert "model" in schema()["required"]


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
