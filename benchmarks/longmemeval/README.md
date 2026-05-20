# LongMemEval Adapter

Run a Sandbox Universe lane against the external LongMemEval benchmark.

## Why

Sandbox Universe is a benchmark we built. LongMemEval (Wu et al., 2024) is an external one. Running an Ingrain (or any) lane against both is the simplest way to address the obvious external-validity question.

The adapter wraps each LongMemEval question as a `SandboxUniverse`-shaped object so the lane sees the same interface it sees on Sandbox Universe.

## Status

**Scaffolding.** The loader, scoring interface, runner, and CLI are complete. The LongMemEval dataset itself is not vendored — it's large and licensed separately. You bring it; this adapter runs it.

End-to-end runs against a real lane (e.g., `ingrain-sidecar`) work as soon as both packages are installed in the same env. Until then this directory has no scoreboard.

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
- `reports/longmemeval/<run>/results.jsonl` — per-question scores
- `reports/longmemeval/<run>/summary.json` — overall + per-type means

## Scoring modes

- `exact` (default) — deterministic substring + Jaccard fallback. No API key, reproducible. Use this for cross-validation against Sandbox Universe.
- `llm` — pluggable LLM judge. Not wired through the CLI yet; use the Python API and pass a `judge` callable. The judge MUST be deterministic at temperature=0; pin model + decoding params.

LongMemEval's published methodology uses an LLM judge for most question types. `exact` is a strict floor; expect it to score lower than the LLM-judged number.

## What this is NOT

- A reimplementation of LongMemEval's scorer. We mirror the schema and provide an exact-match floor; the LLM-judge mode is for users who want to match the published methodology.
- A replacement for Sandbox Universe. The two benchmarks test different things — LongMemEval is needle-in-haystack-shaped; Sandbox Universe is judgment-over-conflicts-shaped. Run both.

## What still needs work before this is publishable

1. **No actual data run yet.** The harness is testable with fixtures; cross-validation numbers require running against a real lane.
2. **LLM judge mode is API-only.** Wire it through CLI once we pick a default provider.
3. **No published baselines.** LongMemEval's paper has baselines; we'd want to report Ingrain alongside them.
4. **Tests use a synthetic fixture.** Real schema drift would not be caught.

These are tracked in the parent repo's task list under #20.
