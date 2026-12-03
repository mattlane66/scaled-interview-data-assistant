# Cross-concept SSR benchmark

Run from the repository root:

```bash
python -m simulation.ssr_benchmark request.json output.json
```

This extends the paper-conformant transform already implemented in simulation/ssr.py; it does not replace the per-run held-out validation in simulation/evaluation.py. Source: Maier et al., [SSR v3, Appendix A.3](https://arxiv.org/abs/2510.08338v3). The benchmark is a declared adaptation of the matched split-half and cross-concept evaluation: disjoint equal-sized human cohorts and a matched generated cohort per concept; generated responses use expected PMF ratings. It is not a replication of the exact study protocol or proprietary surveys.

Input: design metadata (construct, anchor_version, model_version, population, provenance) and true attestations human_collection_and_use_permitted, holdout_isolated, anchors_and_model_frozen, independent_units_attested, same_construct_and_stimulus_per_concept. Set split_size, draws and seed before viewing held-out results. Each concept has concept_id, human [{unit_id,rating:1..5}] and synthetic [{unit_id,rating_probabilities:[five probabilities]}]. Use globally unique sampling-unit IDs, disjoint cohorts and at least three concepts. Do not assign new IDs to conceal repeated profiles. Repeated-person or clustered concepts require a different design. Results include KS similarity, TVD, cosine, Pearson across concept means, both mean split correlations, their ratio when defined, and invalid draw counts. Never interpret stated response similarity as actual behavior, individual prediction, or independent grade promotion.

For head-to-head evaluation, run the same frozen held-out concepts, same cohorts and seed with direct numeric, free-text then numeric, and SSR measurements; record prompts, model IDs, hashes, anchor sensitivity and costs. Do not select prompts or anchors on final evaluation concepts. Remaining: original study inputs and exact replication, paired uncertainty for method contrasts, cross-concept predictive benchmark with separate training/test concepts and nested respondent splits, and empirical decision utility. See planning repository PR #195 for the full program.

## Matched method comparison and held-out concepts

Run `python -m simulation.ssr_comparison request.json output.json`. Set operation compare_elicitation, matched_methods_attested true, comparison_seed and comparison_draws, and methods DIRECT, FOLLOWUP, SSR using the existing benchmark requests. Match exact human ratings, generated profile IDs, stimuli, construct, cohort size and resampling seed. Convert numeric ratings to one-hot PMFs. The output compares per-concept KS/TVD with paired concept-bootstrap intervals; independent concept sampling is a separate assumption.

For operation cross_concept_prediction supply separate train/test rows with unique unit_id, concept_id, rating and numeric features; declare feature names and a positive fixed ridge alpha, and attest holdout isolation, real labels, frozen features and independent units. Train-only scaling and a training-mean comparator are built in. This is a bounded ridge adaptation of the paper's cross-concept benchmark, not its LightGBM architecture or exact nested resampling. Use a predeclared design and external evaluation before claiming transfer.

## Source-style per-concept cohort sizes

[Maier et al. v3, Appendix A.3, equations 3–6](https://arxiv.org/html/2510.08338v3) use half the human respondents in each concept, with a matching synthetic cohort, and average the correlations over 2,000 resamples before dividing. The original implementation accepted one fixed split size for every concept. Set `cohort_design: "PER_CONCEPT_HALF"` and omit `split_size` to use floor(N_s/2) for each concept. An odd-sized human cohort randomly omits one respondent per draw (explicit implementation choice, not documented source detail). Every concept must have enough synthetic profiles. Specify `draws: 2000` for the paper's main resampling count. The default `FIXED_SIZE` remains backwards compatible. Matched comparisons require the same cohort design and resampling configuration.

This follows the source sizing and metric formulas, not the original empirical experiment. Original participant data, stimuli, paired model outputs and exact LightGBM Appendix D replay are still missing. The added arithmetic oracles check non-overlapping PMFs, negative attainment, undefined correlation draws and uneven cohort sizes. Do not equate synthetic distribution or correlation fidelity with purchase behavior.

## Appendix D LightGBM comparator

Install the optional `appendix-d` extra for LightGBM 4.6.0. Execute
`python -m simulation.maier_lightgbm input.json output.json` or use operation
`maier_lightgbm` in the local Lead User bridge. The original comparator fits on
28 of 57 concepts and tests the other 29, repeating the split 300 times. The
runner accepts other concept counts for control cases and records each split.

Each input row has an independent `unit_id`, `concept_id`, integer `rating`
from 1 to 5 and the eight categorical `features` declared in `maier_lightgbm.py`.
Use JSON null for missing features. Use `seed` and record the required
collection, coding, population and provenance fields in `design`.
Optional `iterations` and `split_half_draws` control the two resampling loops.
Holdout concepts determine neither training rows nor category levels.
Raw records stay local. The result contains concept-level split IDs and aggregate
ordinal diagnostics. Review those IDs before sharing.

The original survey ratings, stimuli, feature encodings and random draws remain
unavailable here. This reproduces an executable procedure with declared
adaptations. Control-case execution establishes software behavior. Independent
validation and the original authors' numerical results require their data.

[Maier et al., v3, Appendix D](https://arxiv.org/html/2510.08338v3#A4)
