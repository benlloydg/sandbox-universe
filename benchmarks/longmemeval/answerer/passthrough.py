"""Passthrough answerer: returns the lane's compiled context unchanged.

Useful only for sanity checks — the LongMemEval scorer will mostly score
zero against compiled context that isn't already an answer.
"""

from __future__ import annotations


def answer(*, context: str, question: str) -> str:
    return context or "I don't know."


__all__ = ["answer"]
