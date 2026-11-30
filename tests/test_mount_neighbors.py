from copy import deepcopy

import pytest

from hinge_recall.mount_neighbors.contracts import StageInputError
from hinge_recall.mount_neighbors.service import execute, inspect, schema
from conftest import value_at


DOCUMENT = {
    "hinges": [
        {"sku": "M08-A", "code": "MUSEUM08", "pitch": 38, "kg": 18, "stock": 4},
        {"sku": "X38", "code": "UNIV", "pitch": 39, "kg": 25, "stock": 9},
        {"sku": "M08-B", "code": "MUSEUM08", "pitch": 42, "kg": 8, "stock": 6},
    ],
    "pitch": 38,
    "tolerance": 1,
}


@pytest.fixture
def inputs():
    return deepcopy(DOCUMENT)


def test_mount_neighbors_reconciles_reference_document(inputs):
    data = execute(inputs)
    assert value_at(data, "mount_hits") == [
        {"sku": "M08-A", "distance": 0},
        {"sku": "X38", "distance": 1},
    ]
    assert value_at(data, "range_mm") == [37, 39]
    recorded = inspect(inputs)
    assert recorded["data"] == data
    assert recorded["observations"]


def test_upper_pitch_boundary_is_inclusive(inputs):
    change = {"tolerance": 0}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "mount_hits") == [{"sku": "M08-A", "distance": 0}]
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_broad_pitch_preserves_nearest_first(inputs):
    change = {"tolerance": 4}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "mount_hits.2.sku") == "M08-B"
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_no_geometry_is_explicit(inputs):
    change = {"pitch": 60}
    inputs.update(change)
    data = execute(inputs)
    assert value_at(data, "mount_hits") == []
    reviewed = inspect(inputs)
    assert reviewed["data"] == data
    assert reviewed["outputs"] == sorted(data)


def test_missing_hinges_is_a_contract_failure(inputs):
    inputs.pop("hinges")
    with pytest.raises(StageInputError) as invalid:
        execute(inputs)
    assert invalid.value.stage == "mount_neighbors"
    assert invalid.value.fields == [{"field": "hinges", "kind": "missing"}]
    assert "hinges" in schema()["required"]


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
