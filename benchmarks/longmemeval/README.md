# LongMemEval Adapter

Run a Sandbox Universe lane against the external LongMemEval benchmark.

## Why

Sandbox Universe is a benchmark we built. LongMemEval (Wu et al., 2024) is an external one. Running an Ingrain (or any) lane against both is the simplest way to address the obvious external-validity question.

The adapter wraps each LongMemEval question as a `SandboxUniverse`-shaped object so the lane sees the same interface it sees on Sandbox Universe.

## Status

The loader, scorer, runner, report generator, and CLI are complete. The LongMemEval dataset itself is not vendored — it is large and licensed separately — so users bring their own JSONL export from the upstream release.

End-to-end committed runs exist under:

- `reports/longmemeval-oracle-smoke12/`
- `reports/longmemeval-oracle-50-stratified/`
- `reports/longmemeval-s-50-stratified/`

The 50-question Oracle run is the current headline external-benchmark result. See `reports/INDEX.md` for the canonical run listing.

## Get the dataset

LongMemEval is published by the original authors. Their canonical release is at:

> https://github.com/xiaowu0162/LongMemEval

Download the JSONL release per their README. The adapter expects either a single JSONL file or a directory of `*.jsonl` files. The schema mirrors theirs; see `loader.py` for the exact field names we read.

## Run

```bash
pip install -e ../..                  # install sandbox-universe
pip install -e <your-lane-package>    # install the lane you want to evaluate

python -m benchmarks.longmemeval \
    --data /path/to/longmemeval.jsonl \
    --lane ingrain-sidecar \
    --mode exact \
    --output reports/longmemeval/2026-05-20/
```

This writes:

- `reports/longmemeval/<run>/raw/<question_id>.txt` — raw lane outputs
- `reports/longmemeval/<run>/answers/<question_id>.txt` — generated answers
- `reports/longmemeval/<run>/results.jsonl` — per-question scores
- `reports/longmemeval/<run>/summary.json` — overall + per-type means

## Scoring modes

- `exact` (default) — deterministic substring + Jaccard fallback. No API key, reproducible. Use this for cross-validation against Sandbox Universe.
- `llm` — pluggable LLM judge. Not wired through the CLI yet; use the Python API and pass a `judge` callable. The judge MUST be deterministic at temperature=0; pin model + decoding params.

LongMemEval's published methodology uses an LLM judge for most question types. `exact` is a strict floor; expect it to score lower than the LLM-judged number.

## What this is NOT

- A reimplementation of LongMemEval's scorer. We mirror the schema and provide an exact-match floor; the LLM-judge mode is for users who want to match the published methodology.
- A replacement for Sandbox Universe. The two benchmarks test different things — LongMemEval is needle-in-haystack-shaped; Sandbox Universe is judgment-over-conflicts-shaped. Run both.

## Validation

Committed LongMemEval runs can be checked without the dataset:

```bash
sandbox-universe validate-run reports/longmemeval-oracle-50-stratified/hermes-default
make verify-reports
```

The verifier recomputes `summary.json` from `results.jsonl`, checks per-type means, and ensures `raw/` plus `answers/` evidence exists for every question.

## Open limitations

1. **LLM judge mode is API-only.** The CLI intentionally exposes the deterministic `exact` mode. To reproduce LongMemEval's published LLM-judge methodology, call the Python API with a pinned judge implementation.
2. **Dataset schema drift is fixture-tested, not vendored.** Unit tests cover a synthetic mini JSONL. Real upstream schema changes still need an explicit smoke run against the downloaded dataset.
3. **Published paper baselines are not re-run here.** The committed reports compare lanes available in this harness, not every LongMemEval baseline from the paper.
