"""Tests for the LongMemEval adapter using a 3-question fixture.

The fixture lives at tests/fixtures/longmemeval_mini.jsonl. It's deliberately
small and synthetic — meant to exercise the harness end-to-end, not to score
real systems. Real LongMemEval runs against the published dataset.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult

from benchmarks.longmemeval.loader import filter_by_type, iter_questions
from benchmarks.longmemeval.runner import question_to_universe, run_lane_against_longmemeval
from benchmarks.longmemeval.scorer import score_exact, score_question


FIXTURE = Path(__file__).parent / "fixtures" / "longmemeval_mini.jsonl"


# Lane that answers correctly when the answer appears verbatim in the haystack.
class CheatingLane:
    name = "cheating-stub"

    def probe(self) -> dict[str, Any]:
        return {"installed": True}

    def run(self, universe, workdir):
        # Cheat: emit the haystack text directly. Lets us verify the scorer fires.
        text = " ".join(turn.text for s in universe.sessions for turn in s.turns)
        return LaneResult(raw_output=text)


# Lane that always says "I don't know" — never matches expected answers.
class IgnorantLane:
    name = "ignorant-stub"

    def probe(self) -> dict[str, Any]:
        return {"installed": True}

    def run(self, universe, workdir):
        return LaneResult(raw_output="I don't know.")


class TestLoader(unittest.TestCase):
    def test_loads_all_questions(self) -> None:
        qs = list(iter_questions(FIXTURE))
        self.assertEqual(len(qs), 3)
        self.assertEqual(qs[0].question_id, "q1")
        self.assertEqual(qs[0].answer, "3pm")
        self.assertEqual(qs[2].question_type, "temporal-reasoning")

    def test_filter_by_type(self) -> None:
        qs = list(filter_by_type(iter_questions(FIXTURE), ["multi-session"]))
        self.assertEqual(len(qs), 1)
        self.assertEqual(qs[0].question_id, "q2")

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(FileNotFoundError):
            list(iter_questions(FIXTURE.parent / "does-not-exist.jsonl"))


class TestScorer(unittest.TestCase):
    def test_exact_substring_match_perfect(self) -> None:
        score, reason = score_exact(question="when?", expected="3pm", prediction="She'll arrive at 3pm.")
        self.assertEqual(score, 1.0)
        self.assertIn("substring", reason)

    def test_exact_no_match_falls_back_to_jaccard(self) -> None:
        score, _ = score_exact(question="?", expected="hello world", prediction="goodbye moon")
        self.assertEqual(score, 0.0)

    def test_empty_expected_returns_zero(self) -> None:
        score, _ = score_exact(question="?", expected="", prediction="anything")
        self.assertEqual(score, 0.0)

    def test_score_question_unknown_mode_raises(self) -> None:
        with self.assertRaises(ValueError):
            score_question(question="?", expected="x", prediction="x", mode="banana")

    def test_score_question_llm_mode_requires_judge(self) -> None:
        with self.assertRaises(ValueError):
            score_question(question="?", expected="x", prediction="x", mode="llm")


class TestQuestionToUniverse(unittest.TestCase):
    def test_wraps_haystack_as_sessions(self) -> None:
        q = next(iter_questions(FIXTURE))
        u = question_to_universe(q)
        self.assertEqual(u.name, f"longmemeval_{q.question_id}")
        self.assertEqual(u.query, q.question)
        self.assertGreater(len(u.sessions), 0)
        self.assertEqual(u.sessions[0].turns[0].text, "Alice texted that she'll be here at 3pm.")
        self.assertEqual(u.expected_current, (q.answer,))


class TestRunner(unittest.TestCase):
    def test_cheating_lane_scores_high(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run = run_lane_against_longmemeval(
                lane=CheatingLane(),
                questions=iter_questions(FIXTURE),
                output_dir=out,
                mode="exact",
            )
            self.assertEqual(run.summary["n"], 3)
            self.assertGreater(run.summary["mean_score"], 0.5)
            # All three questions have their answer verbatim in the haystack.
            for r in run.results:
                self.assertEqual(r.score, 1.0, msg=f"{r.question_id} {r.reason}")

    def test_ignorant_lane_scores_zero(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run = run_lane_against_longmemeval(
                lane=IgnorantLane(),
                questions=iter_questions(FIXTURE),
                output_dir=out,
                mode="exact",
            )
            for r in run.results:
                self.assertEqual(r.score, 0.0, msg=f"{r.question_id} {r.reason}")

    def test_summary_and_results_written(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            run_lane_against_longmemeval(
                lane=CheatingLane(),
                questions=iter_questions(FIXTURE),
                output_dir=out,
                mode="exact",
            )
            self.assertTrue((out / "summary.json").exists())
            self.assertTrue((out / "results.jsonl").exists())
            summary = json.loads((out / "summary.json").read_text())
            self.assertIn("by_type", summary)
            self.assertIn("single-session-user", summary["by_type"])
            # Per-question raw outputs land under raw/.
            self.assertTrue((out / "raw" / "q1.txt").exists())


if __name__ == "__main__":
    unittest.main()
