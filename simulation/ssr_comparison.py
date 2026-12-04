"""Matched elicitation comparison and concept-held-out prediction benchmark."""
from __future__ import annotations

import argparse
import json
import random
import statistics as st
from pathlib import Path

import numpy as np
from sklearn.linear_model import Ridge

from simulation.ssr_benchmark import benchmark


def compare_elicitation(request):
    """Same human cohort and generated profile IDs, frozen methods and concepts."""
    if request["matched_methods_attested"] is not True:
        raise ValueError("Matched prompts, stimuli, profiles and method isolation required")
    inputs = request["methods"]
    if set(inputs) != {"DIRECT", "FOLLOWUP", "SSR"}:
        raise ValueError("Require direct, follow-up numeric and SSR methods")
    baseline = inputs["SSR"]
    design_keys = ("construct", "population", "provenance")
    for value in inputs.values():
        if value.get("cohort_design","FIXED_SIZE") != baseline.get("cohort_design","FIXED_SIZE"):
            raise ValueError("Cohort designs differ")
        for key in ("split_size", "seed", "draws"):
            if value.get(key) != baseline.get(key):
                raise ValueError("Resampling configuration differs")
        if any(value["design"][k] != baseline["design"][k] for k in design_keys):
            raise ValueError("Methods must share the same outcome, population and provenance")

    def spine(data):
        return {
            c["concept_id"]: (
                sorted((r["unit_id"], r["rating"]) for r in c["human"]),
                sorted(r["unit_id"] for r in c["synthetic"]),
            )
            for c in data["concepts"]
        }

    if any(spine(v) != spine(baseline) for v in inputs.values()):
        raise ValueError("Human ratings and generated profile IDs must match across methods")
    results = {key: benchmark(value) for key, value in sorted(inputs.items())}
    seed = request["comparison_seed"]
    draws = request["comparison_draws"]
    if type(seed) is not int or type(draws) is not int or not 100 <= draws <= 20000:
        raise ValueError("Declare seed and 100–20000 comparison draws")
    rng = random.Random(seed)
    contrasts = {}
    ssr = results["SSR"]["by_concept"]
    for method in ("DIRECT", "FOLLOWUP"):
        other = results[method]["by_concept"]
        diffs = {
            "ks_similarity": [
                a["ks_similarity"] - b["ks_similarity"]
                for a, b in zip(ssr, other, strict=True)
            ],
            "tvd": [b["tvd"] - a["tvd"] for a, b in zip(ssr, other, strict=True)],
        }
        contrasts[method] = {}
        for metric, values in diffs.items():
            samples = sorted(
                st.mean(rng.choices(values, k=len(values))) for _ in range(draws)
            )
            contrasts[method][metric] = {
                "mean_ssr_advantage": st.mean(values),
                "percentile_95": [
                    samples[int(.025 * (draws - 1))],
                    samples[int(.975 * (draws - 1))],
                ],
            }
    return {
        "methods": results, "paired_concept_contrasts": contrasts,
        "grade_promotion": False, "comparison_seed": seed, "comparison_draws": draws,
        "note": "Descriptive paired concept bootstrap; independent sampled concepts are "
                "required for inference. No method is selected on final holdout.",
    }


