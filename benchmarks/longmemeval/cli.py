"""CLI entry point for LongMemEval cross-validation.

Run:
    python -m benchmarks.longmemeval --data /path/to/longmemeval.jsonl \\
        --lane ingrain-sidecar --mode exact \\
        --output reports/longmemeval/<run-name>/

Or, once entry-points are registered:
    sandbox-universe longmemeval --data ... --lane ... --mode ...
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sandbox_universe.lanes import registered_lanes

from benchmarks.longmemeval.loader import filter_by_type, iter_questions
from benchmarks.longmemeval.runner import run_lane_against_longmemeval


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Path to LongMemEval JSONL file or directory")
    parser.add_argument("--lane", required=True, help="Lane name (must be installed in this env)")
    parser.add_argument(
        "--mode",
        default="exact",
        choices=["exact", "llm"],
        help="Scoring mode (default: exact). 'llm' requires a judge — not yet wired in this CLI.",
    )
    parser.add_argument(
        "--types",
        nargs="*",
        default=None,
        help="Restrict to LongMemEval question types (default: all)",
    )
    parser.add_argument("--limit", type=int, default=None, help="Score only the first N questions (default: all)")
    parser.add_argument(
        "--answerer",
        default="claude-code",
        choices=["claude-code", "passthrough"],
        help="How to turn lane context into an answer (default: claude-code, no API key)",
    )
    parser.add_argument(
        "--answerer-model",
        default="sonnet",
        help="Model for the claude-code answerer (default: sonnet)",
    )
    parser.add_argument("--output", type=Path, required=True, help="Output directory for raw/, summary.json, results.jsonl")

    args = parser.parse_args(argv)

    lanes = registered_lanes()
    lane = lanes.get(args.lane)
    if lane is None:
        print(f"Lane not found: {args.lane}. Installed: {sorted(lanes) or '<none>'}", file=sys.stderr)
        return 1

    if args.mode == "llm":
        print(
            "llm mode requires a judge implementation. "
            "Wire one up in your own script using benchmarks.longmemeval.runner.run_lane_against_longmemeval(judge=...)",
            file=sys.stderr,
        )
        return 1

    args.output.mkdir(parents=True, exist_ok=True)

    questions = iter_questions(args.data)
    questions = filter_by_type(questions, args.types)
    if args.limit is not None:
        def head(it, n):
            for i, q in enumerate(it):
                if i >= n:
                    break
                yield q
        questions = head(questions, args.limit)

    run = run_lane_against_longmemeval(
        lane=lane,
        questions=questions,
        output_dir=args.output,
        mode=args.mode,
        answerer=args.answerer,
        answerer_model=args.answerer_model,
    )
    print(json.dumps(run.summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
