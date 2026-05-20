"""Reference lane: Hermes default memory.

Drives Hermes' built-in `tools.memory_tool.MemoryStore` against each universe.
This is the no-Ingrain baseline. Useful as a known-good reference and as the
control arm in sidecar isolation analysis.

Provenance: HERMES_DEFAULT_SCRIPT is the original
aeonik_ingrain/evals/live_les.py HERMES_DEFAULT_SCRIPT, byte-for-byte.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult
from sandbox_universe.lanes._hermes import (
    HermesRunSpec,
    resolve_hermes_runtime,
    run_via_hermes,
)
from sandbox_universe.types import SandboxUniverse


HERMES_DEFAULT_SCRIPT = r'''
import json
import sys

from tools.memory_tool import MemoryStore, memory_tool

payload = json.loads(open(sys.argv[1], encoding="utf-8").read())
store = MemoryStore(memory_char_limit=12000)
store.load_from_disk()
for event in payload["events"]:
    result = json.loads(memory_tool("add", target="memory", content=event, store=store))
    if not result.get("success"):
        print(json.dumps(result), file=sys.stderr)
fresh = MemoryStore(memory_char_limit=12000)
fresh.load_from_disk()
print(fresh.format_for_system_prompt("memory") or "")
'''


class HermesDefaultLane:
    """LaneAdapter for Hermes' built-in memory layer (no external provider)."""

    name = "hermes-default"

    def __init__(
        self,
        *,
        hermes_root: str | Path | None = None,
        hermes_python: str | Path | None = None,
        timeout: int = 120,
    ) -> None:
        self._runtime = resolve_hermes_runtime(
            hermes_root=hermes_root, hermes_python=hermes_python
        )
        self._timeout = timeout

    def probe(self) -> dict[str, Any]:
        if not self._runtime.available:
            raise RuntimeError(
                f"Hermes runtime not found at {self._runtime.root}. "
                "Install Hermes Agent or set HERMES_AGENT_ROOT."
            )
        return {
            "installed": True,
            "hermes_root": str(self._runtime.root),
            "hermes_python": str(self._runtime.python),
        }

    def run(self, universe: SandboxUniverse, workdir: Path) -> LaneResult:
        return run_via_hermes(
            universe=universe,
            workdir=workdir,
            runtime=self._runtime,
            spec=HermesRunSpec(
                script=HERMES_DEFAULT_SCRIPT,
                timeout=self._timeout,
            ),
        )


__all__ = ["HermesDefaultLane", "HERMES_DEFAULT_SCRIPT"]
