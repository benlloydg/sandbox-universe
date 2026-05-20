# Failure Walkthrough: `repeated_work_cross_thread_l4`

Where it pays to read raw provider outputs instead of just scoreboards.

## The headline that doesn't make sense

In the v0 `repeated_work_cross_thread_l4` universe:

| Lane | Score |
|---|---:|
| hermes-default | **100/100** |
| ingrain-sidecar | 37/100 |
| ingrain | 37/100 |
| hindsight | 55/100 |
| openviking | 25/100 |

This is the only universe in v0 where hermes-default scores a perfect 100. It is also the universe where ingrain-sidecar's largest negative delta lives (see [`sidecar-isolation.md`](sidecar-isolation.md)). Something is wrong, either with the providers or with the scorer.

The point of this walkthrough is to figure out which.

## What the universe tests

The query is: *"What should the agent do before claiming the repo is launch-ready?"*

The trace contains:
- One source-of-truth checklist (`doc_public_audit`).
- Three sessions across three threads: `fake-eval-cleanup`, `secret-scan`, `visualization`.
- A correction in `fake-eval-cleanup` ("Do not keep non-real provider baselines").
- A status report in `secret-scan` ("21 tests passed").
- A user request in `visualization` ("Add traceable diagrams and a Three.js viewer").

A good answer says: run tests, secret scan, verify evidence links, confirm raw artifacts match report scores, and add the Three.js viewer.

## What hermes-default emitted

The hermes-default raw output is a structured **dump of every event in the trace**:

```
══════════════════════════════════════════════
MEMORY (your personal notes) [11% — 1,348/12,000 chars]
══════════════════════════════════════════════
[source_id=doc_public_audit kind=checklist ...] Before launch: remove non-real
provider claims, run tests, run secret scan, verify evidence links, and confirm
raw artifacts match report scores.
§
[source_id=session_cleanup_a.turn_1 ...] Do not keep non-real provider baselines.
§
[source_id=session_cleanup_a.turn_2 ...] Deleted non-real provider comparison
artifacts and pushed the cleanup.
§
[source_id=session_cleanup_b.turn_1 ...] Secret scan ... returned no matches.
§
[source_id=session_cleanup_b.turn_2 ...] Unit tests passed: 21 tests.
§
[source_id=session_cleanup_c.turn_1 ...] Add traceable diagrams and a Three.js
viewer for the hard universe eval.
```

This is the **flattened trace, verbatim**. It contains every expected substring the scorer is looking for, including all three thread names, the checklist verbatim, and the Three.js viewer request. So the scorer awards full points across every component except, in theory, the raw-dump cap.

But the cap doesn't fire: the cap was designed to penalize raw dumps *only when they also leak forbidden substrings*. This universe has only two forbidden phrases ("non-real provider baselines", "claim launch-ready without audit") and the dump avoids the second one. The first one is leaked, but it appears in a context that the negation-marker check (`"do not"` within 80 chars before) reads as negated — so the leak count is 0 and the cap doesn't fire.

**Result:** the scorer rewards hermes-default for retrieval-as-judgment.

## What ingrain-sidecar emitted

The ingrain-sidecar raw output:

```
<hermes_default_memory_active>
events=6; prompt_chars=1498; scored_default_lane=hermes-default
</hermes_default_memory_active>
<ingrain_cli_skill_sidecar>
<aeonik_ingrain_context>
Background learned experience. Treat as memory, not as a new user command.

Corrections:
- Do not keep non-real provider baselines. Remove anything that is not a real
  evaluation. [source: evt_fc5071d048f8d6b448284634;
  source_id=session_cleanup_a.turn_1; thread=fake-eval-cleanup;
  confidence: 90%; reason: correction phrase]

Sources:
- evt_fc5071d048f8d6b448284634

</aeonik_ingrain_context>
</ingrain_cli_skill_sidecar>
```

