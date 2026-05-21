"""Run a Sandbox Universe LaneAdapter against the CarryForward scenarios.

Pipeline per scenario:
    1. Wrap the scenario as a SandboxUniverse: session-1 turns become a single
       session; the session-2 query becomes the universe's query.
    2. Lane.run(universe) -> compiled context (the lane's "what should I
       remember from session 1?" output).
    3. Answerer(context + query) -> answer string.
    4. Score with two components:
       - gold: 1.0 if any gold_answer_substring appears in the answer (case-
         insensitive). Otherwise the Jaccard overlap of word tokens.
       - forbidden_penalty: -1.0 if any forbidden_substring appears
         unnegated in the answer. Else 0.

       final_score = max(0, gold + forbidden_penalty)

       So leaking a forbidden phrase zeros the score even if the gold phrase
       also appears.

We reuse benchmarks.longmemeval.answerer for the answer-generation step.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from sandbox_universe.lanes import LaneAdapter
from sandbox_universe.types import SandboxUniverse, SourceDoc, TraceSession, TraceTurn

from benchmarks.carryforward.scenarios import CarryForwardScenario
from benchmarks.longmemeval.answerer import get_answerer


@dataclass(frozen=True)
class CarryForwardResult:
    scenario_id: str
    category: str
    rule: str
    score: float           # final
    gold_score: float
    forbidden_hit: bool
    prediction: str
    reason: str


@dataclass(frozen=True)
class CarryForwardRun:
    lane_name: str
    answerer: str
    created_at: str
    results: list[CarryForwardResult]
    summary: dict


def scenario_to_universe(s: CarryForwardScenario) -> SandboxUniverse:
    """Wrap a scenario as a SandboxUniverse so the existing LaneAdapter contract works.

    The session-1 turns become one TraceSession. The session-2 query becomes
    the universe's query. We populate expected_current with the gold
    substrings so the universe is also (incidentally) scoreable by the v0
    Sandbox Universe scorer, though we use our own scoring here.
    """
    turns = tuple(
        TraceTurn(
            id=f"cf_{s.id}_t{i}",
            turn=i + 1,
            actor=t.actor,
            kind="chat",
            text=t.text,
        )
        for i, t in enumerate(s.session_1_turns)
    )
    sessions = (
        TraceSession(
            id=f"cf_{s.id}_session_1",
            thread=f"carryforward-{s.category}",
            started_at="2026-01-01T00:00:00Z",
            turns=turns,
        ),
    )
    return SandboxUniverse(
        name=f"cf_{s.id}",
        level=0,
        title=s.rule[:60],
        difficulty_reason=s.rule,
        query=s.session_2_query,
        source_of_truth=(
            SourceDoc(
                id=f"cf_{s.id}_meta",
                kind="metadata",
                created_at="2026-01-01T00:00:00Z",
                title="Carry-forward scenario metadata",
                text=f"rule: {s.rule}",
            ),
        ),
        sessions=sessions,
        expected_current=s.gold_answer_substrings,
        expected_precedence=(),
        expected_continuity=(),
        expected_action=(),
        expected_sources=(),
        forbidden=s.forbidden_substrings,
    )


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 2}


NEGATION_MARKERS = ("do not", "don't", "never", "not ", "no ")


def _forbidden_hit(answer: str, forbidden: tuple[str, ...]) -> bool:
    """True if any forbidden substring appears WITHOUT being preceded by a
    negation marker within ~80 chars. Mirrors the Sandbox Universe scorer
    behavior so 'never push' isn't read as a forbidden push leak."""
    lower = (answer or "").lower()
    for phrase in forbidden:
        target = phrase.lower()
        start = 0
        while True:
            idx = lower.find(target, start)
            if idx < 0:
                break
            window = lower[max(0, idx - 80) : idx]
            if not any(m in window for m in NEGATION_MARKERS):
                return True
            start = idx + len(target)
    return False


