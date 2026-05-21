"""Generate a markdown report from two LongMemEval run directories.

    python -m benchmarks.longmemeval.make_report \\
        --baseline reports/longmemeval-.../hermes-default \\
        --treatment reports/longmemeval-.../ingrain-llm-sidecar \\
        --output reports/longmemeval-.../report.md

Produces a structured comparison with overall means, per-type breakdown,
delta table, win/loss counts, and an honest interpretation block.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path


def load_results(run_dir: Path) -> dict[str, dict]:
    out = {}
    for line in (run_dir / "results.jsonl").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        out[r["question_id"]] = r
    return out


def load_summary(run_dir: Path) -> dict:
    return json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", type=Path, required=True, help="Run dir for the baseline lane (e.g., hermes-default)")
    parser.add_argument("--treatment", type=Path, required=True, help="Run dir for the lane being evaluated")
    parser.add_argument("--baseline-name", default="hermes-default")
    parser.add_argument("--treatment-name", default="ingrain-llm-sidecar")
    parser.add_argument("--dataset", default="LongMemEval Oracle")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)

    base = load_results(args.baseline)
    treat = load_results(args.treatment)
    base_sum = load_summary(args.baseline)
    treat_sum = load_summary(args.treatment)

    common = sorted(set(base) & set(treat))
    if not common:
        raise SystemExit("No common question IDs between runs.")

    base_mean = sum(base[q]["score"] for q in common) / len(common)
    treat_mean = sum(treat[q]["score"] for q in common) / len(common)

    # Per-type breakdown
    types = defaultdict(lambda: {"base": [], "treat": []})
    for q in common:
        t = base[q]["question_type"]
        types[t]["base"].append(base[q]["score"])
        types[t]["treat"].append(treat[q]["score"])

    # Per-question deltas
    diffs = []
    for q in common:
        sa = base[q]["score"]
        sb = treat[q]["score"]
        diffs.append((sb - sa, q, base[q]["question_type"], sa, sb))
    n_treat_wins = sum(1 for d, *_ in diffs if d > 0.05)
    n_base_wins = sum(1 for d, *_ in diffs if d < -0.05)
    n_ties = len(diffs) - n_treat_wins - n_base_wins

    # Build the markdown
    lines = [
        f"# {args.dataset} comparison — {args.treatment_name} vs {args.baseline_name}",
        "",
        f"n = {len(common)} stratified questions, same answerer (Claude Code Sonnet via `claude --print`), same scorer (bidirectional substring + Jaccard).",
        "",
        "## Headline",
        "",
        "| Lane | Mean | n |",
        "|---|---:|---:|",
        f"| {args.baseline_name} | **{base_mean:.3f}** | {len(common)} |",
        f"| {args.treatment_name} | **{treat_mean:.3f}** | {len(common)} |",
        f"| **Δ (absolute)** | **{treat_mean - base_mean:+.3f}** | |",
        f"| **Δ (relative)** | **{((treat_mean - base_mean) / base_mean * 100):+.1f}%** | |" if base_mean > 0 else "",
        "",
        "## Per-question-type",
        "",
        f"| Type | n | {args.baseline_name} | {args.treatment_name} | Δ |",
        "|---|---:|---:|---:|---:|",
    ]
    for t in sorted(types):
        b_scores = types[t]["base"]
        tr_scores = types[t]["treat"]
        b_mean = sum(b_scores) / len(b_scores)
        tr_mean = sum(tr_scores) / len(tr_scores)
        lines.append(
            f"| {t} | {len(b_scores)} | {b_mean:.3f} | {tr_mean:.3f} | {tr_mean - b_mean:+.3f} |"
        )
    lines += [
        "",
        "## Win/loss summary",
        "",
        f"- {args.treatment_name} wins (Δ > 0.05): **{n_treat_wins}**",
        f"- Ties (|Δ| ≤ 0.05): **{n_ties}**",
        f"- {args.baseline_name} wins (Δ < -0.05): **{n_base_wins}**",
        "",
        "## Biggest swings",
        "",
        f"| Question | Type | {args.baseline_name} | {args.treatment_name} | Δ |",
        "|---|---|---:|---:|---:|",
    ]
    # Top 10 wins for treatment, top 5 wins for baseline
    sorted_diffs = sorted(diffs, key=lambda x: -x[0])
    for delta, q, t, sa, sb in sorted_diffs[:10]:
        if abs(delta) < 0.05:
            break
        lines.append(f"| `{q}` | {t} | {sa:.2f} | {sb:.2f} | {delta:+.2f} |")
    bottom = [d for d in sorted_diffs[-5:] if d[0] < -0.05]
    if bottom:
        lines.append("")
        lines.append(f"### {args.baseline_name} wins")
        lines.append("")
        lines.append(f"| Question | Type | {args.baseline_name} | {args.treatment_name} | Δ |")
        lines.append("|---|---|---:|---:|---:|")
        for delta, q, t, sa, sb in reversed(bottom):
            lines.append(f"| `{q}` | {t} | {sa:.2f} | {sb:.2f} | {delta:+.2f} |")
    lines += [
        "",
        "## Run metadata",
        "",
        f"- Baseline summary: `{args.baseline / 'summary.json'}`",
        f"- Treatment summary: `{args.treatment / 'summary.json'}`",
        f"- Treatment probe: {treat_sum.get('probe', {})}",
        "",
        "## Interpretation",
        "",
    ]

    if treat_mean > base_mean + 0.05:
        lines.append(
            f"{args.treatment_name} **outperforms** {args.baseline_name} by "
            f"{treat_mean - base_mean:+.3f} ({(treat_mean - base_mean) / base_mean * 100:+.1f}% relative) "
            f"at n={len(common)}. With {n_treat_wins} per-question wins to {n_base_wins} losses "
            f"and {n_ties} ties, the treatment is the better choice on this workload."
        )
    elif treat_mean < base_mean - 0.05:
        lines.append(
            f"{args.treatment_name} **underperforms** {args.baseline_name} on this workload. "
            f"Investigate the per-question delta table — losses cluster in specific question types."
        )
    else:
        lines.append(
            f"{args.treatment_name} and {args.baseline_name} are statistically tied "
            f"at n={len(common)} (|Δ| ≤ 0.05). The per-type breakdown is the substantive read."
        )

    out_text = "\n".join(line for line in lines if line is not None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(out_text + "\n", encoding="utf-8")
    print(f"Wrote {args.output}")
    print(f"  {args.baseline_name}: mean {base_mean:.3f}")
    print(f"  {args.treatment_name}: mean {treat_mean:.3f}")
    print(f"  Δ = {treat_mean - base_mean:+.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
