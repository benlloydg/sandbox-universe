"""Tests for report and run artifact validation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from sandbox_universe.lanes import LaneResult
from sandbox_universe.runner import run_benchmark
from sandbox_universe.universes import UNIVERSES
from sandbox_universe.verification import validate_run_dir, verify_reports


class StubLane:
    name = "stub"

    def probe(self) -> dict[str, Any]:
        return {"installed": True}

    def run(self, universe: Any, workdir: Path) -> LaneResult:
        return LaneResult(raw_output="stub answer", command_log=[{"command": ["stub"], "exit": 0}])


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row, sort_keys=True) for row in rows) + "\n", encoding="utf-8")


def _write_text(path: Path, text: str = "evidence") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class TestSummaryJsonlValidation(unittest.TestCase):
    def test_valid_longmemeval_shape_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "longmemeval" / "lane-a"
            rows = [
                {"question_id": "q1", "question_type": "multi-session", "score": 1.0},
                {"question_id": "q2", "question_type": "multi-session", "score": 0.5},
            ]
            _write_json(
                run_dir / "summary.json",
                {
                    "lane": "lane-a",
                    "n": 2,
                    "mean_score": 0.75,
                    "by_type": {"multi-session": {"n": 2, "mean": 0.75}},
                },
            )
            _write_jsonl(run_dir / "results.jsonl", rows)
            for row in rows:
                _write_text(run_dir / "raw" / f"{row['question_id']}.txt")
                _write_text(run_dir / "answers" / f"{row['question_id']}.txt")

            summary = validate_run_dir(run_dir, lane="lane-a")

            self.assertTrue(summary.ok, msg=[i.format() for i in summary.issues])

    def test_missing_answer_file_is_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp)
            rows = [{"scenario_id": "cf_one", "category": "process_rule", "score": 1.0}]
            _write_json(
                run_dir / "summary.json",
                {
                    "lane": "lane-a",
                    "n": 1,
                    "mean_score": 1.0,
                    "by_category": {"process_rule": {"n": 1, "mean": 1.0}},
                },
            )
            _write_jsonl(run_dir / "results.jsonl", rows)
            _write_text(run_dir / "raw" / "cf_one.txt")

            summary = validate_run_dir(run_dir)

            self.assertFalse(summary.ok)
            self.assertTrue(any("missing answer evidence" in issue.message for issue in summary.errors))


class TestSandboxRunValidation(unittest.TestCase):
    def test_runner_output_passes_sandbox_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "run"
            run_benchmark(lanes=[StubLane()], universes=UNIVERSES[:2], output_dir=out)

            summary = validate_run_dir(out, lane="stub")

            self.assertTrue(summary.ok, msg=[i.format() for i in summary.issues])


class TestReportsValidation(unittest.TestCase):
    def test_index_must_reference_actual_summary_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = root / "reports"
            run_dir = reports / "longmemeval-x" / "lane-a"
            rows = [{"question_id": "q1", "question_type": "multi-session", "score": 1.0}]
            _write_json(
                run_dir / "summary.json",
                {
                    "lane": "lane-a",
                    "n": 1,
                    "mean_score": 1.0,
                    "by_type": {"multi-session": {"n": 1, "mean": 1.0}},
                },
            )
            _write_jsonl(run_dir / "results.jsonl", rows)
            _write_text(run_dir / "raw" / "q1.txt")
            _write_text(run_dir / "answers" / "q1.txt")
            _write_text(reports / "INDEX.md", "| Run dir | Lane | n | Mean |\n|---|---|---:|---:|\n")

            summary = verify_reports(reports, repo_root=root, include_docs=False)

            self.assertFalse(summary.ok)
            self.assertTrue(any("missing indexed run" in issue.message for issue in summary.errors))


if __name__ == "__main__":
    unittest.main()
