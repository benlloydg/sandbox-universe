"""Reference lane: Hermes + Hindsight local-embedded provider.

Drives the Hindsight memory provider through Hermes. Each universe gets a
temporary HOME and bank ID so runs don't contaminate each other.

Provenance: HINDSIGHT_PROVIDER_SCRIPT, env-builder, and config writer are
ported byte-for-byte from aeonik_ingrain/evals/live_les.py.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult
from sandbox_universe.lanes._hermes import (
    HermesRunSpec,
    resolve_hermes_runtime,
    run_via_hermes,
)
from sandbox_universe.types import SandboxUniverse


HINDSIGHT_PROVIDER_SCRIPT = r'''
import json
import os
import sys

from plugins.memory import load_memory_provider

payload = json.loads(open(sys.argv[1], encoding="utf-8").read())
provider = load_memory_provider("hindsight")
if provider is None:
    raise SystemExit("hindsight provider not found")
if not provider.is_available():
    raise SystemExit("hindsight provider not available")
provider.initialize(
    "live-les-session",
    hermes_home=os.environ["HERMES_HOME"],
    platform="cli",
    agent_context="primary",
)
for event in payload["events"]:
    provider.handle_tool_call(
        "hindsight_retain",
        {"content": event, "context": payload["name"], "tags": ["ingrain-live-les"]},
    )
print(provider.handle_tool_call("hindsight_reflect", {"query": payload["query"]}) or "")
provider.shutdown()
'''


def _load_simple_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _write_hindsight_local_config(hermes_home: Path, universe: SandboxUniverse) -> None:
    config_dir = hermes_home / "hindsight"
    config_dir.mkdir(parents=True, exist_ok=True)
    profile_suffix = "".join(
        ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in universe.name
    )
    config = {
        "mode": "local_embedded",
        "profile": f"sandbox-universe-{profile_suffix}",
        "bank_id": f"sandbox-universe-{universe.name}",
        "memory_mode": "tools",
        "recall_budget": "high",
        "recall_prefetch_method": "reflect",
        "auto_retain": False,
        "retain_async": False,
        "retain_context": "Sandbox Universe trace-level eval",
        "retain_tags": ["sandbox-universe", universe.name],
        "llm_provider": "openai",
        "llm_model": "gpt-4o-mini",
        "timeout": 240,
        "idle_timeout": 10,
    }
    (config_dir / "config.json").write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _hindsight_env(tmp: Path, universe: SandboxUniverse, hermes_home: Path) -> dict[str, str]:
    home = tmp / "hindsight-home"
    home.mkdir(parents=True, exist_ok=True)
    hermes_env = _load_simple_env(Path.home() / ".hermes" / ".env")
    merged_env = {**hermes_env, **os.environ}
    mode = merged_env.get("HINDSIGHT_MODE") or "local_embedded"
    if mode in ("local", "local_embedded"):
        _write_hindsight_local_config(hermes_home, universe)
    env = {
        "HOME": str(home),
        "HINDSIGHT_BANK_ID": f"sandbox-universe-{universe.name}",
        "HINDSIGHT_MODE": mode,
    }
    for key in (
        "HINDSIGHT_LLM_API_KEY",
        "HINDSIGHT_API_KEY",
        "HINDSIGHT_API_URL",
        "HINDSIGHT_TIMEOUT",
        "HINDSIGHT_IDLE_TIMEOUT",
        "HINDSIGHT_API_LLM_BASE_URL",
    ):
        if merged_env.get(key):
            env[key] = merged_env[key]
    env.setdefault("HINDSIGHT_TIMEOUT", "240")
    env.setdefault("HINDSIGHT_IDLE_TIMEOUT", "300")
    return env


class HindsightLane:
    """LaneAdapter for the Hindsight provider via Hermes."""

    name = "hindsight"

    def __init__(
        self,
        *,
        hermes_root: str | Path | None = None,
        hermes_python: str | Path | None = None,
        timeout: int = 240,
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
                script=HINDSIGHT_PROVIDER_SCRIPT,
                timeout=self._timeout,
                env_builder=_hindsight_env,
            ),
        )


__all__ = ["HindsightLane", "HINDSIGHT_PROVIDER_SCRIPT"]
