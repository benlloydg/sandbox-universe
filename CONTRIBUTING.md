# Contributing

## Wanted: external memory-system lanes

The biggest open contribution slot right now is **a `LaneAdapter` for any memory system other than Ingrain**. Sandbox Universe v0 is single-author, and the cross-validation only really proves something when MemGPT, Letta, Mem0, Zep, A-MEM, or any other memory layer also gets scored on the same protocol.

If you maintain or use one of those: submitting a lane is ~30 lines of Python (the `LaneAdapter` Protocol + an entry-point in your `pyproject.toml`). See [reference lanes](src/sandbox_universe/lanes/) and the installable [example external lane](examples/external_lane/) for working examples. If the lane scores poorly that's interesting data; if it scores well it's news; either way the benchmark gets better.

## How to contribute

## Adding a new lane

A "lane" is a memory system competing on Sandbox Universe. Lanes register via Python entry points so they can live in any package — yours, not this repo.

### 1. Implement the protocol

```python
from sandbox_universe.lanes import LaneAdapter, LaneResult
from sandbox_universe.types import SandboxUniverse
from pathlib import Path

def flatten_trace(universe: SandboxUniverse) -> list[str]:
    events = []
    for doc in universe.source_of_truth:
        events.append(f"[source_id={doc.id} kind={doc.kind}] {doc.text}")
    for session in universe.sessions:
        for turn in session.turns:
            events.append(
                f"[source_id={turn.id} session={session.id} actor={turn.actor}] {turn.text}"
            )
    return events


class MyMemoryLane:
    name = "my-memory"

    def probe(self) -> dict:
        # Return health info; raise on hard failure.
        return {"installed": True, "version": "0.1.0"}

    def run(self, universe: SandboxUniverse, workdir: Path) -> LaneResult:
        # Run the universe through your provider; return the raw answer.
        answer = my_provider.answer(universe.query, flatten_trace(universe))
        return LaneResult(raw_output=answer, command_log=[])
```

### 2. Register the entry point

In your package's `pyproject.toml`:

```toml
[project.entry-points."sandbox_universe.lanes"]
my-memory = "my_package.lane:MyMemoryLane"
```

### 3. Run the benchmark

```bash
pip install -e ./sandbox-universe -e ./your-package
sandbox-universe run --lane my-memory --universes-version v0
sandbox-universe validate-run ./sandbox-universe-output --lane my-memory
```

For a packaging smoke test before wiring your real provider:

```bash
pip install -e ./sandbox-universe -e ./sandbox-universe/examples/external_lane
sandbox-universe list-lanes
# Should include example-echo
```

### 4. Submit a PR

Open a PR to this repo with:

- Lane code OR a link to your package on PyPI / GitHub
- Probe output proving the provider is healthy in your environment
- `reports/v0/raw/my-memory/<universe>.txt` — one file per universe with the raw provider output
- `reports/v0/commands/my-memory/<universe>.json` — subprocess/command log
- Output from `sandbox-universe validate-run <run-dir> --lane my-memory`
- Output from `make test` and `make verify-reports`
- A signed statement in the PR description:

  > I confirm that the Sandbox Universe v0 fixtures (`src/sandbox_universe/universes/*.py`) were not used during the training, fine-tuning, or in-context tuning of my provider, and were not used to construct the provider's system prompt.

We will run the lane against v0 ourselves to verify. We'll merge if results reproduce within 1%.

## Adding a new universe

v0 is frozen. New universes land in `v1` (TBD), not in `v0`.

If you have a hard scenario you think Sandbox Universe should test, open an issue first to discuss whether it fits the existing taxonomy or extends it.

## Reporting bugs in the scorer

Open an issue with:

- The universe name
- The provider output that scored unexpectedly
- The expected component scores and the actual ones

Scorer bugs that affect v0 scores are documented in `reports/v0/SCORER_ERRATA.md` (created if/when needed). The scorer itself is not patched in v0 — fixes ship in the v1 scorer alongside re-runs.

## Governance

For now: PR review by maintainers, fast turnaround on lane submissions, slower on scorer/universe changes. Once there are multiple external lanes a more formal process will be set up.
