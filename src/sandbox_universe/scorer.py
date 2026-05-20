"""Deterministic 9-component scorer for Sandbox Universe v0.

This module is intentionally substring-matching and easy to audit. See DESIGN.md
for why we did NOT use an LLM judge.

NOTE: v0 scorer is FROZEN. Bug fixes do not ship as patches — they ship as a v1
scorer that re-runs all reports. See CONTRIBUTING.md.

Extraction from `aeonik_ingrain/evals/sandbox_universe.py` happens in a
follow-up commit (split task #9). This file exposes the public surface so other
modules can import it; implementations are stubs until the extraction lands.
"""

from __future__ import annotations

from dataclasses import dataclass

from sandbox_universe.types import SandboxUniverse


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


def score_lane_output(universe: SandboxUniverse, raw_output: str) -> ComponentScores:
    """Score a single (universe, raw_output) pair against the 9 components.

    Pure function. Deterministic. No I/O. Same inputs always produce same outputs.

    Implementation lands in split task #9 (extraction from
    aeonik_ingrain.evals.sandbox_universe). The scoring logic is the literal
    move of `_score_universe` and helpers from that file — no semantic changes.
    """
    raise NotImplementedError(
        "scorer extraction pending — see split task #9 in docs/sandbox-universe-split-spec.md"
    )


__all__ = ["ComponentScores", "COMPONENT_MAX", "UNIVERSE_MAX", "score_lane_output"]
