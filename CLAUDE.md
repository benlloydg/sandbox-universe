# CLAUDE.md — agent onboarding

If you are an AI agent (Claude Code, Cursor, Codex, etc.) opening this repo, read this first. 90-second orientation.

## What this repo is

A trace-level benchmark + cross-validation harness for **agent memory systems**. Three scoreboards, one shared `LaneAdapter` protocol:

1. **Sandbox Universe v0** — 10 hand-authored "messy" conversations testing memory *judgment* (conflicts, supersessions). Same-author with one of the systems scored (Ingrain) — disclosed.
2. **LongMemEval adapter** — runs any lane against the external [LongMemEval](https://github.com/xiaowu0162/LongMemEval) benchmark. Cross-validates the same-author result.
3. **CarryForward v0.1** — 20 hand-authored "Monday correction → Friday agent obeys it" scenarios.

Companion product repo: [`benlloydg/ingrain`](https://github.com/benlloydg/ingrain).

## Verify your env

```bash
make install       # pip install -e ".[dev]"
make test          # 61 unit tests, no LLM, no network
make analysis      # regenerates the v0 sidecar-isolation report (uses committed reports/v0/results.json)
```

If `make test` doesn't pass, do not propose changes.

## Where things live

```
src/sandbox_universe/
├── types.py            ← SandboxUniverse, SourceDoc, TraceSession, TraceTurn dataclasses
├── scorer.py           ← THE 9-component scorer. Frozen for v0. Bug fixes ship as v1.
├── universes/          ← UNIVERSES tuple (10 v0 universes). Frozen.
├── lanes/              ← Reference LaneAdapter implementations (hermes-default, hindsight, openviking).
│   └── __init__.py     ← LaneAdapter Protocol + registered_lanes() via entry points.
├── runner.py           ← run_benchmark(): probe + run + score + write artifacts.
└── cli.py              ← `sandbox-universe list-lanes / probe / run`

benchmarks/
├── longmemeval/        ← External-benchmark adapter (loader, runner, scorer, claude-code answerer)
└── carryforward/       ← Custom carry-forward benchmark (scenarios, runner, scorer)

analysis/
└── sidecar_isolation.py  ← Stats helpers (bootstrap CI, sign test) over saved results.json

reports/                ← Every committed run. INDEX.md is the canonical listing.
├── v0/                 ← Sandbox Universe v0 run (frozen, immutable)
├── longmemeval-oracle-smoke12/        ← 12-Q smoke (n=12)
├── longmemeval-oracle-50-stratified/  ← 50-Q canonical (n=50, +35.6% headline)
├── longmemeval-s-50-stratified/       ← Long-haystack stress test
└── carryforward-v0.1/                  ← 20 custom scenarios
```

## How to add a memory-system lane (the contribution slot)

The MOST WANTED contribution to this repo is a `LaneAdapter` for a memory system other than Ingrain (MemGPT / Letta / Mem0 / Zep / A-MEM / ...). See `CONTRIBUTING.md` for the protocol. Sketch:

```python
# my_lane.py
from sandbox_universe.lanes import LaneResult
class MyMemoryLane:
    name = "my-memory"
    def probe(self) -> dict: return {"installed": True}
    def run(self, universe, workdir) -> LaneResult:
        answer = my_memory_system.answer(universe.query, universe.flattened_trace())
        return LaneResult(raw_output=answer)
```

```toml
# my-package/pyproject.toml
[project.entry-points."sandbox_universe.lanes"]
my-memory = "my_package.my_lane:MyMemoryLane"
```

Then `pip install -e your-package && sandbox-universe list-lanes` should show it.

## Rules for changes

1. **v0 fixtures, scorer, and reports are FROZEN.** Bug fixes do not patch v0; they ship as a v1 with re-run reports. See `DESIGN.md` and the comment headers in `scorer.py` / `universes/__init__.py`.
2. **No LLM judge.** The scorer is deterministic substring matching. Reproducibility is the value prop; an LLM judge breaks it.
3. **Reports are immutable.** `reports/<run>/` directories never get updated in place. A re-run lands at `reports/<run>/<date>/` or a new top-level dir.
4. **The bidirectional substring scorer in `benchmarks/longmemeval/scorer.py`** has explicit guards (shorter side ≥ 3 chars; "I don't know" doesn't trigger matches). Don't loosen these — they protect against false positives.

## Common gotchas

- **VHS output paths**: `Output /tmp/x.gif` fails to parse; use a relative path. (Unrelated to this repo, but affects the demo workflow.)
- **The Sandbox Universe v0 scorer has a known bug**: the raw-dump cap only fires when forbidden substrings appear in the output. On universes with no forbidden field, a trace-dump strategy can score perfectly. Documented in `reports/v0/analysis/failure-walkthrough-repeated-work.md`. Fix lands in v1.
- **`reports/v0/` paths were redacted post-run**: see `reports/v0/PROVENANCE.md` for what changed during the move from Ingrain.

## If you can read the sister repo

Verify the full cross-repo install:

```bash
pip install -e . -e ../ingrain
sandbox-universe list-lanes
# Should include ingrain, ingrain-sidecar, ingrain-llm-sidecar (from the ingrain package's entry points)
```

## What to do if you're stuck

1. Read `../ingrain/docs/research-arc.md` for the engineering context.
2. Read `reports/INDEX.md` for the run-by-run history.
3. Read `DESIGN.md` for the benchmark's design choices and what was excluded (no LLM judge, no multi-turn dialog, etc.).
