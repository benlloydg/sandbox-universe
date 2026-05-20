"""LaneAdapter protocol and entry-point discovery.

A *lane* is a memory system that competes on Sandbox Universe. Lanes implement
the LaneAdapter protocol and register themselves via the
`sandbox_universe.lanes` entry-point group, defined in their package's
pyproject.toml:

    [project.entry-points."sandbox_universe.lanes"]
    my-memory = "my_package.lane:MyMemoryLane"

`registered_lanes()` discovers all installed lanes at runtime via
importlib.metadata, so an external package — including Ingrain — registers
without modifying this repo.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from importlib.metadata import entry_points
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

# Forward reference avoids a circular import with sandbox_universe.types.
# At runtime, the protocol only checks the attribute exists; type-checkers see the real type.
SandboxUniverse = Any  # type: ignore[assignment]


@dataclass(frozen=True)
class LaneResult:
    """The output of running one universe through one lane.

    raw_output: the provider's answer to universe.query, as a string.
    command_log: structured log of subprocess calls, env, exit codes — for audit.
    provider_error: non-empty if the lane failed; scorer zero-scores this universe.
    artifacts: extra evidence files (paths into workdir) — optional, for debugging.
    """

    raw_output: str
    command_log: list[dict[str, Any]] = field(default_factory=list)
    provider_error: str = ""
    artifacts: dict[str, Path] = field(default_factory=dict)


@runtime_checkable
class LaneAdapter(Protocol):
    """A memory provider that answers queries against a Sandbox Universe trace.

    Implementers should be cheap to instantiate (no I/O, no subprocess spawn at
    __init__). All heavy work happens inside probe() and run().
    """

    name: str

    def probe(self) -> dict[str, Any]:
        """Return health info: installed?, version, dependencies present.

        Raise on hard failure (binary missing, server unreachable). The runner
        catches and marks the lane as 'unhealthy' rather than crashing the run.
        """
        ...

    def run(self, universe: SandboxUniverse, workdir: Path) -> LaneResult:
        """Run one universe through this provider, return raw output + command log.

        workdir is a per-(lane, universe) directory the lane may write to for
        temporary state. The runner does not clean it up — it becomes part of
        the evidence trail.
        """
        ...


def registered_lanes() -> dict[str, LaneAdapter]:
    """Discover all installed lanes via the sandbox_universe.lanes entry point.

    Returns a mapping from lane name to an instantiated LaneAdapter. Lanes that
    fail to load (import error, instantiation error) are skipped with a warning
    logged to stderr — they should not break the whole run.
    """
    import sys

    lanes: dict[str, LaneAdapter] = {}
    eps = entry_points(group="sandbox_universe.lanes")
    for ep in eps:
        try:
            cls = ep.load()
            lane = cls()
        except Exception as exc:  # noqa: BLE001 — defensive at the boundary
            print(f"sandbox-universe: failed to load lane '{ep.name}': {exc}", file=sys.stderr)
            continue
        if not isinstance(lane, LaneAdapter):
            print(
                f"sandbox-universe: lane '{ep.name}' does not implement LaneAdapter",
                file=sys.stderr,
            )
            continue
        lanes[lane.name] = lane
    return lanes


__all__ = ["LaneAdapter", "LaneResult", "registered_lanes"]
