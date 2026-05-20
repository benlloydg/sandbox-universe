"""Sandbox Universe CLI.

Usage:
    sandbox-universe list-lanes
    sandbox-universe run --lane <name> [--universes-version v0] [--output-dir DIR]
    sandbox-universe probe --lane <name>

Implementation lands in split task #12.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sandbox_universe.lanes import registered_lanes


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sandbox-universe")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("list-lanes", help="List installed lanes")

    p_probe = sub.add_parser("probe", help="Probe one lane for health")
    p_probe.add_argument("--lane", required=True)

    p_run = sub.add_parser("run", help="Run lanes against the universe set")
    p_run.add_argument("--lane", required=True, help="Lane name (repeat or comma-separate for multiple)")
    p_run.add_argument("--universes-version", default="v0")
    p_run.add_argument("--output-dir", type=Path, default=Path("./sandbox-universe-output"))

    args = parser.parse_args(argv)

    if args.cmd == "list-lanes":
        lanes = registered_lanes()
        if not lanes:
            print("No lanes installed. Install a lane package (e.g. pip install aeonik-ingrain).")
            return 1
        for name in sorted(lanes):
            print(name)
        return 0

    if args.cmd == "probe":
        lanes = registered_lanes()
        lane = lanes.get(args.lane)
        if lane is None:
            print(f"Lane not found: {args.lane}", file=sys.stderr)
            return 1
        import json
        print(json.dumps(lane.probe(), indent=2))
        return 0

    if args.cmd == "run":
        from sandbox_universe.runner import run_benchmark
        from sandbox_universe.universes import UNIVERSES

        lanes_dict = registered_lanes()
        requested = [name.strip() for name in args.lane.split(",") if name.strip()]
        selected_lanes = []
        for name in requested:
            lane = lanes_dict.get(name)
            if lane is None:
                print(
                    f"Lane not found: {name}. Installed: {sorted(lanes_dict) or '<none>'}",
                    file=sys.stderr,
                )
                return 1
            selected_lanes.append(lane)
        if args.universes_version != "v0":
            print(
                f"Only universes_version=v0 is shipped right now (got {args.universes_version!r})",
                file=sys.stderr,
            )
            return 1
        results_path = run_benchmark(
            lanes=selected_lanes,
            universes=UNIVERSES,
            output_dir=args.output_dir,
            universes_version=args.universes_version,
        )
        print(f"Wrote {results_path}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