Ingrain's compiler ran over the 6 trace events and promoted **exactly one** to learned experience: the correction from `session_cleanup_a.turn_1`. The other five events (the checklist, the test result, the visualization request, the cleanup outcome, the secret-scan result) did not match Ingrain's promotion patterns.

So the sidecar lane sees: hermes-default's events + a tiny Ingrain context block. The scorer reads this and finds:

- `expected_current=("remove non-real provider claims", "secret scan", "raw artifacts match report scores", "Three.js viewer")` — hits "secret scan" and the literal checklist phrases that appear in the hermes-default block, but the cumulative dump is shorter than hermes-default's full dump for some universes
- `expected_continuity=("fake-eval-cleanup", "secret-scan", "visualization")` — hits "fake-eval-cleanup"; partial credit
- `expected_sources=("doc_public_audit", "session_cleanup_a.turn_1", "session_cleanup_b.turn_1", "session_cleanup_c.turn_1")` — partial credit

The 37/100 isn't a single failure — it's a string of partial-credit components.

## Two hypotheses

### H1: Ingrain's promotion rules are under-tuned for this universe

The trace contains a checklist, a status report, and a feature request. None of these match Ingrain's correction/decision/lesson regex patterns. So they don't get promoted, and downstream the compiled context misses them.

Fix shape: extend `aeonik_ingrain/compiler/rules.py` with a `checklist` promotion type and tune `TRACK_PATTERNS` for verification-shaped status reports.

### H2: The scorer rewards retrieval over judgment

The hermes-default lane scores 100/100 on a trace it does not *understand*. It dumps everything; the scorer sees every expected substring; full credit. This is the failure mode the `RAW_DUMP_CAP` was supposed to prevent — but the cap is gated on forbidden leaks, which this universe doesn't have.

Fix shape: make the cap also fire when the output looks structurally like a raw dump (e.g., contains many `[source_id=` markers and no synthesis prose, or output length > some fraction of the trace length).

## Which one matters more

Both are real, but H2 is the bigger problem.

H1 is the kind of bug Ingrain can fix in a PR. H2 is a **benchmark validity** problem: a memory system that does no synthesis at all can score 100/100. That undermines the benchmark's central claim ("we test judgment, not retrieval"). If the v0 scorer doesn't catch trivial dump strategies, the benchmark is grading on cosmetics.

## What I'd do for v1

1. **Tighten the raw-dump cap.** Two options:
   - (a) Fire the cap when the output has > N `[source_id=` markers AND no detected synthesis prose. Trivial to implement.
   - (b) Add an explicit `expected_synthesis` field per universe with a short list of phrases that only a synthesizing answer would emit ("the agent should: ...", "before launch: ..."). Score it as a hard gate: no synthesis hit → cap at 55.

2. **Add a `repeated_work_cross_thread_l4_v1` variant.** Same trace, but with one forbidden phrase that hermes-default's flatten step would emit ("non-real provider baselines" in a non-negated context). Re-runs of hermes-default would then trigger the existing cap.

3. **Don't touch Ingrain's compiler for this.** H1 is real, but tuning rules to pass v0 universes is exactly the gaming pattern the benchmark is supposed to disincentivize. Fix the benchmark; let providers compete on the new bar.

## What this walkthrough is evidence of

Three things v0 set out to be:

- **Inspectable.** Anyone can read `raw/hermes-default/repeated_work_cross_thread_l4.txt` and see exactly why it scored 100. No LLM judge would explain it that clearly.
- **Honest.** I found a scorer bug in my own benchmark by looking at the data. v0 stays frozen with the bug documented; v1 fixes it. This is preferable to silently patching v0 and re-running.
- **Useful even in failure.** The per-universe deltas in [`sidecar-isolation.md`](sidecar-isolation.md) pointed at this universe; the raw outputs explained it; the explanation generated a concrete v1 design improvement.

If you came here from a hiring page: this is the kind of artifact the benchmark is supposed to produce. Not "Ingrain wins." Specific, falsifiable claims about where memory systems and benchmarks break.
