"""Sandbox Universe v0 universe registry.

Each universe lives in its own module under this package (split task #10).
`UNIVERSES` is the canonical tuple in deterministic load order, used by the
runner and CI.

Until the per-file split lands, this module imports from a single source file.
After the split, it imports one module per universe.
"""

from __future__ import annotations

from sandbox_universe.types import SandboxUniverse

# Per-universe modules will be added in split task #10:
#   from sandbox_universe.universes.launch_claims_conflict_l3 import UNIVERSE as launch_claims_conflict_l3
#   ... (10 total)
# UNIVERSES = (
#     launch_claims_conflict_l3,
#     provider_setup_recovery_l3,
#     ...
# )

UNIVERSES: tuple[SandboxUniverse, ...] = ()  # populated by split task #10


__all__ = ["UNIVERSES"]
