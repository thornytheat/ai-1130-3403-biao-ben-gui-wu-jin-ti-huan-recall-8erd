from copy import deepcopy

import pytest

from hinge_recall.channel_union.contracts import StageInputError
from hinge_recall.channel_union.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "maker_hits": ["M08-A", "M08-B"],
    "mount_hits": [{"sku": "M08-A", "distance": 0}, {"sku": "X38", "distance": 1}],
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_channel_union_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "hinge_union.0.sku") == "M08-A"
    assert value_at(data, "hinge_union.0.channels") == ["maker", "mount"]
    assert value_at(data, "hinge_union.1.sku") == "M08-B"
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_one_sku_across_two_channels_is_one_candidate(inputs):
    change = {"maker_hits": ["X38"]}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "hinge_union.0.sku") == "X38"
    assert value_at(data, "hinge_union.0.channels") == ["maker", "mount"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_absent_maker_does_not_block_dimensions(inputs):
    change = {"maker_hits": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "hinge_union.0.channels") == ["mount"]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_channel_has_no_candidate(inputs):
    change = {"maker_hits": [], "mount_hits": []}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "hinge_union") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_maker_hits_is_a_contract_failure(inputs):
    inputs.pop("maker_hits")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "channel_union"
    assert invalid.value.fields == [{"field": "maker_hits", "kind": "missing"}]
    assert "maker_hits" in schema()["required"]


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
