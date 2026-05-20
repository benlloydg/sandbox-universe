"""Reference lane: Hermes + OpenViking provider.

Requires a running OpenViking server (default: http://127.0.0.1:1933). The
probe() health-checks the server before any universe is run.

Provenance: OPENVIKING_PROVIDER_SCRIPT and health probe ported byte-for-byte
from aeonik_ingrain/evals/live_les.py.
"""

from __future__ import annotations

import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult
from sandbox_universe.lanes._hermes import (
    HermesRunSpec,
    resolve_hermes_runtime,
    run_via_hermes,
)
from sandbox_universe.types import SandboxUniverse


OPENVIKING_PROVIDER_SCRIPT = r'''
import json
import os
import sys

from plugins.memory import load_memory_provider

payload = json.loads(open(sys.argv[1], encoding="utf-8").read())
provider = load_memory_provider("openviking")
if provider is None:
    raise SystemExit("openviking provider not found")
if not provider.is_available():
    raise SystemExit("openviking provider not available")
provider.initialize(
    "live-les-session",
    hermes_home=os.environ["HERMES_HOME"],
    platform="cli",
    agent_context="primary",
)
for event in payload["events"]:
    provider.handle_tool_call("viking_remember", {"content": event, "category": "pattern"})
provider.on_session_end([{"role": "user", "content": event} for event in payload["events"]])
recall = provider.prefetch(payload["query"], session_id="live-les-session")
search = provider.handle_tool_call("viking_search", {"query": payload["query"], "limit": 5, "mode": "auto"})
print((recall or "") + "\n" + (search or ""))
provider.shutdown()
'''


def _openviking_healthy(endpoint: str) -> bool:
    url = endpoint.rstrip("/") + "/health"
    try:
        with urllib.request.urlopen(url, timeout=2) as response:  # noqa: S310
            return 200 <= response.status < 300
    except (OSError, urllib.error.URLError):
        return False


class OpenVikingLane:
    """LaneAdapter for the OpenViking provider via Hermes."""

    name = "openviking"

    def __init__(
        self,
        *,
        endpoint: str | None = None,
        hermes_root: str | Path | None = None,
        hermes_python: str | Path | None = None,
        timeout: int = 180,
    ) -> None:
        self._endpoint = endpoint or os.environ.get("OPENVIKING_ENDPOINT") or "http://127.0.0.1:1933"
        self._runtime = resolve_hermes_runtime(
            hermes_root=hermes_root, hermes_python=hermes_python
        )
        self._timeout = timeout

    def probe(self) -> dict[str, Any]:
        if not self._runtime.available:
            raise RuntimeError(f"Hermes runtime not found at {self._runtime.root}.")
        if not _openviking_healthy(self._endpoint):
            raise RuntimeError(
                f"OpenViking health check failed at {self._endpoint}. "
                "Start a server or set OPENVIKING_ENDPOINT."
            )
        return {
            "installed": True,
            "endpoint": self._endpoint,
            "hermes_root": str(self._runtime.root),
        }

    def run(self, universe: SandboxUniverse, workdir: Path) -> LaneResult:
        return run_via_hermes(
            universe=universe,
            workdir=workdir,
            runtime=self._runtime,
            spec=HermesRunSpec(
                script=OPENVIKING_PROVIDER_SCRIPT,
                timeout=self._timeout,
                env_builder=lambda _t, _u, _h: {"OPENVIKING_ENDPOINT": self._endpoint},
            ),
        )


__all__ = ["OpenVikingLane", "OPENVIKING_PROVIDER_SCRIPT"]
