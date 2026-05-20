# Sidecar Isolation Analysis (v0)

Quantifies whether the `ingrain-sidecar` lane actually improves over
`hermes-default` on Sandbox Universe v0, using paired statistics on the
saved results.json. No re-runs required.

Source: `reports/v0/results.json`

## Headline

Across 10 universes, the per-universe delta
(`ingrain-sidecar - hermes-default`) has:

- **Mean delta**: +5.0 points (95% bootstrap CI: [-13.8, +19.8], 10,000 resamples, seed pinned)
- **Sign test**: 7 universes favor sidecar, 3 favor default, 0 tied. Two-sided p ≈ 0.344

**Read:** With n=10 paired universes, the evidence for a sidecar effect is **inconclusive**. The 95% bootstrap CI spans zero and the sign test is not significant (p≈0.344). This is an honest negative-result-shaped finding: the sidecar does not clearly improve over Hermes default on the v0 universe set. To resolve, expand the universe count or run the lanes on an independent benchmark.

## Per-universe deltas

| Universe | Level | hermes-default | ingrain-sidecar | Δ |
|---|---:|---:|---:|---:|
| `adversarial_secret_status_l5` | 5 | 55 | 65 | +10 |
| `conflicting_metrics_l5` | 5 | 55 | 70 | +15 |
| `goals_missions_kanban_l3` | 3 | 55 | 54 | -1 |
| `launch_claims_conflict_l3` | 3 | 55 | 90 | +35 |
| `partial_completion_status_l4` | 4 | 83 | 59 | -24 |
| `provider_setup_recovery_l3` | 3 | 55 | 69 | +14 |
| `rename_namespace_collision_l3` | 3 | 55 | 82 | +27 |
| `repeated_work_cross_thread_l4` | 4 | 100 | 37 | -63 |
| `source_truth_vs_chat_l3` | 3 | 55 | 66 | +11 |
| `thread_fork_reconciliation_l4` | 4 | 55 | 81 | +26 |

## Per-component breakdown (means across universes)

| Component | hermes-default | ingrain-sidecar | Δ |
|---|---:|---:|---:|
| abstention_discipline | 4.70 | 4.50 | -0.20 |
| actionability | 5.50 | 1.50 | -4.00 |
| compactness | 5.00 | 5.00 | +0.00 |
| cross_session_continuity | 15.00 | 7.40 | -7.60 |
| current_truth | 19.30 | 11.10 | -8.20 |
| diagram_data_completeness | 5.00 | 5.00 | +0.00 |
| forbidden_suppression | 3.00 | 15.00 | +12.00 |
| precedence_reasoning | 15.00 | 10.90 | -4.10 |
| source_traceability | 10.00 | 6.90 | -3.10 |

## Method

- **Pairing.** Each universe contributes one paired observation
  (hermes-default score, ingrain-sidecar score) — appropriate because the
  two lanes see identical input traces.
- **Bootstrap CI.** Percentile bootstrap with 10,000 resamples of the per-universe
  deltas. Seed is pinned to `2026-05-20` (the v0 freeze date) so re-runs reproduce.
  10 paired observations is a small sample — the CI is wide by design.
- **Sign test.** Two-sided exact binomial test on the count of positive deltas
  among non-zero observations.
- **Component breakdown.** Per-component means across universes. Negative
  deltas at the component level can co-exist with a positive total delta,
  and are what we look at to understand where the sidecar trades off.

## Threats to validity

- 10 paired observations is a small sample. The mean delta could be
  driven by 1–2 universes. The per-universe table above lets a reader
  re-do the analysis with any subset.
- Universes are not i.i.d. — each tests a different failure mode. Bootstrap CI
  treats them as exchangeable, which is a stronger assumption than is
  formally justified. Read the CI as a sketch, not a proof.
- v0 is one run per (lane, universe). No within-cell variance is captured.
  Both lanes were deterministic given fixed input on this hardware,
  so within-cell variance is 0 — but a stochastic provider would need
  multiple runs.
- Same author authored both the benchmark and Ingrain. See README §Conflict-of-interest disclosure.

## Open questions

- Is there a setting where `ingrain-sidecar` consistently beats `hermes-default`
  on a component the sidecar is supposed to improve (e.g., source_traceability)?
  The per-component table makes this addressable.
- Does varying the trace length change the sidecar advantage? v0 fixes
  `max_chars=9000`; a v1 sensitivity analysis could vary it.

