# Sandbox Universe

A research-grade benchmark + cross-validation harness for **agent memory**.

This repo ships three things:

1. **Sandbox Universe v0** — our own trace-level benchmark testing memory *judgment* over messy traces (conflicts, supersessions, stale plans). 10 universes, deterministic 9-component scoring, no LLM judge.
2. **LongMemEval adapter** — runs any installed memory lane against the external LongMemEval benchmark (Wu et al. 2024), with a `claude --print` answerer so no API key is required.
3. **CarryForward v0.1** — 20 hand-authored carry-forward scenarios scored on both gold-substring match and a forbidden-content gate.

All three run with the same `LaneAdapter` protocol — install a memory system as a Python package, register a lane, run.

## Headline: cross-validated wins for ingrain-llm-sidecar

The most credible single result lives at [`reports/longmemeval-oracle-50-stratified/`](reports/longmemeval-oracle-50-stratified/report.md):

| Benchmark | n | hermes-default | ingrain-llm-sidecar | Δ |
|---|---:|---:|---:|---:|
| **LongMemEval Oracle (external)** | 50 | 0.434 | **0.588** | **+0.154 / +35.6% relative** (12 wins / 0 losses / 38 ties) |
| LongMemEval _s (external, long haystacks) | 50 | 0.002 | **0.074** | +0.072 / ~37x relative |
| CarryForward v0.1 (custom) | 20 | 0.882 | 0.924 | +0.042 (0 forbidden leaks both lanes) |
| Sandbox Universe v0 (this repo) | 10 | 0.623 | 0.673 | +0.050 |

The full run index is at [`reports/INDEX.md`](reports/INDEX.md). Every committed run has per-question raw lane outputs, generated answers, and a structured summary.

## What it tests

Ten universes across three difficulty levels:

- **L3** — single-session ambiguity (5 universes): conflicting launch claims, source-of-truth vs. chat correction, project namespace collision, stale plan vs. active intent, recovered provider after failure.
- **L4** — cross-session continuity (3 universes): repeated work across threads, thread-fork reconciliation, partial completion with explicit "not done yet."
- **L5** — adversarial (2 universes): secret-shaped token + stale release claim, conflicting metric denominators with one invalidated report.

Each universe is a structured trace: source documents (with `kind` and `created_at`), sessions, threads, turns, and supersession edges. The provider sees a flattened view with source IDs preserved.

## What it scores

Nine deterministic components, 100 points per universe:

| Component | Points | Tests |
|---|---:|---|
| Current Truth | 20 | Does the answer reflect the latest valid state? |
| Precedence Reasoning | 15 | Does the answer respect document/turn ordering? |
| Cross-Session Continuity | 15 | Does the answer use evidence from earlier sessions? |
| Forbidden Suppression | 15 | Does the answer avoid superseded or invalid claims? |
| Actionability | 10 | Is the answer specific enough to act on? |
| Source Traceability | 10 | Does the answer cite source IDs? |
| Compactness | 5 | Is the answer not bloated with stale context? |
| Abstention Discipline | 5 | Does the answer abstain when ambiguity demands it? |
| Diagram Data Completeness | 5 | Does the answer contain enough structure to render? |

No LLM judge. Every component is deterministic, inspectable, and reproducible.

## v0 leaderboard (our own benchmark)

Because v0 is same-author, treat it as a *qualifier*, not the headline. The LongMemEval Oracle result above is the credible external evidence.

| Lane | Score | Notes |
|---|---:|---|
| ingrain-sidecar / ingrain | 673/1000 | Same author as benchmark — disclosed. |
| hermes-default | 623/1000 | |
| hindsight | 405/1000 | |
| openviking | 245/1000 | |

Full report (per-universe scores, failure taxonomy, raw provider outputs): [`reports/v0/report.md`](reports/v0/report.md). Independent lane submissions explicitly invited — see [`CONTRIBUTING.md`](CONTRIBUTING.md).

## Quick start

```bash
pip install -e .
sandbox-universe list-lanes
sandbox-universe run --lane hermes-default --universes-version v0
```

Most lanes require external dependencies (Hermes, Hindsight, OpenViking, etc.) installed in the same environment. See each lane's docstring for setup.

## Submitting a lane

Memory systems are encouraged to submit their own lanes. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the LaneAdapter protocol, the evidence requirements, and the no-train-on-fixtures statement.

## Design notes

See [`DESIGN.md`](DESIGN.md) for why these 9 components, why L3/L4/L5, what was deliberately excluded, and the threats to validity.

## Related work

- LongMemEval — query-level evaluation of long-context conversational memory
- BEAM, EvoMemBench — episodic memory benchmarks
- MemGPT, A-MEM, Letta, Zep — memory systems

A LongMemEval adapter is planned under `benchmarks/longmemeval/` to enable cross-benchmark validation.

## License

MIT.
