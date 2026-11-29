# Lead User Research companion bridge

Run from an installed, pinned SIDA checkout:

```bash
python -m simulation.lead_user_bridge request.json output.json
```

This is a local allowlisted JSON adapter, not a new independent implementation. It reuses the existing transcript research router, checkpoint validator, mechanism-map draft/inventory/reviewed compiler, counterfactual brief and ordinal benchmark/comparison functions. The LUR orchestrator must bind exact inputs and source references to an approval receipt. Never transfer raw checkpoints to an external provider via this adapter. Checkpoints may contain sensitive evidence and must stay in the authorized local workspace. Outputs are working analysis, not new human evidence or promotion of a mechanism.

Request fields: operation, input, and optional checkpoint_json (exact original checkpoint text, not an altered object). For checkpoint_summary the input is unused. For mechanism calls use the existing scope/study contracts. Compile requires the existing mechanism review gate; the upstream human attestation is not independently authenticated by code. The returned envelope always denies grade promotion and preserves human decision authority.

Operations: interview_route, checkpoint_summary, draft_mechanism, inspect_mechanism, compile_mechanism, counterfactual_brief, ssr_benchmark, compare_elicitation, cross_concept_prediction. The normal transcript-to-checkpoint coding and pipeline remain owned by SIDA; do not manufacture a checkpoint from LUR summary prose.
