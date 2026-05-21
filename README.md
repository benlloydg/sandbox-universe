# Sandbox Universe

A trace-level benchmark for **agent memory** under conflicting sources, stale plans, and multi-session ambiguity.

Most agent-memory benchmarks test retrieval: given a long history, can the system pull out a known fact? Sandbox Universe tests **judgment**: given a messy trace with corrections, supersessions, partial completions, and an active source-of-truth, does the system answer the question without leaking stale or invalid learned experience?

The v0 score ceiling is intentionally low. A `60-70/100` on Level 3 is strong. A perfect score should trigger benchmark hardening before it becomes a headline.

## Status

- v0 implementation, frozen. Fixtures, scorer, and reports under `reports/v0/` are immutable.
- One reference lane: `hermes-default`. Reference adapters for `hindsight` and `openviking` ship in `src/sandbox_universe/lanes/`.
- External lanes register via Python entry points (`sandbox_universe.lanes`). The Ingrain memory layer registers `ingrain` and `ingrain-sidecar` lanes this way.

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

## v0 leaderboard

See [`reports/v0/report.md`](reports/v0/report.md) for the full report with per-universe scores, failure taxonomy, and raw provider outputs.

Quick summary:

| Lane | Score | Status | Notes |
|---|---:|---|---|
| ingrain-sidecar | 673/1000 | strong | (Same author as benchmark — disclosed.) |
| ingrain | 673/1000 | strong | (Same author as benchmark — disclosed.) |
| hermes-default | 623/1000 | strong | |
| hindsight | 405/1000 | partial | |
| openviking | 245/1000 | weak | |

**Conflict-of-interest disclosure:** Ingrain is authored by the same person who designed Sandbox Universe. Fixtures were finalized before Ingrain was tuned against them, but readers should weight the Ingrain scores accordingly. Independent submissions are explicitly invited (see `CONTRIBUTING.md`).

## Cross-validation: LongMemEval Oracle (external)

Because Sandbox Universe v0 is same-author, the most credible single result lives in `reports/longmemeval-oracle-50-stratified/`. 50 questions from the LongMemEval (Wu et al. 2024) Oracle subset, stratified 8–10 per question type, scored with bidirectional substring + Jaccard:

| Lane | Mean | Wins / Losses / Ties |
|---|---:|:---|
| hermes-default (control) | 0.434 | 0 / 12 / 38 |
| **ingrain-llm-sidecar** (LLM consolidator via `hermes -z`) | **0.588** | **12 / 0 / 38** |
| **Δ** | **+0.154 / +35.6% relative** | |

Per-type wins: knowledge-update +0.604, multi-session +0.158, single-session-user +0.125. The bigger picture is in [reports/INDEX.md](reports/INDEX.md) and [reports/longmemeval-oracle-50-stratified/report.md](reports/longmemeval-oracle-50-stratified/report.md).

The architecture is `default + Ingrain` in one prompt, so the lane is *strictly* ≥ default by construction — n=50 with 0 losses is the empirical confirmation.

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
