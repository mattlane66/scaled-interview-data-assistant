"""Execute the concept-held-out LightGBM procedure in Maier et al. v3 Appendix D."""

from __future__ import annotations

import argparse
import json
import random
import statistics as st
from collections import defaultdict
from pathlib import Path

import pandas as pd

from simulation.ssr_benchmark import benchmark

FEATURES = ("age", "gender", "income_tier", "region", "ethnicity",
            "personal_care_category", "price_tier", "concept_source")
SOURCE = "https://arxiv.org/html/2510.08338v3#A4"


def parse(request):
    design = request["design"]
    for key in ("human_collection_and_use_permitted", "independent_units_attested",
                "frozen_features_attested", "same_construct_and_stimulus_per_concept"):
        if design.get(key) is not True:
            raise ValueError(f"Missing design attestation: {key}")
    for key in ("construct", "population", "provenance"):
        if not isinstance(design.get(key), str) or not design[key].strip():
            raise ValueError(f"Missing metadata: {key}")
    rows = request["rows"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Supply a nonempty list of permissioned human observations")
    concepts = defaultdict(list)
    units = set()
    for row in rows:
        unit, concept, rating = row["unit_id"], row["concept_id"], row["rating"]
        if not isinstance(unit, str) or not unit.strip() or unit in units:
            raise ValueError("Use globally unique, independent respondent IDs")
        if not isinstance(concept, str) or not concept.strip():
            raise ValueError("Supply a nonempty concept ID")
        if type(rating) is not int or not 1 <= rating <= 5:
            raise ValueError("Use observed integer ratings from 1 to 5")
        feature_values = row["features"]
        if set(feature_values) != set(FEATURES):
            raise ValueError("Use exactly the eight Appendix D features")
        if any(
            value is not None and type(value) not in (str, int)
            for value in feature_values.values()
        ):
            raise ValueError("Provide frozen categorical feature codes, integers, or null")
        if any(value == "Null" for value in feature_values.values()):
            raise ValueError("The Null category is reserved for missing values")
        units.add(unit)
        concepts[concept].append(row)
    if len(concepts) < 5 or any(len(rows) < 4 for rows in concepts.values()):
        raise ValueError("Need at least five concepts with at least four respondents each")
    return {key: sorted(value, key=lambda row: row["unit_id"])
            for key, value in sorted(concepts.items())}


def feature_frame(rows, training_levels=None):
    data = {key: ["Null" if row["features"][key] is None else str(row["features"][key])
                  for row in rows] for key in FEATURES}
    # Holdout values never determine the training categories. Novel values at
    # prediction time become missing codes in LightGBM's categorical handling.
    if training_levels is None:
        training_levels = {key: sorted(set(values) | {"Null"}) for key, values in data.items()}
    frame = pd.DataFrame({key: pd.Categorical(values, categories=training_levels[key])
                          for key, values in data.items()})
    return frame, training_levels


def run(request):
    seed, repetitions = request["seed"], request.get("iterations", 300)
    draws = request.get("split_half_draws", 1)
    if type(seed) is not int or type(repetitions) is not int or not 1 <= repetitions <= 300:
        raise ValueError("Declare an integer seed and 1–300 concept splits")
    if type(draws) is not int or not 1 <= draws <= 1000:
        raise ValueError("Declare 1–1000 split-half draws per concept split")
    concepts = parse(request)
    try:
        from lightgbm import LGBMClassifier, __version__
    except ImportError as exc:
        raise ValueError("Install the optional appendix-d extra to run this benchmark") from exc

    rng = random.Random(seed)
    concept_ids = list(concepts)
    results = []
    for _ in range(repetitions):
        train_ids = set(rng.sample(concept_ids, len(concepts) // 2))
        train = [row for cid in concept_ids if cid in train_ids for row in concepts[cid]]
        test = [row for cid in concept_ids if cid not in train_ids for row in concepts[cid]]
        labels = [row["rating"] for row in train]
        if set(labels) != {1, 2, 3, 4, 5}:
            raise ValueError("A training split does not contain all five response classes")
        data, levels = feature_frame(train)
        features, _ = feature_frame(test, levels)
        model = LGBMClassifier(verbosity=-1, n_jobs=1)
        model.fit(data, labels)
        predicted = defaultdict(list)
        for row, rating in zip(test, model.predict(features), strict=True):
            predicted[row["concept_id"]].append({
                "unit_id": "prediction:" + row["unit_id"],
                "rating_probabilities": [int(rating == value) for value in range(1, 6)],
            })
        # IDs are namespaced on both sides. Cohort pairing here is a comparator
        # on held-out profiles, not a declaration of independent model samples.
        scores = benchmark({
            "design": {
                **request["design"], "holdout_isolated": True, "anchors_and_model_frozen": True,
                "anchor_version": "NOT_APPLICABLE", "model_version": f"LightGBM {__version__}",
            },
            "concepts": [
                {"concept_id": cid,
                 "human": [{"unit_id": "human:" + row["unit_id"], "rating": row["rating"]}
                           for row in concepts[cid]],
                 "synthetic": predicted[cid]}
                for cid in concept_ids if cid not in train_ids
            ],
            "cohort_design": "PER_CONCEPT_HALF", "seed": rng.getrandbits(64), "draws": draws,
        })
        results.append({
            "train_concepts": sorted(train_ids),
            "test_concepts": sorted(predicted),
            "ks_similarity": scores["mean_ks_similarity"],
            "split_half_attainment": scores["split_half_attainment"],
        })
    attainment = [row["split_half_attainment"] for row in results
                  if row["split_half_attainment"] is not None]
    return {
        "method": "MAIER_V3_APPENDIX_D_PROCEDURE_ADAPTATION",
        "source": SOURCE, "lightgbm_version": __version__, "seed": seed,
        "iterations": repetitions, "split_half_draws": draws, "splits": results,
        "mean_ks_similarity": st.mean(row["ks_similarity"] for row in results),
        "mean_split_half_attainment": st.mean(attainment) if attainment else None,
        "undefined_attainment_splits": repetitions - len(attainment), "grade_promotion": False,
        "scope": "Categorical feature coding, seeded split order and cohort evaluator are explicit "
                 "adaptations. Original data, feature encodings and random draws are not bundled.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    value = run(json.loads(args.input.read_text(encoding="utf-8")))
    with args.output.open("x", encoding="utf-8") as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