def cross_concept_prediction(request):
    """Explicit train/test concept separation, fixed ridge baseline.

    This is an adaptation, not Maier's LightGBM experiment or a new training pipeline.
    """
    design = request["design"]
    for field in ("held_out_concepts_attested", "real_outcomes_attested",
                  "frozen_features_attested", "independent_units_attested"):
        if design.get(field) is not True:
            raise ValueError("Missing design attestation: " + field)
    alpha = request["alpha"]
    if type(alpha) not in (int, float) or not np.isfinite(alpha) or alpha <= 0:
        raise ValueError("Predeclare positive finite ridge penalty")
    feature_names = request["features"]
    if (not isinstance(feature_names, list) or not feature_names
            or len(set(feature_names)) != len(feature_names)):
        raise ValueError("Declare unique feature names")
    baseline_features = request.get("baseline_features")
    if baseline_features is not None and (
        not isinstance(baseline_features, list) or not baseline_features
        or any(not isinstance(key, str) or key not in feature_names for key in baseline_features)
        or len(set(baseline_features)) != len(baseline_features)
        or len(baseline_features) >= len(feature_names)
    ):
        raise ValueError("use a nonempty proper feature subset for the matched baseline")
    units = set()

    def parse(rows):
        if not isinstance(rows, list) or len(rows) < 2:
            raise ValueError("Need at least two rows per partition")
        x, y, groups = [], [], []
        for r in rows:
            key, concept = r["unit_id"], r["concept_id"]
            if not isinstance(key, str) or not key or key in units:
                raise ValueError("Repeated or invalid sampling unit")
            if not isinstance(concept, str) or not concept:
                raise ValueError("Explicit concept IDs required")
            units.add(key)
            if set(r["features"]) != set(feature_names):
                raise ValueError("Feature mismatch")
            values = [r["features"][k] for k in feature_names]
            rating = r["rating"]
            if any(type(v) not in (int, float) or not np.isfinite(v) for v in values):
                raise ValueError("Complete finite numeric features required")
            if type(rating) is not int or not 1 <= rating <= 5:
                raise ValueError("Outcome must be a rating 1..5")
            x.append(values)
            y.append(rating)
            groups.append(concept)
        return np.asarray(x), np.asarray(y), groups

    xt, yt, train = parse(request["train"])
    xv, yv, test = parse(request["test"])
    if set(train) & set(test):
        raise ValueError("Concept leakage across train/test")
    if len(set(train)) < 2 or len(set(test)) < 2:
        raise ValueError("Need multiple concepts per partition")
    mean = xt.mean(axis=0)
    sd = xt.std(axis=0)
    sd[sd == 0] = 1
    standardized_train = (xt - mean) / sd
    standardized_test = (xv - mean) / sd
    model = Ridge(alpha=alpha).fit(standardized_train, yt)
    prediction = model.predict(standardized_test)
    ablation_errors = None
    if baseline_features is not None:
        columns = [feature_names.index(name) for name in baseline_features]
        ablation = Ridge(alpha=alpha).fit(standardized_train[:, columns], yt)
        ablation_errors = abs(ablation.predict(standardized_test[:, columns]) - yv)
    baseline = float(yt.mean())
    errors = abs(prediction - yv)
    constant_errors = abs(baseline - yv)
    by_concept = []
    for c in sorted(set(test)):
        idx = np.array([v == c for v in test])
        by_concept.append({
            "concept_id": c, "n": int(idx.sum()),
            "ridge_mae": float(errors[idx].mean()),
            "training_mean_mae": float(constant_errors[idx].mean()),
        })
        if ablation_errors is not None:
            row = by_concept[-1]
            row["matched_baseline_mae"] = float(ablation_errors[idx].mean())
            row["mae_gain"] = row["matched_baseline_mae"] - row["ridge_mae"]
    result = {
        "model": "FIXED_RIDGE_ADAPTATION", "alpha": alpha,
        "n_train": len(train), "n_test": len(test),
        "n_train_concepts": len(set(train)), "n_test_concepts": len(set(test)),
        "concept_macro_mae": st.mean(r["ridge_mae"] for r in by_concept),
        "baseline_macro_mae": st.mean(r["training_mean_mae"] for r in by_concept),
        "by_concept": by_concept, "grade_promotion": False,
        "note": "Feature provenance and holdout isolation attested, not proven. "
                "No causal or purchase prediction claim.",
    }
    if baseline_features is not None:
        result["matched_ablation"] = {
            "baseline_features": baseline_features,
            "added_features": [name for name in feature_names if name not in baseline_features],
            "matched_baseline_macro_mae": st.mean(r["matched_baseline_mae"] for r in by_concept),
            "macro_mae_gain": st.mean(row["mae_gain"] for row in by_concept),
        }
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    request = json.loads(args.input.read_text(encoding="utf-8"))
    op = request.pop("operation")
    operations = {"compare_elicitation": compare_elicitation,
                  "cross_concept_prediction": cross_concept_prediction}
    if op not in operations:
        raise ValueError("Unknown operation")
    result = operations[op](request)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
