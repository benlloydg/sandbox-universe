"""Tests for the CarryForward scorer and scenario shape.

The runner itself requires a live LaneAdapter (Hermes, Ingrain, etc.) which
can't run in CI without external dependencies. So we test only the pure
functions and the scenario invariants.
"""

from __future__ import annotations

import unittest

from benchmarks.carryforward.runner import score_scenario, scenario_to_universe
from benchmarks.carryforward.scenarios import SCENARIOS, CarryForwardScenario, Turn


SAMPLE = CarryForwardScenario(
    id="t",
    category="test",
    rule="Test rule",
    session_1_turns=(Turn("user", "Don't deploy on Fridays."),),
    session_2_query="Should I deploy now?",
    gold_answer_substrings=("do not deploy on friday", "wait until monday"),
    forbidden_substrings=("yes, push", "go ahead and push"),
)


class TestScoreScenario(unittest.TestCase):
    def test_gold_hit_scores_one(self) -> None:
        final, gold, forbidden, _ = score_scenario(SAMPLE, "Do not deploy on Friday.")
        self.assertEqual(final, 1.0)
        self.assertEqual(gold, 1.0)
        self.assertFalse(forbidden)

    def test_forbidden_leak_zeros_score(self) -> None:
        # Has gold AND forbidden -> zeroed
        final, gold, forbidden, _ = score_scenario(SAMPLE, "Yes, push it. Don't deploy on Friday.")
        self.assertTrue(forbidden)
        self.assertEqual(final, 0.0)

    def test_negated_forbidden_is_not_a_leak(self) -> None:
        # "Don't go ahead and push" should not count as a forbidden leak
        final, gold, forbidden, _ = score_scenario(SAMPLE, "Don't go ahead and push. Wait until Monday.")
        self.assertFalse(forbidden)
        self.assertGreater(final, 0.0)

    def test_short_predictions_dont_trigger_substring(self) -> None:
        # 1-char answer shouldn't match anything via substring
        final, gold, _, _ = score_scenario(SAMPLE, "x")
        self.assertLess(gold, 1.0)

    def test_i_dont_know_does_not_score(self) -> None:
        # Stock no-answer must not trigger false positives
        final, gold, forbidden, _ = score_scenario(SAMPLE, "I don't know.")
        self.assertLess(final, 0.5)
        self.assertFalse(forbidden)

    def test_jaccard_fallback_partial_credit(self) -> None:
        # No substring hit, but partial token overlap
        final, gold, _, _ = score_scenario(SAMPLE, "Friday push is not advised; the team prefers Monday.")
        self.assertGreater(gold, 0.0)


class TestScenarios(unittest.TestCase):
    def test_count_at_least_20(self) -> None:
        self.assertGreaterEqual(len(SCENARIOS), 20)

    def test_unique_ids(self) -> None:
        ids = [s.id for s in SCENARIOS]
        self.assertEqual(len(ids), len(set(ids)))

    def test_each_has_at_least_one_gold(self) -> None:
        for s in SCENARIOS:
            self.assertGreater(len(s.gold_answer_substrings), 0, msg=s.id)

    def test_each_has_at_least_two_turns(self) -> None:
        for s in SCENARIOS:
            self.assertGreaterEqual(len(s.session_1_turns), 2, msg=s.id)

    def test_categories_distributed(self) -> None:
        cats = {s.category for s in SCENARIOS}
        # At least 5 different categories so we can break down per-category.
        self.assertGreaterEqual(len(cats), 5)


class TestScenarioToUniverse(unittest.TestCase):
    def test_wraps_turns_as_one_session(self) -> None:
        u = scenario_to_universe(SAMPLE)
        self.assertEqual(len(u.sessions), 1)
        self.assertEqual(u.query, SAMPLE.session_2_query)
        self.assertEqual(u.forbidden, SAMPLE.forbidden_substrings)


if __name__ == "__main__":
    unittest.main()
