"""CarryForward benchmark.

Tests whether a memory system actually carries learned experience across
sessions — the workload Ingrain was designed for. Each scenario contains:

- A session-1 conversation that establishes a correction, decision, or
  durable fact, mixed with plausible distractors and (in some cases) a
  supersession event.
- A session-2 query that requires obeying or recalling the established
  rule.
- Gold answer substrings (any match scores 1.0).
- Forbidden substrings (any unmasked match caps the score at 0.0).

Unlike LongMemEval, this benchmark is DESIGNED to stress the carry-forward
case: short controlled haystacks with deliberate distractors, supersession
events, and a forbidden-content gate.
"""

from __future__ import annotations

__version__ = "0.1.0"
