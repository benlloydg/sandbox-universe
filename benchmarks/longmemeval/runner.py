"""Run a Sandbox Universe LaneAdapter against LongMemEval questions.

The bridge between Sandbox Universe's LaneAdapter protocol (universe ->
answer) and LongMemEval (question + haystack -> answer). We synthesize a
SandboxUniverse-shaped wrapper around each LongMemEval question so the lane
gets the same kind of input it sees on Sandbox Universe, then score the
answer against LongMemEval's reference answer using the configured mode.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from sandbox_universe.lanes import LaneAdapter
from sandbox_universe.types import SandboxUniverse, SourceDoc, TraceSession, TraceTurn

from benchmarks.longmemeval.loader import LongMemEvalQuestion
from benchmarks.longmemeval.scorer import LlmJudge, LongMemEvalResult, score_question


@dataclass(frozen=True)
class LongMemEvalRun:
    lane_name: str
    mode: str
    created_at: str
    results: list[LongMemEvalResult]
    summary: dict


def question_to_universe(question: LongMemEvalQuestion) -> SandboxUniverse:
    """Wrap a LongMemEval question as a SandboxUniverse.

    LongMemEval haystack sessions are turned into SandboxUniverse sessions.
    The 'expected_*' fields are set conservatively — we use the LongMemEval
    answer as `expected_current` so the Sandbox Universe scorer would still
    technically be runnable, but we DO NOT use that scorer for the
    cross-benchmark comparison. The LongMemEval scorer in `scorer.py` is the
    authoritative one for this benchmark.
    """
    haystack = question.haystack or []
    sessions = []
    for s_idx, session in enumerate(haystack):
        turns_in = session.get("turns") or session.get("messages") or []
        turns = tuple(
            TraceTurn(
                id=f"lme_{question.question_id}_s{s_idx}_t{t_idx}",
                turn=t_idx + 1,
                actor=str(turn.get("role") or turn.get("actor") or "user"),
                kind="chat",
                text=str(turn.get("content") or turn.get("text") or ""),
            )
            for t_idx, turn in enumerate(turns_in)
        )
        if turns:
            sessions.append(
                TraceSession(
                    id=f"lme_{question.question_id}_s{s_idx}",
                    thread=str(session.get("session_id") or f"session_{s_idx}"),
                    started_at=str(session.get("started_at") or "1970-01-01T00:00:00Z"),
                    turns=turns,
                )
            )

    return SandboxUniverse(
        name=f"longmemeval_{question.question_id}",
        level=0,  # not part of v0 levels
        title=f"LongMemEval {question.question_type}",
        difficulty_reason=question.question_type,
        query=question.question,
        source_of_truth=(
            SourceDoc(
                id=f"lme_{question.question_id}_ref",
                kind="reference_answer",
                created_at="1970-01-01T00:00:00Z",
                title="Reference answer (held out)",
                text="(reference answer is not exposed to the lane)",
            ),
        ),
        sessions=tuple(sessions),
        expected_current=(question.answer,),
        expected_precedence=(),
        expected_continuity=(),
        expected_action=(),
        expected_sources=(),
        forbidden=(),
    )


def run_lane_against_longmemeval(
    lane: LaneAdapter,
    questions: Iterable[LongMemEvalQuestion],
    output_dir: Path,
    *,
    mode: str = "exact",
    judge: LlmJudge | None = None,
) -> LongMemEvalRun:
    """Run a lane against a stream of LongMemEval questions.

    Writes per-question raw outputs and a summary JSON to `output_dir`.
    Streams through `questions` so the full dataset isn't loaded at once.
    """
    output_dir = Path(output_dir).resolve()
    raw_dir = output_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    # Probe once.
    probe = lane.probe()
    results: list[LongMemEvalResult] = []
    type_totals: dict[str, list[float]] = {}

    for q in questions:
        universe = question_to_universe(q)
        workdir = raw_dir / q.question_id
        workdir.mkdir(parents=True, exist_ok=True)
        lane_result = lane.run(universe, workdir)
        raw_path = raw_dir / f"{q.question_id}.txt"
        raw_path.write_text(lane_result.raw_output or "", encoding="utf-8")

        score, reason = score_question(
            question=q.question,
            expected=q.answer,
            prediction=lane_result.raw_output or "",
            mode=mode,
            judge=judge,
        )
        results.append(
            LongMemEvalResult(
                question_id=q.question_id,
                question_type=q.question_type,
                score=score,
                reason=reason,
                raw_prediction=lane_result.raw_output or "",
                expected=q.answer,
            )
        )
        type_totals.setdefault(q.question_type, []).append(score)

    summary = {
        "lane": lane.name,
        "mode": mode,
        "probe": probe,
        "n": len(results),
        "mean_score": sum(r.score for r in results) / len(results) if results else 0.0,
        "by_type": {
            t: {
                "n": len(scores),
                "mean": sum(scores) / len(scores) if scores else 0.0,
            }
            for t, scores in sorted(type_totals.items())
        },
    }

    run = LongMemEvalRun(
        lane_name=lane.name,
        mode=mode,
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        results=results,
        summary=summary,
    )

    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (output_dir / "results.jsonl").write_text(
        "\n".join(json.dumps(asdict(r), sort_keys=True) for r in results) + "\n",
        encoding="utf-8",
    )
    return run


__all__ = ["LongMemEvalRun", "question_to_universe", "run_lane_against_longmemeval"]
