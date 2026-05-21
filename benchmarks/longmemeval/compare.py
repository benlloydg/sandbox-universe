"""Compare two LongMemEval run summaries side-by-side.

Usage:
    python -m benchmarks.longmemeval.compare <dir1> <dir2> [<dir3> ...]

Each directory must contain a results.jsonl produced by the LongMemEval
runner. Outputs:
- overall means
- per-question-type means
- per-question delta table (asymmetric wins/losses)
- forbidden-leak counts if available
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def load_results(run_dir: Path) -> dict[str, dict]:
    """Return {question_id: result_dict} for the run."""
    results_file = run_dir / "results.jsonl"
    if not results_file.exists():
        raise FileNotFoundError(f"{results_file} not found")
    out = {}
    for line in results_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        out[r["question_id"]] = r
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dirs", nargs="+", type=Path, help="Run directories (need results.jsonl in each)")
    parser.add_argument("--names", nargs="*", help="Display names for each dir (default: dir name)")
    args = parser.parse_args(argv)

    if args.names and len(args.names) != len(args.dirs):
        print("--names must match --dirs count")
        return 1

    names = args.names or [d.name for d in args.dirs]
    runs = {n: load_results(d) for n, d in zip(names, args.dirs)}

    # Common question IDs across all runs
    common = set.intersection(*(set(r.keys()) for r in runs.values()))
    if not common:
        print("No common question IDs across runs.")
        return 1

    # Overall means
    print("=" * 80)
    print(f"Comparison on {len(common)} common questions across {len(names)} run(s)")
    print("=" * 80)
    print()
    for n in names:
        scores = [runs[n][q]["score"] for q in common]
        print(f"  {n:<35}  mean={sum(scores)/len(scores):.3f}  n={len(scores)}")
    print()

    # Per-type breakdown
    types = sorted({r["question_type"] for r in next(iter(runs.values())).values()})
    print(f"{'type':<28} " + " ".join(f"{n[:18]:<18}" for n in names))
    print("-" * (28 + 19 * len(names)))
    for t in types:
        row = [t]
        for n in names:
            scores = [runs[n][q]["score"] for q in common if runs[n][q]["question_type"] == t]
            if scores:
                row.append(f"{sum(scores)/len(scores):.3f} (n={len(scores)})")
            else:
                row.append("-")
        print(f"{row[0]:<28} " + " ".join(f"{cell:<18}" for cell in row[1:]))
    print()

    # Per-question table — only if exactly 2 runs
    if len(names) == 2:
        a, b = names
        print(f"Per-question comparison ({a} -> {b}):")
        print()
        diffs = []
        for q in sorted(common):
            sa = runs[a][q]["score"]
            sb = runs[b][q]["score"]
            diffs.append((sb - sa, q, runs[a][q]["question_type"], sa, sb))
        # Sort by delta descending so wins come first
        for delta, q, t, sa, sb in sorted(diffs, key=lambda x: -x[0]):
            flag = "    " if abs(delta) < 0.05 else (" B↑ " if delta > 0 else " A↑ ")
            print(f"  {q:<20} {t:<26} A={sa:.2f} B={sb:.2f} Δ={delta:+.2f}{flag}")
        print()
        n_b_wins = sum(1 for d, *_ in diffs if d > 0.05)
        n_a_wins = sum(1 for d, *_ in diffs if d < -0.05)
        n_ties = len(diffs) - n_b_wins - n_a_wins
        print(f"  {b}: {n_b_wins} wins | ties: {n_ties} | {a}: {n_a_wins} wins")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
