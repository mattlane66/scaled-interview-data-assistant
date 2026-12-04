import copy
import unittest

from simulation.ssr_comparison import compare_elicitation, cross_concept_prediction


def fixture():
    design = dict.fromkeys(
        ("human_collection_and_use_permitted", "holdout_isolated",
         "anchors_and_model_frozen", "independent_units_attested",
         "same_construct_and_stimulus_per_concept"), True
    )
    design.update(construct="intent", anchor_version="fixture", model_version="fixture",
                  population="synthetic arithmetic", provenance="test")
    concepts = []
    for i in (1, 3, 5):
        concepts.append({
            "concept_id": str(i),
            "human": [{"unit_id": f"h{i}-{j}", "rating": i} for j in range(4)],
            "synthetic": [{"unit_id": f"s{i}-{j}",
                           "rating_probabilities": [float(x == i) for x in range(1, 6)]}
                          for j in range(2)],
        })
    return {"design": design, "concepts": concepts, "split_size": 2, "draws": 10, "seed": 1}


class SSRComparisonTests(unittest.TestCase):
    def test_matched(self):
        req = {"matched_methods_attested": True, "comparison_seed": 1,
               "comparison_draws": 100,
               "methods": {k: fixture() for k in ("DIRECT", "FOLLOWUP", "SSR")}}
        result = compare_elicitation(req)
        contrast = result["paired_concept_contrasts"]["DIRECT"]["tvd"]
        self.assertEqual(contrast["mean_ssr_advantage"], 0)
        bad = copy.deepcopy(req)
        bad["methods"]["DIRECT"]["concepts"][0]["human"][0]["rating"] = 2
        with self.assertRaises(ValueError):
            compare_elicitation(bad)

    def test_heldout(self):
        design = dict.fromkeys(("held_out_concepts_attested", "real_outcomes_attested",
                                "frozen_features_attested", "independent_units_attested"), True)
        rows = [{"unit_id": str(i), "concept_id": str(i),
                 "rating": i, "features": {"x": i}} for i in (1, 2, 3, 4)]
        req = {"design": design, "alpha": 1, "features": ["x"],
               "train": rows[:2], "test": rows[2:]}
        self.assertLess(cross_concept_prediction(req)["concept_macro_mae"],
                        cross_concept_prediction(req)["baseline_macro_mae"])
        req["test"][0]["concept_id"] = "1"
        with self.assertRaises(ValueError):
            cross_concept_prediction(req)


def test_matched_feature_ablation_controls_incremental_signal(tmp_path):
    import json
    import subprocess
    import sys
    design = dict.fromkeys(("held_out_concepts_attested", "real_outcomes_attested",
                            "frozen_features_attested", "independent_units_attested"), True)

    def partition(first):
        return [
            {"unit_id": f"{c}/{i}", "concept_id": str(c),
             "rating": y, "features": {"fixed": 0, "added": z}}
            for c in range(first, first + 2)
            for i, (z, y) in enumerate(((-1, 1), (1, 5)))
        ]

    request = {"design": design, "alpha": 1.0, "features": ["fixed", "added"],
               "baseline_features": ["fixed"], "train": partition(0), "test": partition(2)}
    result = cross_concept_prediction(request)
    # Centered unit-variance feature x: beta=(x'y)/(x'x+1)=8/5.
    assert abs(result["concept_macro_mae"] - .4) < 1e-12
    assert abs(result["matched_ablation"]["macro_mae_gain"] - 1.6) < 1e-12
    for row in request["test"]:
        row["rating"] = 6 - row["rating"]
    inputs, output = tmp_path / "input.json", tmp_path / "output.json"
    payload = {"operation": "cross_concept_prediction", "input": request}
    inputs.write_text(json.dumps(payload), encoding="utf-8")
    subprocess.run([sys.executable, "-m", "simulation.lead_user_bridge", str(inputs), str(output)],
                   check=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["grade_promotion"] is False
    assert abs(report["result"]["matched_ablation"]["macro_mae_gain"] + 1.6) < 1e-12
