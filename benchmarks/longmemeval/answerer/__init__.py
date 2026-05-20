"""Answerer abstraction for LongMemEval.

The benchmarks/longmemeval lane returns *compiled context*, not an answer.
LongMemEval scores answers against gold strings. So between the lane and the
scorer we need an answer-generation step.

Three backends:

- `claude_code`: shells out to the local `claude --print` binary. Uses the
  user's existing Claude Code subscription/login — no API key required.
  Slower per call (CLI startup overhead) but free in dollar terms.
- `anthropic`: direct Anthropic Messages API call. Requires
  ANTHROPIC_API_KEY. Fast.
- `passthrough`: returns the lane's raw output unchanged. Use for sanity
  checks; will mostly score zero on LongMemEval.

Each backend implements a single function:

    answer(*, context: str, question: str) -> str
"""

from __future__ import annotations

from benchmarks.longmemeval.answerer.claude_code import answer as claude_code_answer
from benchmarks.longmemeval.answerer.passthrough import answer as passthrough_answer

ANSWERERS = {
    "claude-code": claude_code_answer,
    "passthrough": passthrough_answer,
}


def get_answerer(name: str):
    if name not in ANSWERERS:
        raise ValueError(
            f"Unknown answerer {name!r}. Available: {sorted(ANSWERERS)}"
        )
    return ANSWERERS[name]


__all__ = ["ANSWERERS", "get_answerer"]
