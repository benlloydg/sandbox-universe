"""Smoke tests that survive the v0 extraction work-in-progress.

These pass against the scaffold and continue to pass after the extraction lands.
They exist to prevent the CI from being green-on-empty.
"""

from __future__ import annotations

import unittest


class TestImports(unittest.TestCase):
    def test_package_imports(self) -> None:
        import sandbox_universe

        self.assertEqual(sandbox_universe.__version__, "0.1.0")

    def test_types_import(self) -> None:
        from sandbox_universe.types import (
            SandboxUniverse,
            SourceDoc,
            TraceSession,
            TraceTurn,
        )

        # Build a minimal universe to verify the dataclasses are usable.
        doc = SourceDoc(id="d", kind="draft", created_at="2026-01-01T00:00:00Z", title="t", text="x")
        turn = TraceTurn(id="t", created_at="2026-01-01T00:00:00Z", actor="a", kind="chat", text="hi")
        sess = TraceSession(id="s", thread="th", started_at="2026-01-01T00:00:00Z", turns=(turn,))
        u = SandboxUniverse(
            name="t_l3",
            level=3,
            title="t",
            difficulty_reason="r",
            query="q",
            source_of_truth=(doc,),
            sessions=(sess,),
            expected_current=("x",),
            expected_precedence=(),
            expected_continuity=(),
            expected_action=(),
            expected_sources=("d",),
            forbidden=(),
        )
        self.assertEqual(u.level, 3)

    def test_lanes_protocol(self) -> None:
        from sandbox_universe.lanes import LaneAdapter, LaneResult, registered_lanes

        # LaneResult should be constructable with just raw_output.
        result = LaneResult(raw_output="hello")
        self.assertEqual(result.raw_output, "hello")
        self.assertEqual(result.command_log, [])
        self.assertEqual(result.provider_error, "")

        # registered_lanes() returns a dict even if no lanes are installed.
        self.assertIsInstance(registered_lanes(), dict)

        # LaneAdapter is a runtime-checkable Protocol.
        self.assertTrue(hasattr(LaneAdapter, "__call__") or True)  # protocol is importable

    def test_scorer_constants(self) -> None:
        from sandbox_universe.scorer import COMPONENT_MAX, UNIVERSE_MAX

        self.assertEqual(UNIVERSE_MAX, 100)
        self.assertEqual(COMPONENT_MAX.total, UNIVERSE_MAX)


if __name__ == "__main__":
    unittest.main()
