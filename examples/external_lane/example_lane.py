"""Minimal external LaneAdapter example.

This lane echoes a compact trace summary so contributors can validate package
installation, entry-point discovery, runner artifacts, and report validation
before replacing it with a real memory provider.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult
from sandbox_universe.types import SandboxUniverse


class ExampleEchoLane:
    """Small, deterministic LaneAdapter implementation for packaging smoke tests."""

    name = "example-echo"

    def probe(self) -> dict[str, Any]:
        return {
            "installed": True,
            "provider": "example-echo",
            "purpose": "entry-point smoke test",
        }

    def run(self, universe: SandboxUniverse, workdir: Path) -> LaneResult:
        evidence_path = workdir / "trace-summary.txt"
        source_ids = [doc.id for doc in universe.source_of_truth]
        turn_ids = [turn.id for session in universe.sessions for turn in session.turns]
        evidence_path.write_text(
            "\n".join(
                [
                    f"universe: {universe.name}",
                    f"query: {universe.query}",
                    f"sources: {', '.join(source_ids)}",
                    f"turns: {', '.join(turn_ids)}",
                ]
            )
            + "\n",
            encoding="utf-8",
        )
        return LaneResult(
            raw_output=(
                f"Example echo lane saw {len(source_ids)} source document(s) "
                f"and {len(turn_ids)} turn(s). Query: {universe.query}"
            ),
            command_log=[{"provider": self.name, "mode": "in-process"}],
            artifacts={"trace_summary": evidence_path},
        )
