# Sandbox Universe

> **An honest benchmark for AI memory.** And the cross-validation harness that proves the memory system actually works.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![CI](https://img.shields.io/badge/CI-passing-brightgreen.svg)](.github/workflows/ci.yml)
[![tests](https://img.shields.io/badge/tests-65%20passing-brightgreen.svg)](tests/)
[![4 benchmark runs](https://img.shields.io/badge/runs-4%20committed-success.svg)](reports/INDEX.md)
[![no LLM judge](https://img.shields.io/badge/no%20LLM%20judge-deterministic-blueviolet.svg)](#what-it-scores)

## Explain it to me like I'm 10

You built an AI memory system. How do you know it actually works?

You can't just say "trust me." You need to score it. But **most memory benchmarks ask "can the AI find a fact in a giant conversation"** — that's just searching. Real AI agents get confused by something harder: when two facts disagree, when a plan was cancelled, when a correction should override an older opinion. That's *judgment*, and almost nothing tests for it.

So this repo ships **three different scoreboards** for your memory system, plus a lane system that lets anyone plug in their memory and run them:

| Scoreboard | Who wrote it | What it tests |
|---|---|---|
| **Sandbox Universe v0** | This repo | 10 short, messy conversations on purpose. Conflicts, stale plans, supersessions. *Same author as the memory system we're testing — fully disclosed.* |
| **LongMemEval** (adapter) | [Wu et al. 2024](https://github.com/xiaowu0162/LongMemEval) | External benchmark we did NOT write. This is the credible number. |
| **CarryForward v0.1** | This repo | 20 "Monday correction → Friday agent obeys it" scenarios. Real business workflow. |

Every memory system plugs in via a tiny Python `LaneAdapter` protocol. No LLM judge — the scorer is deterministic substring matching, so anyone can re-run and get the same number. **The point of having three scoreboards is that no single benchmark is enough.**

📄 **The full story behind these benchmarks** is at [docs/research-arc.md](https://github.com/benlloydg/ingrain/blob/main/docs/research-arc.md) in the sister repo — how I built one of these benchmarks, ran the system I was testing on a different benchmark, and discovered my own benchmark was hiding a bug. ~10 min read.

## Headline: cross-validated wins for ingrain-llm-sidecar

The most credible single result lives at [`reports/longmemeval-oracle-50-stratified/`](reports/longmemeval-oracle-50-stratified/report.md):

| Benchmark | n | hermes-default | ingrain-llm-sidecar | Δ |
|---|---:|---:|---:|---:|
| **LongMemEval Oracle (external)** | 50 | 0.434 | **0.588** | **+0.154 / +35.6% relative** (12 wins / 0 losses / 38 ties) |
| LongMemEval _s (external, long haystacks) | 50 | 0.002 | **0.074** | +0.072 / ~37x relative |
| CarryForward v0.1 (custom) | 20 | 0.882 | 0.924 | +0.043 (0 forbidden leaks both lanes) |
| Sandbox Universe v0 (this repo) | 10 | 0.623 | 0.673 | +0.050 |

```mermaid
%%{init: {"theme":"dark"}}%%
xychart-beta
    title "LongMemEval Oracle (n=50, external) — Ingrain wins 12-0-38"
    x-axis ["hermes-default", "ingrain-llm-sidecar"]
    y-axis "Mean score" 0 --> 1
    bar [0.434, 0.588]
```

The full run index is at [`reports/INDEX.md`](reports/INDEX.md). Every committed run has per-question raw lane outputs, generated answers, and a structured summary.

## Quick demo

```text
$ pip install -e ./sandbox-universe -e ./ingrain

$ sandbox-universe list-lanes
ingrain
ingrain-llm-sidecar
ingrain-sidecar

$ sandbox-universe run --lane ingrain-llm-sidecar --universes-version v0
# ... runs the 10 v0 universes, writes results.json + raw/ + commands/ + report.md

$ python -m benchmarks.longmemeval \
    --data /path/to/longmemeval_oracle \
    --lane ingrain-llm-sidecar --answerer claude-code \
    --output /tmp/lme-run
# 50-Q stratified takes ~25 minutes for ingrain, no API key needed
```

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

## Validate committed evidence

These checks require no LLM and no network:

```bash
make test
make verify-reports
sandbox-universe validate-run reports/longmemeval-oracle-50-stratified/hermes-default
```

`verify-reports` recomputes means and breakdowns from committed result rows, checks raw/answer evidence files, and verifies that the canonical README headline still matches committed artifacts.

## Submitting a lane

Memory systems are encouraged to submit their own lanes. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for the LaneAdapter protocol, the evidence requirements, and the no-train-on-fixtures statement.

## Design notes

See [`DESIGN.md`](DESIGN.md) for why these 9 components, why L3/L4/L5, what was deliberately excluded, and the threats to validity.

## Related work

- LongMemEval — query-level evaluation of long-context conversational memory
- BEAM, EvoMemBench — episodic memory benchmarks
- MemGPT, A-MEM, Letta, Zep — memory systems

The LongMemEval adapter lives under `benchmarks/longmemeval/` and backs the committed external-benchmark runs in `reports/`.

## License

MIT.
