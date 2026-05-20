"""Generic runner: loads lanes via entry points, runs them across universes, writes artifacts.

Implementation lands in split task #12. Public API stubbed here so the CLI and
external callers can import the function name now.
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from sandbox_universe.lanes import LaneAdapter
from sandbox_universe.types import SandboxUniverse


def run_benchmark(
    lanes: Sequence[LaneAdapter],
    universes: Sequence[SandboxUniverse],
    output_dir: Path,
    universes_version: str = "v0",
) -> Path:
    """Run each universe through each lane, score the outputs, write artifacts.

    Writes:
      output_dir/results.json    — structured results
      output_dir/raw/<lane>/<universe>.txt    — raw provider outputs
      output_dir/commands/<lane>/<universe>.json    — subprocess logs
      output_dir/graph.json + graph.mmd    — trace + output graph
      output_dir/report.md    — human-readable summary

    Returns the path to results.json. Pure orchestration — no scoring logic.
    """
    raise NotImplementedError(
        "runner extraction pending — see split task #12 in docs/sandbox-universe-split-spec.md"
    )


__all__ = ["run_benchmark"]
