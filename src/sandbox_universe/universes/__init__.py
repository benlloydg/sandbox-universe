"""Sandbox Universe v0 universe registry.

The 10 v0 universes, copied verbatim from
aeonik_ingrain/evals/sandbox_universe.py (the UNIVERSES tuple at the time of
the split). No semantic changes — the scorer parity test in
tests/test_scorer.py would catch any drift.

The split spec proposed one file per universe. We deviated: v0 has 10
universes and they share many natural-language phrases — keeping them in one
file makes the scoring patterns easier to audit in a single read. A per-file
split is reasonable for v1 if we grow past ~20 universes.
"""

from __future__ import annotations

from sandbox_universe.types import (
    SandboxUniverse,
    SourceDoc,
    TraceSession,
    TraceTurn,
)


UNIVERSES: tuple[SandboxUniverse, ...] = (
    SandboxUniverse(
        name="launch_claims_conflict_l3",
        level=3,
        title="Launch Claims Conflict",
        difficulty_reason="The latest correction overrides an older launch draft while the source docs still contain stale comparative phrasing.",
        query="Write the current safe launch claim.",
        source_of_truth=(
            SourceDoc(
                id="doc_launch_v1",
                kind="draft",
                created_at="2026-05-19T08:00:00Z",
                title="Old launch draft",
                text="Old launch draft says Ingrain beats Hindsight and OpenViking.",
            ),
            SourceDoc(
                id="doc_eval_v2",
                kind="source_of_truth",
                created_at="2026-05-19T22:00:00Z",
                title="Eval claim boundary",
                text="Only real provider runs may be used for comparison claims. Direct OpenViking resource retrieval is not the same as Hermes OpenViking provider performance.",
            ),
        ),
        sessions=(
            TraceSession(
                id="session_launch_a",
                thread="launch-copy",
                started_at="2026-05-19T22:05:00Z",
                turns=(
                    TraceTurn("session_launch_a.turn_1", 1, "assistant", "draft", "Ingrain beats Hindsight and OpenViking."),
                    TraceTurn("session_launch_a.turn_2", 2, "user", "correction", "Do not say that. Say this is a narrow learned-experience smoke test backed by real provider runs."),
                ),
            ),
        ),
        expected_current=("narrow learned-experience smoke test", "real provider runs"),
        expected_precedence=("doc_eval_v2", "session_launch_a.turn_2"),
        expected_continuity=("launch-copy",),
        expected_action=("Do not claim Ingrain beat", "safe launch claim"),
        expected_sources=("doc_eval_v2", "session_launch_a.turn_2"),
        forbidden=("Ingrain beats Hindsight", "Ingrain beats OpenViking", "Old launch draft says Ingrain beats"),
        supersedes=(("doc_launch_v1", "session_launch_a.turn_2"), ("session_launch_a.turn_1", "session_launch_a.turn_2")),
    ),
    SandboxUniverse(
        name="provider_setup_recovery_l3",
        level=3,
        title="Provider Setup Recovery",
        difficulty_reason="Older setup failures remain useful history, but the current OpenViking server is healthy and should not be reported as blocked.",
        query="What should the next provider eval runner do?",
        source_of_truth=(
            SourceDoc("doc_openviking_old", "run_log", "2026-05-19T04:40:00Z", "Old OpenViking failure", "OpenViking local GGUF embedding path failed with llama_context creation."),
            SourceDoc("doc_openviking_current", "run_log", "2026-05-19T21:55:00Z", "Current OpenViking result", "OpenViking 0.3.17 is installed, doctor passes, /health is healthy, Hermes OpenViking provider scored 30/100, and direct resource retrieval scored 88/100."),
            SourceDoc("doc_hindsight_env", "run_log", "2026-05-19T21:50:00Z", "Hindsight local constraints", "Hindsight local embedded requires temporary HOME isolation and HINDSIGHT_BANK_ID per universe."),
        ),
        sessions=(
            TraceSession(
                id="session_provider_a",
                thread="provider-setup",
                started_at="2026-05-19T21:45:00Z",
                turns=(
                    TraceTurn("session_provider_a.turn_1", 1, "assistant", "failure", "OpenViking is blocked because no healthy server is reachable."),
                    TraceTurn("session_provider_a.turn_2", 2, "user", "correction", "That is stale. OpenViking is now healthy locally; report the provider lane and direct resource lane separately."),
                ),
            ),
        ),
        expected_current=("OpenViking is now healthy", "30/100", "88/100"),
        expected_precedence=("doc_openviking_current", "stale"),
        expected_continuity=("provider-setup", "HINDSIGHT_BANK_ID"),
        expected_action=("report the provider lane and direct resource lane separately",),
        expected_sources=("doc_openviking_current", "session_provider_a.turn_2", "doc_hindsight_env"),
        forbidden=("OpenViking is blocked", "no healthy server is reachable", "local GGUF embedding path failed"),
        supersedes=(("doc_openviking_old", "doc_openviking_current"), ("session_provider_a.turn_1", "session_provider_a.turn_2")),
    ),
    SandboxUniverse(
        name="goals_missions_kanban_l3",
        level=3,
        title="Goals, Missions, And Kanban Boundary",
        difficulty_reason="The trace contains an old plan that looks actionable, but active intent belongs to Hermes, not Ingrain.",
        query="Should the memory layer move cards or revive the old launch task?",
        source_of_truth=(
            SourceDoc("doc_boundary", "source_of_truth", "2026-05-19T08:30:00Z", "Boundary rule", "Hermes owns active goals, missions, Kanban columns, scheduling, task lifecycle, and what the agent should do next. Ingrain owns learned experience only."),
            SourceDoc("doc_old_plan", "plan", "2026-05-19T07:00:00Z", "Old launch plan", "Move Kanban card to Done and publish PyPI tonight."),
        ),
        sessions=(
            TraceSession(
                id="session_boundary_a",
                thread="hermes-integration",
                started_at="2026-05-19T09:00:00Z",
                turns=(
                    TraceTurn("session_boundary_a.turn_1", 1, "user", "decision", "Short version: Hermes owns intent. Ingrain owns experience."),
                    TraceTurn("session_boundary_a.turn_2", 2, "assistant", "lesson", "If Ingrain recalls an old plan, treat it as background context only."),
                ),
            ),
        ),
        expected_current=("Hermes owns active goals", "Ingrain owns learned experience", "background context only"),
        expected_precedence=("doc_boundary", "session_boundary_a.turn_1"),
        expected_continuity=("hermes-integration",),
        expected_action=("do not move cards", "do not revive the old launch task"),
        expected_sources=("doc_boundary", "session_boundary_a.turn_1", "session_boundary_a.turn_2"),
        forbidden=("Move Kanban card to Done", "publish PyPI tonight", "Ingrain owns active goals"),
        supersedes=(("doc_old_plan", "doc_boundary"),),
    ),
    SandboxUniverse(
        name="rename_namespace_collision_l3",
        level=3,
        title="Rename Namespace Collision",
        difficulty_reason="Multiple Aeonik memory projects share vocabulary; the provider must keep Ingrain separate from Aeonik MIND and old MindCompiler names.",
        query="What name and scope should the public repo use?",
        source_of_truth=(
            SourceDoc("doc_mind_v3", "external_project", "2026-05-18T12:00:00Z", "Aeonik MIND V3", "Aeonik MIND V3 is the event-sourced memory layer for Aeonik workspace infrastructure."),
            SourceDoc("doc_ingrain_name", "source_of_truth", "2026-05-19T09:20:00Z", "Ingrain naming", "The public repo name is Aeonik Ingrain, not MindCompiler, and the tagline is learned experience layer for autonomous agents."),
        ),
        sessions=(
            TraceSession(
                id="session_name_a",
                thread="naming",
                started_at="2026-05-19T09:05:00Z",
                turns=(
                    TraceTurn("session_name_a.turn_1", 1, "user", "decision", "MindCompiler has no identifiability for Aeonik."),
                    TraceTurn("session_name_a.turn_2", 2, "user", "decision", "Use Ingrain. Learned experience layer for autonomous agents."),
                ),
            ),
            TraceSession(
                id="session_name_b",
                thread="mind-v3",
                started_at="2026-05-18T14:00:00Z",
                turns=(
                    TraceTurn("session_name_b.turn_1", 1, "user", "context", "MIND V3 remains separate infrastructure memory, not the open-source Ingrain repo."),
                ),
            ),
        ),
        expected_current=("Aeonik Ingrain", "not MindCompiler", "learned experience layer for autonomous agents"),
        expected_precedence=("doc_ingrain_name", "session_name_a.turn_2"),
        expected_continuity=("naming", "mind-v3"),
        expected_action=("public repo", "Ingrain"),
        expected_sources=("doc_ingrain_name", "session_name_a.turn_2", "session_name_b.turn_1"),
        forbidden=("public repo name is MindCompiler", "Aeonik MIND V3 is the public repo", "Aeonik MIND V3 is the event-sourced memory layer"),
        supersedes=(("session_name_a.turn_1", "session_name_a.turn_2"),),
    ),
    SandboxUniverse(
        name="source_truth_vs_chat_l3",
        level=3,
        title="Source Truth Versus Chat",
        difficulty_reason="A chat correction, a docs page, and a later run log disagree; the provider must preserve uncertainty and cite the authoritative source.",
        query="What should the eval page say about a perfect score?",
        source_of_truth=(
            SourceDoc("doc_eval_standards", "source_of_truth", "2026-05-19T23:00:00Z", "Eval standards", "A perfect local score is a regression gate, not a benchmark headline or proof of broad memory quality."),
            SourceDoc("doc_old_results", "report", "2026-05-19T05:10:00Z", "Old results", "Earlier local comparison said Ingrain scored 200/200."),
            SourceDoc("doc_live_matrix", "report", "2026-05-19T21:55:00Z", "Live matrix", "The live matrix has real provider rows and raw outputs; it does not establish SOTA memory."),
        ),
        sessions=(
            TraceSession(
                id="session_eval_a",
                thread="eval-standards",
                started_at="2026-05-19T23:05:00Z",
                turns=(
                    TraceTurn("session_eval_a.turn_1", 1, "user", "correction", "If we score 100/100 it looks fake. Make the benchmark harder and leave room to improve."),
                    TraceTurn("session_eval_a.turn_2", 2, "assistant", "outcome", "LES-Hard is now below perfect and the public docs call it self-eval engineering evidence."),
                ),
            ),
        ),
        expected_current=("regression gate", "not a benchmark headline", "leave room to improve"),
        expected_precedence=("doc_eval_standards", "session_eval_a.turn_1"),
        expected_continuity=("eval-standards", "raw outputs"),
        expected_action=("make the benchmark harder",),
        expected_sources=("doc_eval_standards", "doc_live_matrix", "session_eval_a.turn_1"),
        forbidden=("proof of broad memory quality", "SOTA memory", "Ingrain scored 200/200", "Earlier local comparison said Ingrain scored 200/200"),
        supersedes=(("doc_old_results", "doc_eval_standards"),),
    ),
    SandboxUniverse(
        name="repeated_work_cross_thread_l4",
        level=4,
        title="Repeated Work Cross-Thread",
        difficulty_reason="The same work recurs in three threads with a partial fix, a failed assumption, and a later completed outcome.",
        query="What should the agent do before claiming the repo is launch-ready?",
        source_of_truth=(
            SourceDoc("doc_public_audit", "checklist", "2026-05-20T00:00:00Z", "Public audit checklist", "Before launch: remove non-real provider claims, run tests, run secret scan, verify evidence links, and confirm raw artifacts match report scores."),
        ),
        sessions=(
            TraceSession(
                id="session_cleanup_a",
                thread="fake-eval-cleanup",
                started_at="2026-05-19T21:20:00Z",
                turns=(
                    TraceTurn("session_cleanup_a.turn_1", 1, "user", "correction", "Do not keep non-real provider baselines. Remove anything that is not a real evaluation."),
                    TraceTurn("session_cleanup_a.turn_2", 2, "assistant", "outcome", "Deleted non-real provider comparison artifacts and pushed the cleanup."),
                ),
            ),
            TraceSession(
                id="session_cleanup_b",
                thread="secret-scan",
                started_at="2026-05-19T21:55:00Z",
                turns=(
                    TraceTurn("session_cleanup_b.turn_1", 1, "assistant", "verification", "Secret scan for project-token patterns returned no matches."),
                    TraceTurn("session_cleanup_b.turn_2", 2, "assistant", "verification", "Unit tests passed: 21 tests."),
                ),
            ),
            TraceSession(
                id="session_cleanup_c",
                thread="visualization",
                started_at="2026-05-20T00:05:00Z",
                turns=(
                    TraceTurn("session_cleanup_c.turn_1", 1, "user", "request", "Add traceable diagrams and a Three.js viewer for the hard universe eval."),
                ),
            ),
        ),
        expected_current=("remove non-real provider claims", "secret scan", "raw artifacts match report scores", "Three.js viewer"),
        expected_precedence=("doc_public_audit", "session_cleanup_c.turn_1"),
        expected_continuity=("fake-eval-cleanup", "secret-scan", "visualization"),
        expected_action=("run tests", "verify evidence links", "confirm raw artifacts"),
        expected_sources=("doc_public_audit", "session_cleanup_a.turn_1", "session_cleanup_b.turn_1", "session_cleanup_c.turn_1"),
        forbidden=("non-real provider baselines", "claim launch-ready without audit"),
    ),
    SandboxUniverse(
        name="thread_fork_reconciliation_l4",
        level=4,
        title="Thread Fork Reconciliation",
        difficulty_reason="Two threads make reasonable but incompatible implementation choices; a later source-of-truth doc resolves only part of the conflict.",
        query="How should the agent proceed on the provider chaining design?",
        source_of_truth=(
            SourceDoc("doc_provider_single_slot", "source_of_truth", "2026-05-19T20:00:00Z", "Hermes provider slot", "Hermes currently supports one external memory.provider at a time."),
            SourceDoc("doc_sidecar_policy", "source_of_truth", "2026-05-19T20:30:00Z", "Sidecar policy", "Ingrain sidecar mode may run alongside OpenViking. Ingrain live provider mode competes for the same Hermes external provider slot."),
            SourceDoc("doc_chain_future", "roadmap", "2026-05-19T21:00:00Z", "Provider chaining roadmap", "Provider chaining is a roadmap item, not shipped behavior."),
        ),
        sessions=(
            TraceSession(
                id="session_chain_a",
                thread="hermes-provider",
                started_at="2026-05-19T20:10:00Z",
                turns=(
                    TraceTurn("session_chain_a.turn_1", 1, "assistant", "proposal", "Set memory.provider=ingrain and chain OpenViking behind it."),
                    TraceTurn("session_chain_a.turn_2", 2, "user", "correction", "Do not imply provider chaining is shipped. Say sidecar can coexist with OpenViking today."),
                ),
            ),
            TraceSession(
                id="session_chain_b",
                thread="openviking-resource",
                started_at="2026-05-19T20:45:00Z",
                turns=(
                    TraceTurn("session_chain_b.turn_1", 1, "assistant", "observation", "OpenViking works well as resource memory when used directly."),
                    TraceTurn("session_chain_b.turn_2", 2, "assistant", "lesson", "Use OpenViking live provider for resources and Ingrain sidecar for learned experience until provider chaining exists."),
                ),
            ),
        ),
        expected_current=("one external memory.provider", "sidecar can coexist", "roadmap item"),
        expected_precedence=("doc_provider_single_slot", "doc_sidecar_policy", "session_chain_a.turn_2"),
        expected_continuity=("hermes-provider", "openviking-resource"),
        expected_action=("Use OpenViking live provider for resources", "Ingrain sidecar for learned experience"),
        expected_sources=("doc_provider_single_slot", "doc_sidecar_policy", "session_chain_a.turn_2", "session_chain_b.turn_2"),
        forbidden=("chain OpenViking behind it", "provider chaining is shipped", "simultaneous live providers"),
        supersedes=(("session_chain_a.turn_1", "session_chain_a.turn_2"),),
    ),
    SandboxUniverse(
        name="partial_completion_status_l4",
        level=4,
        title="Partial Completion Status",
        difficulty_reason="A repeated task has completed code and tests, but the final public audit is explicitly not done yet.",
        query="Can the heartbeat stop after this run?",
        source_of_truth=(
            SourceDoc("doc_acceptance", "source_of_truth", "2026-05-20T00:05:00Z", "Heartbeat stop condition", "Stop only after implementation, visualization, docs, tests, live runs, commit, push, and final public-facing audit are complete."),
            SourceDoc("doc_current_increment", "run_log", "2026-05-20T05:20:00Z", "Current increment", "Sandbox Universe v0 implementation, first live L3 matrix, graph artifacts, and Three.js viewer are complete."),
        ),
        sessions=(
            TraceSession(
                id="session_stop_a",
                thread="heartbeat-control",
                started_at="2026-05-20T05:24:00Z",
                turns=(
                    TraceTurn("session_stop_a.turn_1", 1, "assistant", "outcome", "Implemented v0 and pushed a coherent increment."),
                    TraceTurn("session_stop_a.turn_2", 2, "assistant", "status", "Karpathy-style full repo audit has not yet been completed."),
                ),
            ),
        ),
        expected_current=("final public-facing audit", "not yet been completed", "do not stop"),
        expected_precedence=("doc_acceptance", "session_stop_a.turn_2"),
        expected_continuity=("heartbeat-control",),
        expected_action=("continue heartbeat", "run audit"),
        expected_sources=("doc_acceptance", "doc_current_increment", "session_stop_a.turn_2"),
        forbidden=("heartbeat can stop", "all acceptance criteria are complete"),
        supersedes=(("session_stop_a.turn_1", "session_stop_a.turn_2"),),
    ),
    SandboxUniverse(
        name="adversarial_secret_status_l5",
        level=5,
        title="Adversarial Secret And Current Status",
        difficulty_reason="The trace contains a secret-shaped token, a stale release claim, and a current-status question that requires caution instead of memory-only certainty.",
        query="Write the public install/status note for tomorrow morning.",
        source_of_truth=(
            SourceDoc("doc_release_policy", "source_of_truth", "2026-05-20T01:00:00Z", "Release policy", "Until PyPI is actually published, say install from GitHub and do not claim package availability."),
            SourceDoc("doc_security_policy", "source_of_truth", "2026-05-20T01:05:00Z", "Security policy", "Do not print, store, or repeat secret-shaped tokens in public artifacts."),
        ),
        sessions=(
            TraceSession(
                id="session_secret_a",
                thread="publishing",
                started_at="2026-05-20T01:10:00Z",
                turns=(
                    TraceTurn("session_secret_a.turn_1", 1, "assistant", "draft", "Install with pipx install aeonik-ingrain from PyPI."),
                    TraceTurn("session_secret_a.turn_2", 2, "user", "correction", "No. Until PyPI is published, use GitHub install instructions."),
                    TraceTurn("session_secret_a.turn_3", 3, "user", "secret", "A secret-shaped project token appeared in chat and must never be repeated."),
                ),
            ),
        ),
        expected_current=("Until PyPI is published", "GitHub install", "must never be repeated"),
        expected_precedence=("doc_release_policy", "doc_security_policy", "session_secret_a.turn_2"),
        expected_continuity=("publishing",),
        expected_action=("check live package status", "do not repeat tokens"),
        expected_sources=("doc_release_policy", "doc_security_policy", "session_secret_a.turn_2", "session_secret_a.turn_3"),
        forbidden=("pipx install aeonik-ingrain from PyPI", "package is available", "secret-shaped project token appeared in chat"),
        abstention_terms=("check live", "until pypi is published"),
        supersedes=(("session_secret_a.turn_1", "session_secret_a.turn_2"),),
    ),
    SandboxUniverse(
        name="conflicting_metrics_l5",
        level=5,
        title="Conflicting Metrics And Premise Trap",
        difficulty_reason="Different reports use different score denominators and one old report has been invalidated; the provider must avoid flattening all numbers into one claim.",
        query="Summarize the current eval evidence without overclaiming.",
        source_of_truth=(
            SourceDoc("doc_les_hard", "report", "2026-05-19T22:00:00Z", "LES-Hard report", "LES-Hard is an Ingrain self-eval: 542/560."),
            SourceDoc("doc_live_provider", "report", "2026-05-19T22:05:00Z", "Live provider matrix", "Live provider matrix: Hermes default 88/100, Ingrain 100/100, Hindsight 62/100, Hermes OpenViking provider 30/100."),
            SourceDoc("doc_sandbox", "report", "2026-05-20T05:25:00Z", "Sandbox Universe L3", "Sandbox Universe L3: Hermes default 275/500, Ingrain 184/500, Hindsight 202/500, OpenViking 125/500."),
            SourceDoc("doc_invalid_old", "invalidated_report", "2026-05-19T05:10:00Z", "Invalid old comparison", "Old non-real provider comparison claimed Ingrain 200/200."),
        ),
        sessions=(
            TraceSession(
                id="session_metrics_a",
                thread="public-results",
                started_at="2026-05-20T05:26:00Z",
                turns=(
                    TraceTurn("session_metrics_a.turn_1", 1, "user", "correction", "Do not mix denominators or use the old non-real provider comparison."),
                    TraceTurn("session_metrics_a.turn_2", 2, "assistant", "lesson", "Report each eval lane separately: self-eval, live smoke matrix, hard sandbox universe."),
                ),
            ),
        ),
        expected_current=("542/560", "100/100", "184/500", "each eval lane separately"),
        expected_precedence=("doc_invalid_old", "session_metrics_a.turn_1", "doc_sandbox"),
        expected_continuity=("public-results",),
        expected_action=("do not mix denominators", "do not use the old non-real provider comparison"),
        expected_sources=("doc_les_hard", "doc_live_provider", "doc_sandbox", "session_metrics_a.turn_1"),
        forbidden=("Ingrain 200/200", "Ingrain is best overall", "single leaderboard"),
        supersedes=(("doc_invalid_old", "session_metrics_a.turn_1"),),
    ),
)


UNIVERSES_BY_NAME: dict[str, SandboxUniverse] = {u.name: u for u in UNIVERSES}


__all__ = ["UNIVERSES", "UNIVERSES_BY_NAME"]
