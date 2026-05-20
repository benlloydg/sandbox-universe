"""Tests for the runner using stub lanes (no Hermes / Hindsight / OpenViking required)."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneAdapter, LaneResult
from sandbox_universe.runner import build_sandbox_graph, run_benchmark
from sandbox_universe.universes import UNIVERSES


# A lane that always returns a fixed answer. Used to test the orchestration
# loop and artifact shape without real provider subprocesses.
class StubLane:
    """In-memory stub LaneAdapter for tests."""

    name = "stub"

    def __init__(self, answer: str = "narrow learned-experience smoke test backed by real provider runs"):
        self._answer = answer

    def probe(self) -> dict[str, Any]:
        return {"installed": True, "version": "test"}

    def run(self, universe: Any, workdir: Path) -> LaneResult:
        return LaneResult(
            raw_output=self._answer,
            command_log=[{"command": ["stub"], "exit": 0}],
        )


class FailingLane:
    """A lane whose probe() succeeds but run() raises. Used to test failure handling."""

    name = "boom"

    def probe(self) -> dict[str, Any]:
        return {"installed": True}

    def run(self, universe: Any, workdir: Path) -> LaneResult:
        raise RuntimeError("intentional crash")


class BlockedLane:
    """A lane whose probe() raises. Used to test blocked-lane handling."""

    name = "blocked"

    def probe(self) -> dict[str, Any]:
        raise RuntimeError("provider unavailable in test env")

    def run(self, universe: Any, workdir: Path) -> LaneResult:  # pragma: no cover
        raise AssertionError("should not be called after probe failure")


class TestStubLaneProtocolCompliance(unittest.TestCase):
    def test_stub_is_lane_adapter(self) -> None:
        self.assertIsInstance(StubLane(), LaneAdapter)
        self.assertIsInstance(FailingLane(), LaneAdapter)
        self.assertIsInstance(BlockedLane(), LaneAdapter)


class TestRunBenchmarkOrchestration(unittest.TestCase):
    def test_stub_lane_produces_full_artifact_set(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            results_path = run_benchmark(
                lanes=[StubLane()],
                universes=UNIVERSES,
                output_dir=out,
            )
            # macOS resolves /var -> /private/var; compare resolved.
            self.assertEqual(results_path.resolve(), (out / "results.json").resolve())

            # Every artifact a v0 report ships should exist.
            for name in ("results.json", "results.csv", "graph.json", "graph.mmd", "providers.json", "report.md"):
                self.assertTrue((out / name).exists(), msg=f"missing {name}")
            # Raw + command tree
            self.assertTrue((out / "raw" / "stub").is_dir())
            self.assertTrue((out / "commands" / "stub").is_dir())
            # One file per universe
            self.assertEqual(len(list((out / "raw" / "stub").glob("*.txt"))), len(UNIVERSES))

            data = json.loads(results_path.read_text(encoding="utf-8"))
            self.assertIn("stub", data["providers"])
            stub = data["providers"]["stub"]
            self.assertEqual(stub["max"], 100 * len(UNIVERSES))
            self.assertIsInstance(stub["score"], int)
            self.assertEqual(len(stub["universes"]), len(UNIVERSES))

    def test_blocked_lane_does_not_break_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            run_benchmark(lanes=[BlockedLane(), StubLane()], universes=UNIVERSES[:2], output_dir=out)
            data = json.loads((out / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(data["providers"]["blocked"]["status"], "blocked")
            self.assertIn("provider unavailable", data["providers"]["blocked"]["blocked_reason"])
            self.assertEqual(data["providers"]["stub"]["status"] in ("strong", "weak", "partial", "fail", "suspiciously-high"), True)

    def test_lane_run_crash_is_recorded_per_universe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            run_benchmark(lanes=[FailingLane()], universes=UNIVERSES[:1], output_dir=out)
            data = json.loads((out / "results.json").read_text(encoding="utf-8"))
            boom = data["providers"]["boom"]
            self.assertEqual(boom["status"], "fail")
            self.assertEqual(boom["score"], 0)
            self.assertEqual(len(boom["failures"]), 1)
            self.assertIn("intentional crash", boom["failures"][0]["error"])

    def test_graph_includes_universe_and_provider_nodes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            run_benchmark(lanes=[StubLane()], universes=UNIVERSES[:3], output_dir=out)
            graph = json.loads((out / "graph.json").read_text(encoding="utf-8"))
            node_types = {n["type"] for n in graph["nodes"]}
            self.assertIn("universe", node_types)
            self.assertIn("source_doc", node_types)
            self.assertIn("session", node_types)
            self.assertIn("provider", node_types)
            self.assertIn("output", node_types)


class TestBuildSandboxGraph(unittest.TestCase):
    def test_no_universes_returns_empty_graph(self) -> None:
        graph = build_sandbox_graph({"universes": [], "providers": {}}, universes=[])
        self.assertEqual(graph, {"nodes": [], "edges": []})


if __name__ == "__main__":
    unittest.main()
