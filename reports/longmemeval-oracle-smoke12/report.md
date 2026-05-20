# LongMemEval Oracle Smoke (n=12, stratified) — 2026-05-20

External-benchmark cross-validation of two lanes (`hermes-default` and `ingrain-sidecar`) against the LongMemEval Oracle subset. This is the first time either lane has been scored on a benchmark Ingrain's author did not author.

## Method

- **Dataset**: LongMemEval Oracle (Wu et al., 2024), 500 questions across 6 types. Downloaded from https://huggingface.co/datasets/xiaowu0162/longmemeval (`longmemeval_oracle`, 15MB).
- **Selection**: 12 questions, stratified 2-per-type across all 6 question types. Selection deterministic (first 2 question IDs per type after sorting by type). IDs listed in `selection.txt`.
- **Lanes**: `hermes-default` (Hermes built-in memory_tool) and `ingrain-sidecar` (Hermes default + Ingrain CLI compile/hydrate).
- **Answerer**: Claude Code (Sonnet) via `claude --print`. Each lane's compiled context + the question are passed to the answerer; the answer is scored.
- **Scorer**: `exact` mode (substring match falls back to Jaccard word overlap). LongMemEval's published methodology uses an LLM judge; substring is a strict floor.
- **Auth**: No API keys used. Free via existing Claude Code subscription.

## Results

| Lane | Mean score | Wall time |
|---|---:|---:|
| hermes-default | **0.316** | 56s |
| ingrain-sidecar | **0.000** | ~6 min |

### Per question type

| Question type | n | hermes-default | ingrain-sidecar |
|---|---:|---:|---:|
| single-session-user | 2 | 1.000 | 0.000 |
| single-session-assistant | 2 | 0.731 | 0.000 |
| temporal-reasoning | 2 | 0.125 | 0.000 |
| single-session-preference | 2 | 0.039 | 0.000 |
| multi-session | 2 | 0.000 | 0.000 |
| knowledge-update | 2 | 0.000 | 0.000 |

## What this exposes

Ingrain catastrophically underperforms on out-of-distribution (conversational) data.

Inspecting `ingrain-sidecar/raw/6a1eabeb.txt` shows why. Ingrain's compiler classifies nearly every assistant turn as a "correction":

> Corrections:
> - "to listen to your body and adjust your training plan as needed..."
> - "the key is to find a balance between pushing yourself..."
> - "preparation is key, but also be flexible..."

These are generic assistant advice — not corrections. The `CORRECTION_PATTERNS` in `aeonik_ingrain/compiler/rules.py` ("do not", "always", "the key is", etc.) match common conversational phrasing. Ingrain dumps 12 of these into context. The answerer correctly says "I don't know" because none of them is the answer to "what's the user's favorite tea brand" or similar.

**This is the failure mode the same-author Sandbox Universe benchmark hid.** Sandbox Universe traces are short, deliberately structured around explicit corrections ("Do not say X. Say Y."), which Ingrain catches perfectly. LongMemEval Oracle is real-shaped conversation. Ingrain's rules don't match the data distribution.

## What this falsifies

The earlier Sandbox Universe v0 framing — "Ingrain sidecar 673/1000 ≈ Hermes default 623/1000, with Ingrain having a +12 forbidden_suppression advantage" — is now load-bearing on a benchmark Ingrain was tuned for. On LongMemEval Oracle, the same Ingrain configuration scores 0/12, while Hermes default scores 4/12. The +12 was a feature of the test, not the system.

The Sandbox Universe forbidden_suppression win is REAL but is essentially a property of "Ingrain promotes very little, so leaks little." On LongMemEval where you NEED to recall specific content (not avoid specific content), that filtering destroys signal.

## What this implies for v1

1. **The compiler's promotion bias is wrong for conversational data.** The CORRECTION_PATTERNS need to be much more conservative — only fire on explicit, terse imperatives ("Do not X." "Never X." "Remember: X."), not on common rhetorical phrasing.
2. **Sandbox Universe v0 is not a sufficient evidence base.** Need external benchmarks. This run is the first external evidence and it changes the story.
3. **Same-author benchmarks have a structural blind spot.** v0 was carefully designed but the universes were inadvertently shaped to favor Ingrain's existing biases. LongMemEval has no such bias.
4. **Don't ship Ingrain as a general memory layer.** Ship it as a layer for traces with explicit human corrections. That's narrower but defensible.

## Raw evidence

- `hermes-default/answers/<question_id>.txt` — per-question answers
- `hermes-default/results.jsonl` — per-question scores
- `hermes-default/summary.json` — aggregate
- `ingrain-sidecar/raw/<question_id>.txt` — what the lane fed to the answerer
- `ingrain-sidecar/answers/<question_id>.txt` — generated answers
- `ingrain-sidecar/summary.json`

## Reproduction

```bash
# Get the dataset (15MB)
mkdir -p /tmp/lme-data
curl -sSL -o /tmp/lme-data/longmemeval_oracle \
    https://huggingface.co/datasets/xiaowu0162/longmemeval/resolve/main/longmemeval_oracle

# Install both packages
pip install -e ./sandbox-universe -e ./ingrain

# Hermes default
PYTHONPATH=sandbox-universe/src python -m benchmarks.longmemeval \
    --data /tmp/lme-data/longmemeval_oracle \
    --lane hermes-default \
    --answerer claude-code \
    --limit 50 \
    --output reports/longmemeval-oracle-smoke12/hermes-default

# Ingrain sidecar
PYTHONPATH=sandbox-universe/src python -m benchmarks.longmemeval \
    --data /tmp/lme-data/longmemeval_oracle \
    --lane ingrain-sidecar \
    --answerer claude-code \
    --limit 50 \
    --output reports/longmemeval-oracle-smoke12/ingrain-sidecar
```

(The selection above pulls the first 50 questions; for an exact-match stratified rerun, filter by the IDs in `selection.txt`.)

## Caveats

- n=12 is small. Per-type n=2. Treat the numbers as directional, the failure-mode evidence as definitive.
- `exact` scorer underestimates relative to the LLM judge LongMemEval's paper uses. Both lanes scored against the same scorer, so the comparison is internally consistent.
- Same answerer (Claude Code Sonnet) for both lanes. The lane difference is the only varying input.
- This run included `temporal-reasoning` answers shaped like `"7 days. 8 days (including the last day)..."` which are hard for exact-match even when the model says "7". This caps Hermes default's score artificially.
