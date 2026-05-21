"""CLI entry point for the CarryForward benchmark.

    python -m benchmarks.carryforward --lane ingrain-llm-sidecar --output reports/cf-<run>/
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sandbox_universe.lanes import registered_lanes

from benchmarks.carryforward.runner import run_lane_against_carryforward
from benchmarks.carryforward.scenarios import SCENARIOS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lane", required=True, help="Lane name (must be installed in this env)")
    parser.add_argument(
        "--answerer",
        default="claude-code",
        choices=["claude-code", "passthrough"],
        help="Answer generator (default: claude-code, uses local Claude Code login)",
    )
    parser.add_argument("--answerer-model", default="sonnet")
    parser.add_argument(
        "--category",
        nargs="*",
        default=None,
        help="Restrict to scenario categories (default: all)",
    )
    parser.add_argument("--limit", type=int, default=None, help="Only run the first N scenarios.")
    parser.add_argument("--output", type=Path, required=True)

    args = parser.parse_args(argv)

    # If the lane isn't installed, try to discover it as a builtin reference lane.
    lanes = registered_lanes()
    lane = lanes.get(args.lane)
    if lane is None:
        # Fall back to hermes-default which ships in this package.
        if args.lane == "hermes-default":
            from sandbox_universe.lanes.hermes_default import HermesDefaultLane
            lane = HermesDefaultLane()
        else:
            print(
                f"Lane not found: {args.lane}. Installed: {sorted(lanes) or '<none>'}",
                file=sys.stderr,
            )
            return 1

    scenarios = SCENARIOS
    if args.category:
        scenarios = tuple(s for s in scenarios if s.category in args.category)
    if args.limit is not None:
        scenarios = scenarios[: args.limit]

    args.output.mkdir(parents=True, exist_ok=True)
    run = run_lane_against_carryforward(
        lane=lane,
        scenarios=scenarios,
        output_dir=args.output,
        answerer=args.answerer,
        answerer_model=args.answerer_model,
    )
    print(json.dumps(run.summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
