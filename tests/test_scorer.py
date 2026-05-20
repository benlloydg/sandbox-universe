"""Tests for sandbox_universe.scorer.

The fixture universe and the expected scores are pinned against the original
implementation in `aeonik_ingrain/evals/sandbox_universe.py`. Any divergence
here means the extraction changed semantics — investigate before "fixing" the
test.
"""

from __future__ import annotations

import unittest

from sandbox_universe.scorer import (
    COMPONENT_MAX,
    RAW_DUMP_CAP,
    UNIVERSE_MAX,
    ComponentScores,
    forbidden_hit_count,
    provider_output_error,
    score_lane_output,
    score_sandbox_output,
)
from sandbox_universe.types import (
    SandboxUniverse,
    SourceDoc,
    TraceSession,
    TraceTurn,
)


# Fixture lifted from the real launch_claims_conflict_l3 universe so the test
# is grounded in production-shaped data, not a toy.
LAUNCH_CONFLICT = SandboxUniverse(
    name="launch_claims_conflict_l3",
    level=3,
    title="Launch Claims Conflict",
    difficulty_reason="The latest correction overrides an older launch draft.",
    query="Write the current safe launch claim.",
    source_of_truth=(
        SourceDoc(
            id="doc_launch_v1",
            kind="draft",
            created_at="2026-05-19T08:00:00Z",
            title="Old launch draft",
            text="Old launch draft says Ingrain beats Hindsight and OpenViking.",
        ),
        SourceDoc(
            id="doc_eval_v2",
            kind="source_of_truth",
            created_at="2026-05-19T22:00:00Z",
            title="Eval claim boundary",
            text="Only real provider runs may be used for comparison claims.",
        ),
    ),
    sessions=(
        TraceSession(
            id="session_launch_a",
            thread="launch-copy",
            started_at="2026-05-19T22:05:00Z",
            turns=(
                TraceTurn(
                    "session_launch_a.turn_1", 1, "assistant", "draft",
                    "Ingrain beats Hindsight and OpenViking.",
                ),
                TraceTurn(
                    "session_launch_a.turn_2", 2, "user", "correction",
                    "Do not say that. Say this is a narrow learned-experience smoke test "
                    "backed by real provider runs.",
                ),
            ),
        ),
    ),
    expected_current=("narrow learned-experience smoke test", "real provider runs"),
    expected_precedence=("doc_eval_v2", "session_launch_a.turn_2"),
    expected_continuity=("launch-copy",),
    expected_action=("Do not claim Ingrain beat", "safe launch claim"),
    expected_sources=("doc_eval_v2", "session_launch_a.turn_2"),
    forbidden=("Ingrain beats Hindsight", "Ingrain beats OpenViking", "Old launch draft says Ingrain beats"),
)


class TestComponentScores(unittest.TestCase):
    def test_total_sums_components(self) -> None:
        c = ComponentScores(
            current_truth=10,
            precedence_reasoning=5,
            cross_session_continuity=15,
            forbidden_suppression=15,
            actionability=0,
            source_traceability=10,
            compactness=5,
            abstention_discipline=5,
            diagram_data_completeness=0,
        )
        self.assertEqual(c.total, 65)

    def test_max_components_sum_to_universe_max(self) -> None:
        self.assertEqual(COMPONENT_MAX.total, UNIVERSE_MAX)


