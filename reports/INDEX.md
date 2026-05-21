# Reports Index

Every committed benchmark run lives under this directory. One row per run, one canonical artifact set per row (`summary.json`, `results.jsonl`, `raw/`, `answers/`).

Git history preserves all versions of a run dir even when overwritten — to recover an older version, `git log -- reports/<dir>/<lane>/`.

## LongMemEval Oracle (external, Wu et al. 2024)

| Run dir | Lane | n | Mean | Date | Notes |
|---|---|---:|---:|---|---|
| `longmemeval-oracle-smoke12/hermes-default` | hermes-default | 12 | 0.361 | 2026-05-20 | Baseline (control). 2 per type stratified. |
| `longmemeval-oracle-smoke12/ingrain-sidecar` | regex compiler | 12 | 0.000 | 2026-05-20 | The catastrophic failure that drove the LLM-consolidator shift. |
| `longmemeval-oracle-smoke12/ingrain-llm-sidecar` | LLM v2 broadened prompt | 12 | 0.278 | 2026-05-20 | After regex→LLM shift, before sidecar bug fix. |
| `longmemeval-oracle-smoke12/ingrain-llm-sidecar-fixed` | LLM v2 + sidecar fix | 12 | 0.547 | 2026-05-20 | +18.6 absolute / +52% relative vs hermes-default. |
| **`longmemeval-oracle-50-stratified/hermes-default`** | hermes-default | 50 | 0.434 | 2026-05-20 | Bigger sample baseline. |
| **`longmemeval-oracle-50-stratified/ingrain-llm-sidecar`** | LLM v2 + sidecar fix | 50 | **0.588** | 2026-05-20 | +0.154 / +35.6% relative. 12 wins / 0 losses / 38 ties. |

## LongMemEval _s (external, long haystacks ~510KB/q)

The stress test for default memory's 12k char cap. Same 50 stratified question IDs as the Oracle 50-Q run, but reading from the `longmemeval_s` subset where each haystack has ~50x more content.

| Run dir | Lane | n | Mean | Date | Notes |
|---|---|---:|---:|---|---|
| `longmemeval-s-50-stratified/hermes-default` | hermes-default | 50 | 0.002 | 2026-05-20 | Collapse — 12k char cap drops 95%+ of haystack content. |
| **`longmemeval-s-50-stratified/ingrain-llm-sidecar`** | LLM v2 + sidecar fix | 50 | **0.074** | 2026-05-20 | +0.072 absolute / ~37x relative. Both low; Ingrain holds limited but real signal where Hermes is at noise floor. |

## CarryForward v0.1 (custom, hand-authored carry-forward test)

| Run dir | Lane | n | Mean | Forbidden leaks | Notes |
|---|---|---:|---:|---:|---|
| `carryforward-v0.1/hermes-default` | hermes-default | 20 | 0.882 | 0/20 | Baseline. |
| `carryforward-v0.1/ingrain-llm-sidecar` | LLM v2, before sidecar fix | 20 | 0.812 | 0/20 | Lost to default due to sidecar bug (Hermes content not in output). |
| `carryforward-v0.1/ingrain-llm-sidecar-fixed` | LLM v2 + sidecar fix | 20 | 0.924 | 0/20 | **Strictly ≥ default on all 20 scenarios. +0.88 on cf_process_no_friday_deploys.** |

## Sandbox Universe v0 (our own benchmark, 10 universes)

| Run dir | Lane | Score | Notes |
|---|---|---:|---|
| `v0/raw/hermes-default/*` | hermes-default | 623/1000 | Baseline. |
| `v0/raw/ingrain-sidecar/*` | regex compiler | 673/1000 | The original "Ingrain wins" claim — turned out to be load-bearing on this benchmark only. |
| `v0/raw/ingrain/*` | regex provider | 673/1000 | Same as sidecar on this benchmark. |
| `v0/raw/hindsight/*` | Hindsight local | 405/1000 | |
| `v0/raw/openviking/*` | OpenViking | 245/1000 | |

Analyses:
- `v0/analysis/sidecar-isolation.md` — 95% bootstrap CI on the sidecar vs default delta; honest negative result at n=10.
- `v0/analysis/failure-walkthrough-repeated-work.md` — close reading of why hermes-default scored 100/100 on one universe (a scorer bug).

## Headline arc (where Ingrain stands today)

1. **Sandbox Universe v0** (our benchmark, 10 universes): Ingrain +5 vs default. Underpowered at n=10.
2. **LongMemEval Oracle smoke** (external, n=12): regex Ingrain catastrophic (0/12); LLM consolidator + sidecar fix → +18.6 / +52% relative over default.
3. **LongMemEval Oracle stratified** (external, n=50): Ingrain wins +0.154 / +35.6% relative. 12 wins, 0 losses, 38 ties. Knowledge-update +0.604, multi-session +0.158, single-session-user +0.125.
4. **LongMemEval _s stratified** (external, n=50, long haystacks): **Ingrain wins +0.072 absolute / ~37x relative.** Hermes default collapses to 0.002 (noise floor); Ingrain holds 0.074 where its consolidator can compress 500KB+ haystacks. Single-session-user 0.000 -> 0.250, multi-session 0.006 -> 0.106.
5. **CarryForward v0.1** (custom, n=20): Ingrain strictly ≥ default on every scenario; +0.88 on one; 0 forbidden leaks both sides.

## How to read a run dir

Every run produces:

- `summary.json` — overall mean, per-type breakdown, probe info
- `results.jsonl` — one line per question/scenario: question_id, score, prediction, expected, reason
- `raw/<id>.txt` — the lane's compiled context that fed the answerer
- `answers/<id>.txt` — the generated answer that was scored

Comparing two runs:
```bash
python -m benchmarks.longmemeval.compare reports/<run>/A reports/<run>/B
```

Generating the markdown report:
```bash
python -m benchmarks.longmemeval.make_report \
    --baseline reports/<run>/hermes-default \
    --treatment reports/<run>/ingrain-llm-sidecar \
    --output reports/<run>/report.md
```
