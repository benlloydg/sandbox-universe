"""Score LongMemEval answers.

LongMemEval's reference scorer uses an LLM judge for most question types and
exact-match for `temporal-reasoning`. We support two modes:

- `exact`: deterministic substring/exact-match scorer. Use for
  `temporal-reasoning` (or any time you want a reproducible-without-API-key
  score). Falls back to substring overlap for other types.
- `llm`: pluggable LLM judge. The judge is a callable the caller supplies —
  Anthropic/OpenAI/Vercel AI SDK adapters live outside this package so we
  don't pin a dependency. Sandbox Universe itself takes no opinion on which
  judge to use; we just provide the harness.

If you're running this for cross-validation against Sandbox Universe, prefer
`exact` for the deterministic guarantee. Use `llm` to match LongMemEval's
published scoring methodology.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol


@dataclass(frozen=True)
class LongMemEvalResult:
    question_id: str
    question_type: str
    score: float  # in [0, 1]
    reason: str
    raw_prediction: str
    expected: str


class LlmJudge(Protocol):
    """Signature for an LLM judge.

    Implementations should return a float in [0, 1] and a short reason string.
    A judge MUST be deterministic given temperature=0; pin the model + decoding
    params in the implementation so re-runs reproduce.
    """

    def __call__(self, *, question: str, expected: str, prediction: str) -> tuple[float, str]:
        ...


def score_exact(*, question: str, expected: str, prediction: str) -> tuple[float, str]:
    """Deterministic exact-match-with-substring-fallback scorer.

    - 1.0 if `expected` appears verbatim in `prediction` (case-insensitive).
    - Otherwise, the Jaccard overlap of unique word tokens, in [0, 1].

    Substring overlap is a weak signal — meant as a reproducible floor, not a
    judgment of correctness. Use `llm` mode for the published methodology.
    """
    # LongMemEval answers are mostly strings but occasionally ints (e.g.
    # "30 days" stored as 30). Coerce both sides defensively.
    prediction = str(prediction) if prediction is not None else ""
    expected = str(expected) if expected is not None else ""
    pred_lower = prediction.lower()
    expected_lower = expected.lower()
    if expected_lower and expected_lower in pred_lower:
        return 1.0, "exact substring match"

    pred_tokens = set(_tokenize(pred_lower))
    exp_tokens = set(_tokenize(expected_lower))
    if not exp_tokens:
        return 0.0, "empty expected"
    union = pred_tokens | exp_tokens
    if not union:
        return 0.0, "empty union"
    jaccard = len(pred_tokens & exp_tokens) / len(union)
    return jaccard, f"jaccard {jaccard:.2f}"


def _tokenize(text: str) -> list[str]:
    return [t for t in (text or "").lower().split() if t.isalnum() or any(c.isalnum() for c in t)]


def score_question(
    *,
    question: str,
    expected: str,
    prediction: str,
    mode: str = "exact",
    judge: LlmJudge | None = None,
) -> tuple[float, str]:
    """Score one (question, expected, prediction) tuple.

    mode='exact': uses `score_exact`. Deterministic, no API key needed.
    mode='llm': calls the supplied judge. Raises if judge is None.
    """
    if mode == "exact":
        return score_exact(question=question, expected=expected, prediction=prediction)
    if mode == "llm":
        if judge is None:
            raise ValueError("mode='llm' requires a judge callable")
        return judge(question=question, expected=expected, prediction=prediction)
    raise ValueError(f"Unknown scoring mode: {mode}")


__all__ = ["LongMemEvalResult", "LlmJudge", "score_question", "score_exact"]
