"""Load LongMemEval questions from disk.

LongMemEval ships as a JSONL file (or split across question-type files) where
each line is one question with embedded conversation history. We deliberately
mirror their data schema rather than translating into SandboxUniverse — they
test different things and conflating them would muddy the comparison.

Reference: https://github.com/xiaowu0162/LongMemEval (consult their README
for the latest schema; this loader targets the v1 release schema).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class LongMemEvalQuestion:
    """One LongMemEval question with its conversation history.

    Mirrors the v1 LongMemEval schema. Fields that LongMemEval exposes but we
    don't currently use (e.g., `haystack_sessions`, `answer_session_ids`) are
    accessible via the `raw` dict.
    """

    question_id: str
    question_type: str
    question: str
    answer: str
    haystack: list[dict]  # full conversation history (raw)
    raw: dict             # original record for forward compatibility

    @classmethod
    def from_record(cls, record: dict) -> "LongMemEvalQuestion":
        return cls(
            question_id=record["question_id"],
            question_type=record["question_type"],
            question=record["question"],
            answer=record["answer"],
            haystack=record.get("haystack_sessions") or record.get("haystack") or [],
            raw=record,
        )


def iter_questions(data_path: Path) -> Iterator[LongMemEvalQuestion]:
    """Stream LongMemEval questions from a JSON array or JSONL file.

    Auto-detects the format. The published LongMemEval releases
    (oracle/s/m) ship as a single top-level JSON array. Test fixtures
    typically use JSONL. Both work.
    """
    p = Path(data_path)
    if not p.exists():
        raise FileNotFoundError(
            f"LongMemEval data not found at {p}. "
            "Download per benchmarks/longmemeval/README.md and point --data at the file."
        )
    if p.is_dir():
        files = sorted(list(p.glob("*.jsonl")) + list(p.glob("longmemeval_*")))
        if not files:
            raise FileNotFoundError(f"No LongMemEval files in {p}")
    else:
        files = [p]

    for f in files:
        text = f.read_text(encoding="utf-8")
        stripped = text.lstrip()
        if stripped.startswith("["):
            try:
                records = json.loads(text)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{f}: invalid JSON array: {exc}") from exc
            for record in records:
                yield LongMemEvalQuestion.from_record(record)
        else:
            for line_no, line in enumerate(text.splitlines(), start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{f}:{line_no}: invalid JSON: {exc}") from exc
                yield LongMemEvalQuestion.from_record(record)


def filter_by_type(
    questions: Iterator[LongMemEvalQuestion],
    types: list[str] | None,
) -> Iterator[LongMemEvalQuestion]:
    """Optionally restrict to specific LongMemEval question types.

    LongMemEval v1 types include: `single-session-user`, `single-session-assistant`,
    `multi-session`, `temporal-reasoning`, `knowledge-update`, `single-session-preference`.
    Pass `None` to keep all.
    """
    if types is None:
        yield from questions
        return
    allowed = set(types)
    for q in questions:
        if q.question_type in allowed:
            yield q


__all__ = ["LongMemEvalQuestion", "iter_questions", "filter_by_type"]
