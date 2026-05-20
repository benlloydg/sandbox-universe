"""Sandbox Universe — trace-level benchmark for agent memory.

See README.md and DESIGN.md for the design rationale.
Public API:

    from sandbox_universe.types import SandboxUniverse, SourceDoc, TraceSession, TraceTurn
    from sandbox_universe.universes import UNIVERSES
    from sandbox_universe.scorer import score_lane_output, ComponentScores
    from sandbox_universe.lanes import LaneAdapter, LaneResult, registered_lanes
    from sandbox_universe.runner import run_benchmark
"""

__version__ = "0.1.0"
