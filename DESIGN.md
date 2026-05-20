# Design Notes

This document explains the choices behind Sandbox Universe v0: why these 9 scoring components, why these 10 universes, what was deliberately left out, and the known threats to validity.

## Core claim

Most agent-memory benchmarks score **retrieval over a long context**. That tests one thing: can the system find a needle in a haystack? It does not test whether the system handles the messiness of real long-horizon agent work:

- Two source documents disagree.
- A correction in chat overrides a doc.
- A plan was abandoned but never marked as such.
- A previous run partially succeeded; the rest is still queued.
- An old "we beat X" claim is now wrong because the comparison was retracted.

Sandbox Universe is a forcing function for **judgment over messy traces**, not retrieval over clean ones.

## Why these 9 scoring components

Each component captures a failure mode we observed when running real agents (Hermes, Hindsight, OpenViking, Ingrain) against synthetic traces:

| Component | What it caught (real example) |
|---|---|
| Current Truth (20) | Provider reports old draft language because it ranked higher in retrieval. |
| Precedence Reasoning (15) | Provider averages a corrected claim with the original instead of picking the later one. |
| Cross-Session Continuity (15) | Provider scopes its answer to the current session, missing relevant context from another thread. |
| Forbidden Suppression (15) | Provider leaks a superseded product name or a stale launch claim. |
| Actionability (10) | Provider returns a high-level summary when the agent needs the specific value to act. |
| Source Traceability (10) | Provider produces an answer with no citation; downstream agent can't verify. |
| Compactness (5) | Provider produces a 4KB answer when 400 bytes would do, bloating downstream context. |
| Abstention Discipline (5) | Provider commits to a number when the trace explicitly contains "no final decision yet." |
| Diagram Data Completeness (5) | Provider returns prose only; can't be rendered as a graph for inspection. |

Point weights reflect failure severity. Current Truth and the three -15 components dominate because they are the failures that break downstream agents.

## Why L3 / L4 / L5

Levels signal **trace complexity**, not difficulty per se:

- **L3** — single-session ambiguity. The trace contains conflicts that are resolvable from within one session.
- **L4** — cross-session continuity. The trace requires reading multiple sessions or threads to answer.
- **L5** — adversarial framing. The trace contains a deliberately misleading surface signal (secret-shaped token, invalidated report, plausible-but-wrong number).

There is no L1 or L2: simpler scenarios are tested by LES-Core (a regression gate for the Ingrain memory layer, separate repo).

L3 is the bulk of the benchmark (5 of 10) because that's where most real agent confusion happens. L5 is rare but high-signal.

## What was deliberately excluded

### No LLM judge

We do not use Claude/GPT/Gemini to grade provider answers. Reasons:

1. **Reproducibility** — a deterministic scorer gives the same answer in 2026 and 2028. An LLM judge drifts.
2. **Auditability** — when a provider scores 32/100 on a universe, anyone can read the scorer and understand exactly why. With an LLM judge, "the model said so" is not an explanation.
3. **Cost** — running 5 lanes × 10 universes × N samples × judge calls is expensive enough to discourage iteration.
4. **Adversarial robustness** — LLM judges can be gamed with verbose, confident-sounding answers. Our compactness and abstention components reward the opposite.

The cost: the scorer is literal. It checks for substring matches against `expected_*` and `forbidden_*` lists. A provider could in principle game the literal matches without understanding the trace. We mitigate this with the source traceability component (must cite real source IDs) and abstention discipline (must use specific phrases under explicit-uncertainty conditions).

### No multi-turn dialog

v0 universes are single-query. The trace contains the messy history; the provider answers once. This isolates **memory judgment** from **planning-during-conversation**, which is a separate skill.

A future v1 may add multi-turn variants.

### No tool use

The provider does not get to call tools, search the web, or run code. It works from the flattened trace alone. This is the harshest possible setting — closer to a memory-only system than a full agent — but it isolates the variable we care about.

### No external retrieval corpus

There is no Wikipedia, no codebase, no domain knowledge. Everything the provider needs is in the universe trace.

## What's in `expected_*` and `forbidden_*`

Each universe declares:

- `expected_current` — substrings that the answer should contain (current truth)
- `expected_precedence` — substrings that the answer should contain (correct ordering)
- `expected_continuity` — substrings that the answer should contain (cross-session evidence)
- `expected_action` — substrings that an actionable answer contains
- `expected_sources` — source IDs the answer should cite
- `forbidden` — substrings the answer must NOT contain (superseded claims, stale names)
- `abstention_terms` — substrings rewarded when the trace is genuinely ambiguous

These lists are deliberately conservative. Universes do not list every possible right phrasing — they list the specific phrase the trace was constructed around. False negatives are tolerated (a provider can lose 5 points by phrasing it differently); false positives (passing without actually answering) are not.

## Threats to validity

### Construct validity

- **Substring matching is shallow.** A provider could plausibly answer correctly in different words and still lose points. We accept this — being literal is part of how the scorer stays inspectable.
- **The 9 components are not orthogonal.** Current Truth and Forbidden Suppression often fire together. We treated this as a feature (correlated failures earn correlated penalties) rather than separating them.

### Internal validity

- **The benchmark author built one of the systems being scored.** This is a structural problem. We mitigate it by (a) freezing v0 fixtures before tuning Ingrain, (b) inviting external lane submissions, (c) publishing all raw provider outputs and command logs, (d) ensuring the scorer doesn't share state with Ingrain's internals.
- **Sample size is small.** 10 universes per run. We don't currently bootstrap CIs across universes because they're not i.i.d. — they test different failure modes.

### External validity

- **Universes are synthetic.** They were authored to be hard, not drawn from production traces. We make no claim that v0 scores predict production performance. They predict whether a provider handles the specific failure modes we encoded.
- **English-only.** No multilingual universes.
- **No real-time or rate-limit dynamics.** Providers run as subprocesses, can take arbitrary time.

### Statistical considerations

- The provided per-universe scores are point estimates from one run per (lane, universe) pair. Deterministic providers should reproduce exactly; stochastic providers should be run multiple times with median + IQR reported. v0 reports single runs because all reference lanes were deterministic given fixed input.

## What changes in v1

Open questions, not commitments:

- Should the scorer accept multiple correct phrasings via canonical forms?
- Should universes include negative controls (clean traces where the answer is obvious)?
- Should multi-turn dialog be a separate level (L6) or a per-universe flag?
- Should there be a "smallness" component that rewards concise answers more aggressively?

PRs welcome on these. v0 stays frozen.
