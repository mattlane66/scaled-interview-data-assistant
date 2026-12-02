"""Local Lead User Research bridge into existing interview and mechanism operations.

No model calls, no source transfer, no promotion of an interview interpretation.
All checkpoint operations retain the existing SIDA validators and review gates.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from plugin_runtime.operations import (
    checkpoint_summary,
    compile_reviewed_mechanism_study,
    draft_mechanism_study,
    inspect_mechanism_study,
    propose_transcript_research_route,
    reviewed_counterfactual_brief,
    run_study_pipeline,
)
from scripts.checkpoint_validation import validate_checkpoint_document
from simulation.core import ensure_run_matches, inspect_scenario, sha256_text
from simulation.maier_lightgbm import run as maier_lightgbm
from simulation.ssr import measure
from simulation.ssr_benchmark import benchmark
from simulation.ssr_comparison import compare_elicitation, cross_concept_prediction


def run(request):
    operation = request["operation"]
    if operation == "ssr_benchmark":
        return benchmark(request["input"])
    if operation == "compare_elicitation":
        return compare_elicitation(request["input"])
    if operation == "cross_concept_prediction":
        return cross_concept_prediction(request["input"])
    if operation == "maier_lightgbm":
        return maier_lightgbm(request["input"])
    if operation == "interview_pipeline":
        options = request["input"]
        include = options.get("include_checkpoint", False)
        if type(include) is not bool:
            raise ValueError("include_checkpoint must be boolean")
        return run_study_pipeline(options["bundle"], clusters=options.get("clusters", "none"),
                                  include_checkpoint=include)
    checkpoint = request.get("checkpoint_json", "")
    if operation == "interview_route":
        return propose_transcript_research_route(request["input"], checkpoint)
    if not isinstance(checkpoint, str) or not checkpoint:
        raise ValueError("An exact locally authorized SIDA checkpoint is required")
    if operation == "ssr_measure":
        options = request.get("input")
        if not isinstance(options, dict) or any(
            not isinstance(options.get(key), dict) for key in ("scenario", "run", "vectors")
        ):
            raise ValueError("SSR input requires scenario, run, and vectors JSON objects")
        digest = sha256_text(checkpoint)
        scenario = options["scenario"]
        inspect_scenario(validate_checkpoint_document(json.loads(checkpoint)), digest, scenario)
        ensure_run_matches(options["run"], scenario, digest)
        return measure(options["run"], options["vectors"])
    if operation == "checkpoint_summary":
        return checkpoint_summary(checkpoint)
    if operation == "draft_mechanism":
        return draft_mechanism_study(checkpoint, request["input"])
    if operation == "inspect_mechanism":
        return inspect_mechanism_study(checkpoint, request["input"])
    if operation == "compile_mechanism":
        return compile_reviewed_mechanism_study(checkpoint, request["input"])
    if operation == "counterfactual_brief":
        return reviewed_counterfactual_brief(checkpoint, request["input"])
    raise ValueError("Unsupported companion operation")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    request = json.loads(args.input.read_text(encoding="utf-8"))
    value = run(request)
    with args.output.open("x", encoding="utf-8") as out:
        json.dump({"operation": request["operation"], "result": value,
                   "grade_promotion": False, "decision_authority": "HUMAN"},
                  out, indent=2, allow_nan=False)
        out.write("\n")


if __name__ == "__main__":
    main()
