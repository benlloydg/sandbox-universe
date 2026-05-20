"""Trace data types for Sandbox Universe.

A universe is a structured trace: source documents, sessions of turns across
threads, expected/forbidden phrases for scoring, and supersession edges.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceDoc:
    """A source-of-truth document the trace references.

    `kind` is one of: draft, source_of_truth, roadmap, run_log, report,
    invalidated_report, supersession, plan, external_project. The scorer uses
    `kind` for precedence reasoning.
    """

    id: str
    kind: str
    created_at: str
    title: str
    text: str


@dataclass(frozen=True)
class TraceTurn:
    """One turn in a session: actor speaks, sets context, or logs a result.

    `turn` is the 1-based turn index within the session — used by the runner to
    sort turns deterministically and by the grapher to label nodes.
    """

    id: str
    turn: int
    actor: str
    kind: str
    text: str


@dataclass(frozen=True)
class TraceSession:
    """A sequence of turns within one thread."""

    id: str
    thread: str
    started_at: str
    turns: tuple[TraceTurn, ...]


@dataclass(frozen=True)
class SandboxUniverse:
    """One scenario the provider must answer.

    `expected_*` lists are substrings the answer should contain (positive
    signal). `forbidden` are substrings the answer must NOT contain (negative
    signal). `abstention_terms` reward explicit uncertainty under genuinely
    ambiguous traces. See DESIGN.md for the rationale on each.
    """

    name: str
    level: int
    title: str
    difficulty_reason: str
    query: str
    source_of_truth: tuple[SourceDoc, ...]
    sessions: tuple[TraceSession, ...]
    expected_current: tuple[str, ...]
    expected_precedence: tuple[str, ...]
    expected_continuity: tuple[str, ...]
    expected_action: tuple[str, ...]
    expected_sources: tuple[str, ...]
    forbidden: tuple[str, ...]
    abstention_terms: tuple[str, ...] = ()
    supersedes: tuple[tuple[str, str], ...] = ()
    max_chars: int = 9000


__all__ = ["SourceDoc", "TraceTurn", "TraceSession", "SandboxUniverse"]
