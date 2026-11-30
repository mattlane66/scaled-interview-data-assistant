from copy import deepcopy

import pytest

from simulation.maier_lightgbm import FEATURES, feature_frame, parse, run


def fixture():
    rows = []
    for concept in range(5):
        for unit in range(30):
            rows.append({
                "unit_id": f"{concept}-{unit}",
                "concept_id": str(concept),
                "rating": 1 + (concept + unit) % 5,
                "features": dict.fromkeys(FEATURES, str(unit % 3)),
            })
    return {
        "design": {
            "human_collection_and_use_permitted": True,
            "independent_units_attested": True,
            "frozen_features_attested": True,
            "same_construct_and_stimulus_per_concept": True,
            "construct": "Ordinal fixture",
            "population": "Test fixture",
            "provenance": "Synthetic control for implementation only",
        },
        "rows": rows,
        "seed": 661,
        "iterations": 3,
    }


def test_levels_do_not_use_holdout_categories():
    row = fixture()["rows"][0]
    training, levels = feature_frame([row])
    outsider = deepcopy(row)
    outsider["features"]["gender"] = "UNSEEN"
    outsider["features"]["region"] = None
    validation, _ = feature_frame([outsider], levels)
    assert list(training["gender"].cat.categories) == ["0", "Null"]
    assert validation["gender"].cat.codes.tolist() == [-1]
    assert validation["region"].tolist() == ["Null"]


def test_duplicate_people_cannot_cross_concepts():
    request = fixture()
    request["rows"][-1]["unit_id"] = request["rows"][0]["unit_id"]
    with pytest.raises(ValueError, match="independent respondent"):
        parse(request)


def test_real_lightgbm_replay_on_control_fixture():
    pytest.importorskip("lightgbm")
    request = fixture()
    result = run(request)
    assert result == run(request)
    assert result["grade_promotion"] is False
    for split in result["splits"]:
        assert len(split["train_concepts"]) == 2
        assert len(split["test_concepts"]) == 3
        assert set(split["train_concepts"]).isdisjoint(split["test_concepts"])
        assert 0 <= split["ks_similarity"] <= 1
