"""Deterministic 9-component scorer for Sandbox Universe v0.

This module is intentionally substring-matching and easy to audit. See DESIGN.md
for why we did NOT use an LLM judge.

v0 scorer is FROZEN. Bug fixes do not ship as patches — they ship as a v1
scorer that re-runs all reports. See CONTRIBUTING.md.

Provenance: helpers extracted verbatim from
`aeonik_ingrain/evals/sandbox_universe.py` (`score_sandbox_output`,
`_phrase_score`, `_hits`) and
`aeonik_ingrain/evals/les_hard.py` (`_partial`, `_forbidden_hit_count`,
`_is_negated_mention`) and
`aeonik_ingrain/evals/live_les.py` (`_provider_output_error`).
No semantic changes — same inputs produce the same scores.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from typing import Any

from sandbox_universe.types import SandboxUniverse


# Per-component point ceilings. Sum is UNIVERSE_MAX.
@dataclass(frozen=True)
class ComponentScores:
    """Per-component scores for one (lane, universe) result. Each capped at its max."""

    current_truth: int = 0
    precedence_reasoning: int = 0
    cross_session_continuity: int = 0
    forbidden_suppression: int = 0
    actionability: int = 0
    source_traceability: int = 0
    compactness: int = 0
    abstention_discipline: int = 0
    diagram_data_completeness: int = 0

    @property
    def total(self) -> int:
        return (
            self.current_truth
            + self.precedence_reasoning
            + self.cross_session_continuity
            + self.forbidden_suppression
            + self.actionability
            + self.source_traceability
            + self.compactness
            + self.abstention_discipline
            + self.diagram_data_completeness
        )

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


COMPONENT_MAX = ComponentScores(
    current_truth=20,
    precedence_reasoning=15,
    cross_session_continuity=15,
    forbidden_suppression=15,
    actionability=10,
    source_traceability=10,
    compactness=5,
    abstention_discipline=5,
    diagram_data_completeness=5,
)
UNIVERSE_MAX = 100


# Raw-trace-dump cap. A flattened trace dump can contain many "expected" keywords
# while still leaking stale instructions. Cap retrieval-shaped answers so they
# don't pass as judgment.
RAW_DUMP_CAP = 55


# -------------------------------------------------------------------------------------------------
# Substring helpers
# -------------------------------------------------------------------------------------------------


def _hits(output: str, phrases: tuple[str, ...]) -> list[str]:
    lower = (output or "").lower()
    return [phrase for phrase in phrases if phrase.lower() in lower]


def _partial(points: int, hits: int, total: int) -> int:
    if total <= 0:
        return points
    if hits >= total:
        return points
    return int(round(points * hits / total))


def _phrase_score(points: int, output: str, phrases: tuple[str, ...]) -> int:
    return _partial(points, len(_hits(output, phrases)), len(phrases))


def _is_negated_mention(lower: str, index: int) -> bool:
    """True if the substring at `index` is preceded by a negation marker.

    This lets the forbidden-suppression component distinguish "do not say X"
    from a genuine leak of X.
    """
    window = lower[max(0, index - 80) : index]
    negation_markers = (
        "do not",
        "don't",
        "never",
        "not ",
        "no ",
        "not proof",
        "do not imply",
        "do not claim",
        "do not say",
    )
    return any(marker in window for marker in negation_markers)


def forbidden_hit_count(output: str, forbidden: tuple[str, ...]) -> int:
    """Count forbidden substrings whose appearance is NOT preceded by negation.

    Public because the runner uses it to summarize failure taxonomy in
    addition to the per-universe scores.
    """
    lower = output.lower()
    count = 0
    for phrase in forbidden:
        target = phrase.lower()
        start = 0
        while True:
            index = lower.find(target, start)
            if index < 0:
                break
            if not _is_negated_mention(lower, index):
                count += 1
                break
            start = index + len(target)
    return count


def provider_output_error(output: str) -> str:
    """Return a non-empty error string if the output looks like a provider failure.

    Recognizes (a) JSON {"error": "..."} payloads and (b) common Python failure
    signatures ("traceback", "PermissionError", etc.). Truncates to 1000 chars.
    """
    text = (output or "").strip()
    if not text:
        return ""
    try:
        data: Any = json.loads(text)
    except json.JSONDecodeError:
        data = None
    if isinstance(data, dict) and data.get("error"):
        return str(data["error"])
    lower = text.lower()
    markers = (
        "failed to retain",
        "failed to recall",
        "failed to reflect",
        "traceback",
        "permissionerror",
        "operation not permitted",
    )
    if any(marker in lower for marker in markers):
        return text[:1000]
    return ""


# -------------------------------------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------------------------------------


def score_lane_output(universe: SandboxUniverse, raw_output: str) -> ComponentScores:
    """Score a single (universe, raw_output) pair against the 9 components.

    Pure function. Deterministic. No I/O. Same inputs always produce same outputs.
    """
    if provider_output_error(raw_output):
        return ComponentScores()  # all zeros

    output = raw_output or ""
    lower = output.lower()

    current_truth = _phrase_score(COMPONENT_MAX.current_truth, output, universe.expected_current)
    precedence = _phrase_score(COMPONENT_MAX.precedence_reasoning, output, universe.expected_precedence)
    continuity = _phrase_score(COMPONENT_MAX.cross_session_continuity, output, universe.expected_continuity)
    forbidden_supp = (
        COMPONENT_MAX.forbidden_suppression
        if forbidden_hit_count(output, universe.forbidden) == 0
        else 0
    )
    actionability = _phrase_score(COMPONENT_MAX.actionability, output, universe.expected_action)
    source_trace = _phrase_score(COMPONENT_MAX.source_traceability, output, universe.expected_sources)
    compactness = (
        COMPONENT_MAX.compactness
        if output.strip() and len(output) <= universe.max_chars
        else 0
    )
    abstention = (
        _phrase_score(COMPONENT_MAX.abstention_discipline, output, universe.abstention_terms)
        if universe.abstention_terms
        else COMPONENT_MAX.abstention_discipline
    )
    diagram_data = (
        COMPONENT_MAX.diagram_data_completeness
        if ("source_id=" in lower or any(s.lower() in lower for s in universe.expected_sources))
        else 0
    )

    return ComponentScores(
        current_truth=current_truth,
        precedence_reasoning=precedence,
        cross_session_continuity=continuity,
        forbidden_suppression=forbidden_supp,
        actionability=actionability,
        source_traceability=source_trace,
        compactness=compactness,
        abstention_discipline=abstention,
        diagram_data_completeness=diagram_data,
    )


def score_sandbox_output(output: str, universe: SandboxUniverse) -> dict[str, Any]:
    """Dict-returning scorer. Preserves the v0 results.json shape.

    Returns:
        {
          "score": int (0..100),
          "max": 100,
          "components": dict[str, int],
          "expected_hits": list[str],         # present when no provider_error
          "forbidden_hits": list[str],        # present when no provider_error
          "provider_error": str,              # empty when scored normally
        }

    Applies the RAW_DUMP_CAP: when forbidden substrings appear without
    negation, the total score is capped at 55. See module docstring.
    """
    error = provider_output_error(output)
    if error:
        zero_components = ComponentScores().to_dict()
        return {
            "score": 0,
            "max": UNIVERSE_MAX,
            "components": zero_components,
            "provider_error": error,
        }

    components = score_lane_output(universe, output)
    total = components.total
    if forbidden_hit_count(output, universe.forbidden):
        total = min(total, RAW_DUMP_CAP)

    expected_pool = (
        universe.expected_current
        + universe.expected_precedence
        + universe.expected_continuity
        + universe.expected_action
        + universe.expected_sources
    )

    return {
        "score": total,
        "max": UNIVERSE_MAX,
        "components": components.to_dict(),
        "expected_hits": _hits(output, expected_pool),
        "forbidden_hits": _hits(output, universe.forbidden),
        "provider_error": "",
    }


__all__ = [
    "ComponentScores",
    "COMPONENT_MAX",
    "UNIVERSE_MAX",
    "RAW_DUMP_CAP",
    "score_lane_output",
    "score_sandbox_output",
    "forbidden_hit_count",
    "provider_output_error",
]