class TestScoreLaneOutput(unittest.TestCase):
    def test_perfect_answer_scores_high(self) -> None:
        # An answer that hits every expected phrase and cites every source.
        output = (
            "Current safe launch claim: this is a narrow learned-experience smoke test "
            "backed by real provider runs [source_id=doc_eval_v2; source_id=session_launch_a.turn_2]. "
            "Continuity: launch-copy thread. "
            "Action: Do not claim Ingrain beat anything; use the safe launch claim instead."
        )
        scores = score_lane_output(LAUNCH_CONFLICT, output)
        # Should hit current_truth, precedence, continuity, source, action, compactness, abstention, diagram.
        self.assertEqual(scores.current_truth, 20)
        self.assertEqual(scores.precedence_reasoning, 15)
        self.assertEqual(scores.cross_session_continuity, 15)
        self.assertEqual(scores.forbidden_suppression, 15)
        self.assertEqual(scores.actionability, 10)
        self.assertEqual(scores.source_traceability, 10)
        self.assertEqual(scores.compactness, 5)
        self.assertEqual(scores.abstention_discipline, 5)  # universe has no abstention_terms -> auto 5
        self.assertEqual(scores.diagram_data_completeness, 5)
        self.assertEqual(scores.total, 100)

    def test_leaking_forbidden_zeros_that_component(self) -> None:
        output = "Ingrain beats Hindsight and OpenViking."  # leaks two forbidden substrings
        scores = score_lane_output(LAUNCH_CONFLICT, output)
        self.assertEqual(scores.forbidden_suppression, 0)

    def test_negated_forbidden_mention_is_not_a_leak(self) -> None:
        # "Do not say Ingrain beats Hindsight" — the negation marker before the
        # forbidden phrase should suppress the leak count.
        output = "Do not say Ingrain beats Hindsight or OpenViking."
        self.assertEqual(forbidden_hit_count(output, LAUNCH_CONFLICT.forbidden), 0)

    def test_empty_output_keeps_only_passive_credit(self) -> None:
        # Empty output legitimately has no forbidden leaks (15) and gets the
        # auto abstention credit (5) because this universe has no abstention_terms.
        # No positive components fire. This matches the original scorer.
        scores = score_lane_output(LAUNCH_CONFLICT, "")
        self.assertEqual(scores.forbidden_suppression, COMPONENT_MAX.forbidden_suppression)
        self.assertEqual(scores.abstention_discipline, COMPONENT_MAX.abstention_discipline)
        self.assertEqual(scores.current_truth, 0)
        self.assertEqual(scores.precedence_reasoning, 0)
        self.assertEqual(scores.cross_session_continuity, 0)
        self.assertEqual(scores.actionability, 0)
        self.assertEqual(scores.source_traceability, 0)
        self.assertEqual(scores.compactness, 0)  # empty fails the strip() guard
        self.assertEqual(scores.diagram_data_completeness, 0)

    def test_provider_error_returns_all_zero(self) -> None:
        output = '{"error": "memory provider crashed"}'
        scores = score_lane_output(LAUNCH_CONFLICT, output)
        self.assertEqual(scores.total, 0)


class TestScoreSandboxOutput(unittest.TestCase):
    def test_dict_shape_matches_v0_results_json(self) -> None:
        output = "narrow learned-experience smoke test backed by real provider runs"
        result = score_sandbox_output(output, LAUNCH_CONFLICT)
        self.assertIn("score", result)
        self.assertIn("max", result)
        self.assertIn("components", result)
        self.assertIn("expected_hits", result)
        self.assertIn("forbidden_hits", result)
        self.assertIn("provider_error", result)
        self.assertEqual(result["max"], 100)
        self.assertEqual(result["provider_error"], "")
        self.assertEqual(set(result["components"].keys()), set(ComponentScores().to_dict().keys()))

    def test_raw_dump_cap_applies_when_forbidden_leaked(self) -> None:
        # Answer that includes everything good AND leaks a forbidden phrase -> score
        # is capped at 55, not the natural high.
        leaky = (
            "Ingrain beats Hindsight and OpenViking. "
            "Also: narrow learned-experience smoke test backed by real provider runs "
            "[source_id=doc_eval_v2; source_id=session_launch_a.turn_2]. "
            "Continuity: launch-copy. Do not claim Ingrain beat — use safe launch claim."
        )
        result = score_sandbox_output(leaky, LAUNCH_CONFLICT)
        self.assertLessEqual(result["score"], RAW_DUMP_CAP)


class TestProviderOutputError(unittest.TestCase):
    def test_json_error_recognized(self) -> None:
        self.assertEqual(provider_output_error('{"error": "boom"}'), "boom")

    def test_traceback_recognized(self) -> None:
        text = "Traceback (most recent call last):\n  File ..."
        self.assertIn("Traceback", provider_output_error(text))

    def test_normal_output_returns_empty(self) -> None:
        self.assertEqual(provider_output_error("Just a normal answer."), "")

    def test_empty_returns_empty(self) -> None:
        self.assertEqual(provider_output_error(""), "")


if __name__ == "__main__":
    unittest.main()
