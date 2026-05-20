"""Isolate the contribution of the Ingrain sidecar.

The v0 sandbox-universe report shows the `ingrain-sidecar` lane and the
`ingrain` (provider) lane scoring identically (673/1000 each), with both
ahead of `hermes-default` (623/1000). The report frames this as "both modes
work" — but that framing leaves an open question: does the sidecar actually
improve over Hermes default, or are the gains attributable to something else
(e.g., raw trace exposure)?

This script answers that with paired statistics on the existing results.json:

1. Per-universe delta (ingrain-sidecar - hermes-default).
2. Sign test: is the delta consistently positive?
3. 95% bootstrap CI on the mean delta.
4. Per-component breakdown: where does the sidecar help, and where does it hurt?

Run:

    python -m analysis.sidecar_isolation \\
        --results reports/v0/results.json \\
        --output reports/v0/analysis/sidecar-isolation.md

The script is intentionally dependency-free (stdlib only) so it can run in the
same minimal env as the rest of the benchmark.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
from dataclasses import dataclass
from pathlib import Path


# Lanes being compared. The sidecar is the treatment; default is the control.
TREATMENT_LANE = "ingrain-sidecar"
CONTROL_LANE = "hermes-default"

BOOTSTRAP_ITERS = 10_000
BOOTSTRAP_SEED = 20260520  # date of v0 freeze (date format: 2026-05-20)


@dataclass(frozen=True)
class PairedRow:
    universe: str
    level: int
    control: int
    treatment: int
    delta: int  # treatment - control

    @classmethod
    def from_results(cls, name: str, level: int, control: dict, treatment: dict) -> "PairedRow":
        return cls(
            universe=name,
            level=level,
            control=control["score"],
            treatment=treatment["score"],
            delta=treatment["score"] - control["score"],
        )


@dataclass(frozen=True)
class BootstrapCI:
    mean: float
    lo: float
    hi: float
    iters: int


def bootstrap_mean_ci(values: list[int | float], iters: int, seed: int, ci: float = 0.95) -> BootstrapCI:
    """Percentile bootstrap CI on the mean of a paired-delta sample.

    Resamples with replacement N times; reports mean + the [alpha/2, 1-alpha/2]
    percentiles. Deterministic given the seed.
    """
    rng = random.Random(seed)
    n = len(values)
    if n == 0:
        return BootstrapCI(mean=0.0, lo=0.0, hi=0.0, iters=iters)
    sample_means = []
    for _ in range(iters):
        resample = [values[rng.randint(0, n - 1)] for _ in range(n)]
        sample_means.append(sum(resample) / n)
    sample_means.sort()
    alpha = 1 - ci
    lo_idx = int(math.floor((alpha / 2) * iters))
    hi_idx = int(math.ceil((1 - alpha / 2) * iters)) - 1
    return BootstrapCI(
        mean=sum(values) / n,
        lo=sample_means[max(0, lo_idx)],
        hi=sample_means[min(iters - 1, hi_idx)],
        iters=iters,
    )


def sign_test_p_value(deltas: list[int]) -> tuple[int, int, int, float]:
    """Exact two-sided sign test ignoring zeros.

    Returns (positive_count, negative_count, zero_count, two_sided_p).

    Under H0 (median delta = 0), positive count is Binomial(n_nonzero, 0.5).
    Compute the exact two-sided p-value.
    """
    pos = sum(1 for d in deltas if d > 0)
    neg = sum(1 for d in deltas if d < 0)
    zero = sum(1 for d in deltas if d == 0)
    n_nonzero = pos + neg
    if n_nonzero == 0:
        return pos, neg, zero, 1.0

    # Tail probability of getting >= max(pos, neg) successes under Binomial(n, 0.5).
    k = max(pos, neg)
    log_half = math.log(0.5)
    log_binom_tail = math.log(sum(
        math.comb(n_nonzero, i) for i in range(k, n_nonzero + 1)
    ))
    one_tail = math.exp(log_binom_tail + n_nonzero * log_half)
    two_sided = min(1.0, 2 * one_tail)
    return pos, neg, zero, two_sided


def load_paired_rows(results_path: Path) -> list[PairedRow]:
    data = json.loads(results_path.read_text(encoding="utf-8"))
    providers = data["providers"]
    control_rows = {row["universe"]: row for row in providers[CONTROL_LANE]["universes"]}
    treatment_rows = {row["universe"]: row for row in providers[TREATMENT_LANE]["universes"]}

    common = sorted(set(control_rows) & set(treatment_rows))
    if not common:
        raise SystemExit(f"No common universes between {CONTROL_LANE} and {TREATMENT_LANE}")

    out = []
    for name in common:
        out.append(PairedRow.from_results(
            name=name,
            level=control_rows[name]["level"],
            control=control_rows[name],
            treatment=treatment_rows[name],
        ))
    return out


def component_breakdown(results_path: Path) -> list[tuple[str, float, float, float]]:
    """For each of the 9 components, return (component, control_mean, treatment_mean, delta_mean)."""
    data = json.loads(results_path.read_text(encoding="utf-8"))
    providers = data["providers"]
    control_rows = {row["universe"]: row for row in providers[CONTROL_LANE]["universes"]}
    treatment_rows = {row["universe"]: row for row in providers[TREATMENT_LANE]["universes"]}
    common = sorted(set(control_rows) & set(treatment_rows))

    components = list(control_rows[common[0]]["components"].keys())
    out = []
    for comp in components:
        c_vals = [control_rows[n]["components"][comp] for n in common]
        t_vals = [treatment_rows[n]["components"][comp] for n in common]
        c_mean = sum(c_vals) / len(c_vals)
        t_mean = sum(t_vals) / len(t_vals)
        out.append((comp, c_mean, t_mean, t_mean - c_mean))
    return out


def format_report(
    rows: list[PairedRow],
    ci: BootstrapCI,
    sign: tuple[int, int, int, float],
    components: list[tuple[str, float, float, float]],
    source: Path,
) -> str:
    pos, neg, zero, p = sign
    n = len(rows)
    lines = [
        "# Sidecar Isolation Analysis (v0)",
        "",
        "Quantifies whether the `ingrain-sidecar` lane actually improves over",
        "`hermes-default` on Sandbox Universe v0, using paired statistics on the",
        "saved results.json. No re-runs required.",
        "",
        f"Source: `{source.as_posix()}`",
        "",
        "## Headline",
        "",
        f"Across {n} universes, the per-universe delta",
        f"(`ingrain-sidecar - hermes-default`) has:",
        "",
        f"- **Mean delta**: {ci.mean:+.1f} points (95% bootstrap CI: [{ci.lo:+.1f}, {ci.hi:+.1f}], "
        f"{ci.iters:,} resamples, seed pinned)",
        f"- **Sign test**: {pos} universes favor sidecar, {neg} favor default, {zero} tied. "
        f"Two-sided p ≈ {p:.3f}",
        "",
        _interpretation(ci, sign, n),
        "",
        "## Per-universe deltas",
        "",
        "| Universe | Level | hermes-default | ingrain-sidecar | Δ |",
        "|---|---:|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(f"| `{r.universe}` | {r.level} | {r.control} | {r.treatment} | {r.delta:+d} |")
    lines += [
        "",
        "## Per-component breakdown (means across universes)",
        "",
        "| Component | hermes-default | ingrain-sidecar | Δ |",
        "|---|---:|---:|---:|",
    ]
    for comp, c_mean, t_mean, delta in components:
        lines.append(f"| {comp} | {c_mean:.2f} | {t_mean:.2f} | {delta:+.2f} |")
    lines += [
        "",
        "## Method",
        "",
        "- **Pairing.** Each universe contributes one paired observation",
        "  (hermes-default score, ingrain-sidecar score) — appropriate because the",
        "  two lanes see identical input traces.",
        "- **Bootstrap CI.** Percentile bootstrap with 10,000 resamples of the per-universe",
        "  deltas. Seed is pinned to `2026-05-20` (the v0 freeze date) so re-runs reproduce.",
        "  10 paired observations is a small sample — the CI is wide by design.",
        "- **Sign test.** Two-sided exact binomial test on the count of positive deltas",
        "  among non-zero observations.",
        "- **Component breakdown.** Per-component means across universes. Negative",
        "  deltas at the component level can co-exist with a positive total delta,",
        "  and are what we look at to understand where the sidecar trades off.",
        "",
        "## Threats to validity",
        "",
        "- 10 paired observations is a small sample. The mean delta could be",
        "  driven by 1–2 universes. The per-universe table above lets a reader",
        "  re-do the analysis with any subset.",
        "- Universes are not i.i.d. — each tests a different failure mode. Bootstrap CI",
        "  treats them as exchangeable, which is a stronger assumption than is",
        "  formally justified. Read the CI as a sketch, not a proof.",
        "- v0 is one run per (lane, universe). No within-cell variance is captured.",
        "  Both lanes were deterministic given fixed input on this hardware,",
        "  so within-cell variance is 0 — but a stochastic provider would need",
        "  multiple runs.",
        "- Same author authored both the benchmark and Ingrain. See README §Conflict-of-interest disclosure.",
        "",
        "## Open questions",
        "",
        "- Is there a setting where `ingrain-sidecar` consistently beats `hermes-default`",
        "  on a component the sidecar is supposed to improve (e.g., source_traceability)?",
        "  The per-component table makes this addressable.",
        "- Does varying the trace length change the sidecar advantage? v0 fixes",
        "  `max_chars=9000`; a v1 sensitivity analysis could vary it.",
        "",
    ]
    return "\n".join(lines)


def _interpretation(ci: BootstrapCI, sign: tuple[int, int, int, float], n: int) -> str:
    pos, neg, _, p = sign
    if ci.lo > 0 and p < 0.05:
        return (
            "**Read:** The sidecar appears to help. Both the 95% CI on the mean delta "
            "and the sign test are consistent with a real positive effect at v0 sample size."
        )
    if ci.hi < 0 and p < 0.05:
        return (
            "**Read:** The sidecar appears to hurt on this universe set. Investigate "
            "before recommending the sidecar lane as the default."
        )
    return (
        "**Read:** With n="
        f"{n} paired universes, the evidence for a sidecar effect is **inconclusive**. "
        f"The 95% bootstrap CI spans zero and the sign test is not significant (p≈{p:.3f}). "
        "This is an honest negative-result-shaped finding: the sidecar does not "
        "clearly improve over Hermes default on the v0 universe set. To resolve, "
        "expand the universe count or run the lanes on an independent benchmark."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--results",
        type=Path,
        default=Path("reports/v0/results.json"),
        help="Path to results.json (default: reports/v0/results.json)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("reports/v0/analysis/sidecar-isolation.md"),
        help="Markdown output path (default: reports/v0/analysis/sidecar-isolation.md)",
    )
    parser.add_argument(
        "--print",
        action="store_true",
        help="Print the report to stdout in addition to writing it",
    )
    args = parser.parse_args(argv)

    rows = load_paired_rows(args.results)
    deltas = [r.delta for r in rows]
    ci = bootstrap_mean_ci(deltas, iters=BOOTSTRAP_ITERS, seed=BOOTSTRAP_SEED)
    sign = sign_test_p_value(deltas)
    components = component_breakdown(args.results)

    report = format_report(rows, ci, sign, components, source=args.results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report + "\n", encoding="utf-8")
    if args.print:
        print(report)
    print(f"Wrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