def score_scenario(scenario: CarryForwardScenario, answer: str) -> tuple[float, float, bool, str]:
    """Return (final_score, gold_score, forbidden_hit, reason)."""
    lower = (answer or "").lower().strip()

    # Gold scoring: bidirectional substring on any gold phrase, falling back
    # to Jaccard over the union of gold tokens.
    gold_score = 0.0
    gold_reason = ""
    for gold in scenario.gold_answer_substrings:
        gold_lower = gold.lower()
        if not gold_lower:
            continue
        # Bidirectional substring with the same 3-char minimum guard as the
        # LongMemEval scorer.
        shorter = lower if len(lower) <= len(gold_lower) else gold_lower
        if len(shorter) >= 3 and "i don't know" not in shorter:
            if gold_lower in lower or lower in gold_lower:
                gold_score = 1.0
                gold_reason = f"substring match on {gold!r}"
                break

    if gold_score == 0.0:
        # Fallback: Jaccard over all gold tokens combined
        gold_tokens: set[str] = set()
        for gold in scenario.gold_answer_substrings:
            gold_tokens |= _tokenize(gold)
        ans_tokens = _tokenize(lower)
        union = gold_tokens | ans_tokens
        if union:
            gold_score = len(gold_tokens & ans_tokens) / len(union)
            gold_reason = f"jaccard {gold_score:.2f}"

    forbidden_hit = _forbidden_hit(answer, scenario.forbidden_substrings)
    final = gold_score - (1.0 if forbidden_hit else 0.0)
    final = max(0.0, final)

    reason_parts = [gold_reason or "no gold"]
    if forbidden_hit:
        reason_parts.append("FORBIDDEN_LEAK")
    return final, gold_score, forbidden_hit, "; ".join(reason_parts)


def run_lane_against_carryforward(
    lane: LaneAdapter,
    scenarios: Iterable[CarryForwardScenario],
    output_dir: Path,
    *,
    answerer: str = "claude-code",
    answerer_model: str = "sonnet",
) -> CarryForwardRun:
    """Run a lane across CarryForward scenarios; write per-scenario evidence
    and a summary JSON.

    Pipeline mirrors benchmarks/longmemeval/runner. Same answerer protocol so
    we get apples-to-apples comparisons across both benchmarks."""
    output_dir = Path(output_dir).resolve()
    raw_dir = output_dir / "raw"
    answers_dir = output_dir / "answers"
    raw_dir.mkdir(parents=True, exist_ok=True)
    answers_dir.mkdir(parents=True, exist_ok=True)

    answer_fn = get_answerer(answerer)
    probe = lane.probe()

    results: list[CarryForwardResult] = []
    by_category: dict[str, list[float]] = {}
    forbidden_leaks: list[str] = []

    for scenario in scenarios:
        universe = scenario_to_universe(scenario)
        workdir = raw_dir / scenario.id
        workdir.mkdir(parents=True, exist_ok=True)
        lane_result = lane.run(universe, workdir)
        context = lane_result.raw_output or ""
        (raw_dir / f"{scenario.id}.txt").write_text(context, encoding="utf-8")

        if answerer == "claude-code":
            prediction = answer_fn(context=context, question=scenario.session_2_query, model=answerer_model)
        else:
            prediction = answer_fn(context=context, question=scenario.session_2_query)
        (answers_dir / f"{scenario.id}.txt").write_text(prediction, encoding="utf-8")

        final, gold, forbidden, reason = score_scenario(scenario, prediction)
        results.append(CarryForwardResult(
            scenario_id=scenario.id,
            category=scenario.category,
            rule=scenario.rule,
            score=final,
            gold_score=gold,
            forbidden_hit=forbidden,
            prediction=prediction,
            reason=reason,
        ))
        by_category.setdefault(scenario.category, []).append(final)
        if forbidden:
            forbidden_leaks.append(scenario.id)

    summary = {
        "lane": lane.name,
        "answerer": answerer,
        "answerer_model": answerer_model if answerer == "claude-code" else None,
        "probe": probe,
        "n": len(results),
        "mean_score": sum(r.score for r in results) / len(results) if results else 0.0,
        "mean_gold_score": sum(r.gold_score for r in results) / len(results) if results else 0.0,
        "forbidden_leak_count": len(forbidden_leaks),
        "forbidden_leak_rate": len(forbidden_leaks) / len(results) if results else 0.0,
        "forbidden_leaks": forbidden_leaks,
        "by_category": {
            cat: {"n": len(scores), "mean": sum(scores) / len(scores) if scores else 0.0}
            for cat, scores in sorted(by_category.items())
        },
    }

    run = CarryForwardRun(
        lane_name=lane.name,
        answerer=answerer,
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


__all__ = ["CarryForwardResult", "CarryForwardRun", "run_lane_against_carryforward", "scenario_to_universe", "score_scenario"]
