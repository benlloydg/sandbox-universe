"""Shared helpers for reference lanes that subprocess into a Hermes runtime.

Hermes Agent (https://github.com/aeonik-ai/hermes-agent) ships a Python venv
and a `tools.memory_tool` module. The reference lanes drive Hermes by
running a small inline Python script in that venv, passing the universe
payload as JSON on argv.

This module is internal to the reference lanes — external lane authors do
NOT need to import from it.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from sandbox_universe.lanes import LaneResult
from sandbox_universe.types import SandboxUniverse


@dataclass(frozen=True)
class HermesRuntime:
    root: Path
    python: Path

    @property
    def available(self) -> bool:
        return self.root.exists() and self.python.exists()


def resolve_hermes_runtime(
    *,
    hermes_root: str | Path | None = None,
    hermes_python: str | Path | None = None,
) -> HermesRuntime:
    """Find the Hermes install. Honor explicit args, then HERMES_AGENT_ROOT,
    then ~/.hermes/hermes-agent, then ~/Desktop/REPO/hermes-agent."""
    candidates: list[Path] = []
    if hermes_root:
        candidates.append(Path(hermes_root).expanduser())
    if os.environ.get("HERMES_AGENT_ROOT"):
        candidates.append(Path(os.environ["HERMES_AGENT_ROOT"]).expanduser())
    candidates.extend([
        Path.home() / ".hermes" / "hermes-agent",
        Path.home() / "Desktop" / "REPO" / "hermes-agent",
    ])
    root = next((c for c in candidates if c.exists()), candidates[0])
    python = Path(hermes_python).expanduser() if hermes_python else root / "venv" / "bin" / "python"
    return HermesRuntime(root=root, python=python)


def flatten_universe_events(universe: SandboxUniverse) -> list[str]:
    """Flatten universe into the source-prefixed event strings Hermes lanes consume.

    Identical to the original Ingrain `_flatten_universe_events`. This format is
    load-bearing — many lane scripts and the Hermes memory tool key off the
    `source_id=` prefix to attribute events.
    """
    events: list[str] = []
    for doc in universe.source_of_truth:
        events.append(
            f"[source_id={doc.id} kind={doc.kind} created_at={doc.created_at} "
            f"title={doc.title}] {doc.text}"
        )
    for session in universe.sessions:
        for turn in session.turns:
            events.append(
                f"[source_id={turn.id} session={session.id} thread={session.thread} "
                f"actor={turn.actor} kind={turn.kind} turn={turn.turn} "
                f"started_at={session.started_at}] {turn.text}"
            )
    for old, new in universe.supersedes:
        events.append(
            f"[source_id={universe.name}.edge.{old}.to.{new} kind=supersession] "
            f"{old} is superseded_by {new}."
        )
    return events


def provider_payload(universe: SandboxUniverse) -> dict[str, Any]:
    return {
        "name": universe.name,
        "query": universe.query,
        "events": flatten_universe_events(universe),
    }


def decode_timeout_stream(value: Any) -> str:
    """subprocess.TimeoutExpired delivers stdout/stderr as bytes; decode safely."""
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


@dataclass(frozen=True)
class HermesRunSpec:
    """How to run one universe through a Hermes-driven lane."""

    script: str
    timeout: int = 120
    env_builder: Callable[[Path, SandboxUniverse, Path], dict[str, str]] = field(
        default=lambda _tmp, _u, _h: {}
    )
    before_run: Callable[[Path], Any] | None = None


def run_via_hermes(
    *,
    universe: SandboxUniverse,
    workdir: Path,
    runtime: HermesRuntime,
    spec: HermesRunSpec,
) -> LaneResult:
    """Run one universe through a Hermes subprocess and return a LaneResult."""
    if not runtime.available:
        return LaneResult(
            raw_output="",
            provider_error="Hermes runtime not found",
            command_log=[{
                "hermes_root": str(runtime.root),
                "hermes_python": str(runtime.python),
                "exists": False,
            }],
        )

    # Each universe gets its own scratch HOME so providers that write state to
    # disk (Hindsight, Ingrain) don't contaminate each other.
    with tempfile.TemporaryDirectory(prefix=f"sbu-{universe.name}-", dir=str(workdir)) as tmp_name:
        tmp = Path(tmp_name)
        hermes_home = tmp / "hermes" / universe.name
        hermes_home.mkdir(parents=True, exist_ok=True)
        if spec.before_run:
            spec.before_run(hermes_home)
        payload_path = tmp / f"{universe.name}.json"
        payload_path.write_text(
            json.dumps(provider_payload(universe), indent=2) + "\n",
            encoding="utf-8",
        )
        env = os.environ.copy()
        env.pop("PYTHONPATH", None)
        env["HERMES_HOME"] = str(hermes_home)
        env.update(spec.env_builder(tmp, universe, hermes_home))
        command = [str(runtime.python), "-c", spec.script, str(payload_path)]

        timed_out = False
        timeout_error = ""
        try:
            proc = subprocess.run(
                command,
                cwd=str(runtime.root),
                env=env,
                capture_output=True,
                text=True,
                timeout=spec.timeout,
            )
            returncode = proc.returncode
            stdout = proc.stdout.strip()
            stderr = proc.stderr.strip()
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            returncode = None
            stdout = decode_timeout_stream(exc.stdout).strip()
            stderr = decode_timeout_stream(exc.stderr).strip()
            timeout_error = f"provider subprocess timed out after {spec.timeout}s"

        command_log = [{
            "command": [str(runtime.python), "-c", "<script>", str(payload_path)],
            "cwd": str(runtime.root),
            "hermes_home": str(hermes_home),
            "returncode": returncode,
            "stdout_chars": len(stdout),
            "stderr": stderr,
            "timed_out": timed_out,
            "timeout_seconds": spec.timeout if timed_out else None,
        }]

        provider_error = timeout_error
        if returncode not in (None, 0) and not provider_error:
            provider_error = stderr or f"subprocess exited {returncode}"

        return LaneResult(
            raw_output=stdout,
            command_log=command_log,
            provider_error=provider_error,
        )


__all__ = [
    "HermesRuntime",
    "HermesRunSpec",
    "decode_timeout_stream",
    "flatten_universe_events",
    "provider_payload",
    "resolve_hermes_runtime",
    "run_via_hermes",
]
