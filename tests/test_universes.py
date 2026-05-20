"""Tests for the v0 universe registry.

Pins the structural invariants of v0. Future v1 changes go in a separate
registry; these tests stay frozen.
"""

from __future__ import annotations

import unittest

from sandbox_universe.universes import UNIVERSES, UNIVERSES_BY_NAME


class TestUniverseRegistry(unittest.TestCase):
    def test_count(self) -> None:
        self.assertEqual(len(UNIVERSES), 10)

    def test_unique_names(self) -> None:
        names = [u.name for u in UNIVERSES]
        self.assertEqual(len(names), len(set(names)))

    def test_by_name_matches(self) -> None:
        self.assertEqual(len(UNIVERSES_BY_NAME), len(UNIVERSES))
        for u in UNIVERSES:
            self.assertIs(UNIVERSES_BY_NAME[u.name], u)

    def test_level_distribution(self) -> None:
        levels = [u.level for u in UNIVERSES]
        # v0 has 5 L3, 3 L4, 2 L5 — pinned so a v0.x add can't slip past review.
        self.assertEqual(levels.count(3), 5)
        self.assertEqual(levels.count(4), 3)
        self.assertEqual(levels.count(5), 2)

    def test_required_fields_present(self) -> None:
        for u in UNIVERSES:
            self.assertTrue(u.name, msg=u.name)
            self.assertTrue(u.title, msg=u.name)
            self.assertTrue(u.query, msg=u.name)
            self.assertTrue(u.source_of_truth, msg=u.name)
            self.assertTrue(u.sessions, msg=u.name)
            self.assertTrue(u.expected_current, msg=u.name)
            self.assertTrue(u.expected_sources, msg=u.name)

    def test_expected_sources_are_real_ids(self) -> None:
        # Every expected_source ID must appear as either a doc id or a session/turn id.
        for u in UNIVERSES:
            doc_ids = {d.id for d in u.source_of_truth}
            turn_ids = {turn.id for s in u.sessions for turn in s.turns}
            session_ids = {s.id for s in u.sessions}
            valid = doc_ids | turn_ids | session_ids
            for expected in u.expected_sources:
                self.assertIn(
                    expected, valid,
                    msg=f"{u.name}: expected_source '{expected}' is not a real doc/session/turn id",
                )


if __name__ == "__main__":
    unittest.main()
