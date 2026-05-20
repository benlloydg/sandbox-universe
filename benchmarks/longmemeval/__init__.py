"""LongMemEval adapter for Sandbox Universe lanes.

LongMemEval is an external long-context memory benchmark (Wu et al., 2024).
This package wraps an installed lane (LaneAdapter) so it can be evaluated on
LongMemEval questions, producing a parallel score we can cite alongside
Sandbox Universe v0.

Why this matters: Sandbox Universe is a benchmark we built. LongMemEval is
not. Running an Ingrain lane against both lets us answer the obvious
external-validity question — "but does this generalize?" — without
hand-waving.

Status: scaffolding. The loader and scoring interface are complete; the
actual LongMemEval dataset is not vendored (it is ~100MB and licensed
separately). Point `--data` at a locally-downloaded copy to run.

See `benchmarks/longmemeval/README.md` for the dataset URL and run
instructions.
"""

from __future__ import annotations

__version__ = "0.1.0-scaffold"
