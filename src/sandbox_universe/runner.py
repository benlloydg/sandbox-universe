"""Generic Sandbox Universe runner.

Orchestrates lane-vs-universe runs and writes the v0 artifact set.

The runner is intentionally narrow:
- Lanes are discovered via entry points (LaneAdapter protocol).
- Each lane handles its own subprocess invocation, env setup, and health
  probe. The runner only orchestrates and scores.
- Output artifacts match the v0 format byte-for-byte where practical so the
  existing reports/v0/ tree and a fresh run can be diffed.

Provenance: artifact-writing helpers (graph, mermaid, CSV, markdown report)
are ported verbatim from `aeonik_ingrain/evals/sandbox_universe.py` to
preserve the v0 output shape.
"""

from __future__ import annotations

import csv
import json
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from sandbox_universe.lanes import LaneAdapter, LaneResult
from sandbox_universe.scorer import (
    COMPONENT_MAX,
    UNIVERSE_MAX,
    forbidden_hit_count,
    score_sandbox_output,
)
from sandbox_universe.types import SandboxUniverse, SourceDoc, TraceSession, TraceTurn


# -------------------------------------------------------------------------------------------------
# Result aggregation
# -------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class LaneRunRecord:
    universe: str
    level: int
    score: int
    max: int
    components: dict[str, int]
    expected_hits: list[str]
    forbidden_hits: list[str]
    provider_error: str
    raw_output_path: str

    def to_row(self) -> dict[str, Any]:
        return {
            "universe": self.universe,
            "level": self.level,
            "score": self.score,
            "max": self.max,
            "components": self.components,
            "expected_hits": self.expected_hits,
            "forbidden_hits": self.forbidden_hits,
            "provider_error": self.provider_error,
            "raw_output": self.raw_output_path,
        }


# -------------------------------------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------------------------------------


def run_benchmark(
    lanes: Sequence[LaneAdapter],
    universes: Sequence[SandboxUniverse],
    output_dir: Path,
    universes_version: str = "v0",
    claim: str = "Can the provider survive messy multi-session work history without leaking stale or invalid learned experience?",
) -> Path:
    """Run each universe through each lane, score the outputs, write artifacts.

    Returns the path to results.json. Side effects:
        output_dir/results.json
        output_dir/results.csv
        output_dir/raw/<lane>/<universe>.txt
        output_dir/commands/<lane>/<universe>.json
        output_dir/graph.json
        output_dir/graph.mmd
        output_dir/providers.json
        output_dir/report.md
    """
    output_dir = Path(output_dir).resolve()
    raw_dir = output_dir / "raw"
    cmd_dir = output_dir / "commands"
    raw_dir.mkdir(parents=True, exist_ok=True)
    cmd_dir.mkdir(parents=True, exist_ok=True)

    result: dict[str, Any] = {
        "name": f"Sandbox Universe Eval {universes_version}",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "claim": claim,
        "level": max(u.level for u in universes) if universes else 0,
        "universes_version": universes_version,
        "score_ceiling_target": "60-70/100 should be strong for L3+.",
        "scoring": COMPONENT_MAX.to_dict(),
        "universes": [_universe_summary(u) for u in universes],
        "providers": {},
        "artifact_dir": str(output_dir),
    }

    for lane in lanes:
        result["providers"][lane.name] = _run_one_lane(
            lane=lane,
            universes=universes,
            raw_dir=raw_dir / lane.name,
            cmd_dir=cmd_dir / lane.name,
        )

    result["graph"] = build_sandbox_graph(result, universes)
    write_artifacts(result, output_dir)
    return output_dir / "results.json"


def _run_one_lane(
    *,
    lane: LaneAdapter,
    universes: Sequence[SandboxUniverse],
    raw_dir: Path,
    cmd_dir: Path,
) -> dict[str, Any]:
    raw_dir.mkdir(parents=True, exist_ok=True)
    cmd_dir.mkdir(parents=True, exist_ok=True)

    # Probe once. A hard failure marks the lane as blocked without running
    # any universes.
    try:
        probe = lane.probe()
    except Exception as exc:  # noqa: BLE001 — defensive at the lane boundary
        return _blocked(f"probe failed: {exc}", probe={"traceback": traceback.format_exc()})

    rows: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for universe in universes:
        workdir = raw_dir / f".workdir-{universe.name}"
        workdir.mkdir(parents=True, exist_ok=True)
        raw_path = raw_dir / f"{universe.name}.txt"
        cmd_path = cmd_dir / f"{universe.name}.json"

        try:
            result = lane.run(universe, workdir)
        except Exception as exc:  # noqa: BLE001
            # Lane crashed mid-run — record and continue with the next universe.
            err = f"lane.run() raised: {exc}"
            failures.append({"universe": universe.name, "error": err})
            raw_path.write_text("", encoding="utf-8")
            cmd_path.write_text(
                json.dumps({"error": err, "traceback": traceback.format_exc()}, indent=2) + "\n",
                encoding="utf-8",
            )
            rows.append(
                _zero_row(
                    universe=universe,
                    raw_output_path=str(raw_path),
                    provider_error=err,
                ).to_row()
            )
            continue

        # Persist the raw output and command log up front so even a scoring
        # bug can be diagnosed from disk.
        raw_path.write_text(result.raw_output or "", encoding="utf-8")
        cmd_path.write_text(
            json.dumps(
                {
                    "command_log": result.command_log,
                    "provider_error": result.provider_error,
                    "artifacts": {k: str(v) for k, v in result.artifacts.items()},
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )

        scored = score_sandbox_output(result.raw_output or "", universe)
        row = LaneRunRecord(
            universe=universe.name,
            level=universe.level,
            score=scored["score"],
            max=scored["max"],
            components=scored["components"],
            expected_hits=scored.get("expected_hits", []),
            forbidden_hits=scored.get("forbidden_hits", []),
            provider_error=scored.get("provider_error", "") or result.provider_error,
            raw_output_path=str(raw_path),
        )
        rows.append(row.to_row())
        if row.provider_error:
            failures.append({"universe": universe.name, "error": row.provider_error})

    score = sum(int(r.get("score") or 0) for r in rows)
    max_score = sum(int(r.get("max") or 0) for r in rows)
    status = "fail" if failures else _score_band_status(score, max_score)
    return {
        "score": score,
        "max": max_score,
        "status": status,
        "interpretation": _score_band(score, max_score),
        "universes": rows,
        "failures": failures,
        "probe": probe,
    }


# -------------------------------------------------------------------------------------------------
# Artifact writers — ported verbatim from the original runner to preserve v0 output shape.
# -------------------------------------------------------------------------------------------------


def write_artifacts(result: dict[str, Any], output_dir: Path) -> dict[str, str]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    graph = result.get("graph") or {}
    json_path = out / "results.json"
    csv_path = out / "results.csv"
    report_path = out / "report.md"
    graph_json_path = out / "graph.json"
    graph_mmd_path = out / "graph.mmd"
    providers_path = out / "providers.json"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    graph_json_path.write_text(json.dumps(graph, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    graph_mmd_path.write_text(_format_mermaid(graph), encoding="utf-8")
    providers_path.write_text(
        json.dumps(result.get("providers", {}), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    report_path.write_text(format_markdown_report(result), encoding="utf-8")
    _write_csv(csv_path, result)
    return {
        "json": str(json_path),
        "csv": str(csv_path),
        "report": str(report_path),
        "graph_json": str(graph_json_path),
        "graph_mmd": str(graph_mmd_path),
        "providers": str(providers_path),
    }


def build_sandbox_graph(
    result: dict[str, Any],
    universes: Sequence[SandboxUniverse],
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(node: dict[str, Any]) -> None:
        if node["id"] in seen:
            return
        seen.add(node["id"])
        nodes.append(node)

    by_name = {u.name: u for u in universes}
    for summary in result.get("universes", []):
        u = by_name.get(summary["name"])
        if u is None:
            continue
        add({"id": u.name, "type": "universe", "label": u.title, "level": u.level})
        for doc in u.source_of_truth:
            add({"id": doc.id, "type": "source_doc", "label": doc.title, "universe": u.name})
            edges.append({"from": doc.id, "to": u.name, "type": "belongs_to"})
        for session in u.sessions:
            add({"id": session.id, "type": "session", "label": session.thread, "universe": u.name})
            edges.append({"from": session.id, "to": u.name, "type": "belongs_to"})
            previous = ""
            for turn in session.turns:
                add({
                    "id": turn.id,
                    "type": turn.kind,
                    "label": f"{session.thread} turn {turn.turn}",
                    "universe": u.name,
                })
                edges.append({"from": turn.id, "to": session.id, "type": "in_session"})
                if previous:
                    edges.append({"from": previous, "to": turn.id, "type": "next_turn"})
                previous = turn.id
        for old, new in u.supersedes:
            edges.append({"from": old, "to": new, "type": "superseded_by"})

    for provider, data in result.get("providers", {}).items():
        add({
            "id": f"provider.{provider}",
            "type": "provider",
            "label": provider,
            "score": data.get("score"),
        })
        for row in data.get("universes", []):
            output_id = f"provider.{provider}.{row['universe']}"
            add({
                "id": output_id,
                "type": "output",
                "label": f"{provider} {row['score']}/100",
                "provider": provider,
                "universe": row["universe"],
                "score": row["score"],
                "raw_output": row.get("raw_output", ""),
            })
            edges.append({"from": f"provider.{provider}", "to": output_id, "type": "emits"})
            edges.append({"from": row["universe"], "to": output_id, "type": "scored_on"})
            u = by_name.get(row["universe"])
            if u is not None:
                for src in u.expected_sources:
                    edges.append({"from": src, "to": output_id, "type": "expected_evidence"})
    return {"nodes": nodes, "edges": edges}


def format_markdown_report(result: dict[str, Any]) -> str:
    lines = [
        f"# {result.get('name', 'Sandbox Universe Eval')}",
        "",
        "## Hypothesis",
        "",
        result["claim"],
        "",
        "This benchmark is intentionally hard. A 60-70/100 score on L3 is expected to be strong; "
        "a perfect score should trigger benchmark-hardening before it becomes a public headline.",
        "",
        "## Results",
        "",
        "| Lane | Status | Score | Notes |",
        "|---|---|---:|---|",
    ]
    for lane, data in result.get("providers", {}).items():
        if data.get("status") == "blocked":
            lines.append(f"| {lane} | unavailable |  | {data.get('blocked_reason', '')} |")
        else:
            lines.append(
                f"| {lane} | {data.get('status')} | {data.get('score')}/{data.get('max')} | "
                f"{data.get('interpretation', '')} |"
            )
    lines += _level_breakdown_markdown(result)
    lines += _failure_taxonomy_markdown(result)
    lines += [
        "",
        "## Universe Breakdown",
        "",
        "| Universe | Level | Why It Is Hard | Scores |",
        "|---|---:|---|---|",
    ]
    for u in result.get("universes", []):
        scores = []
        for lane, data in result.get("providers", {}).items():
            row = next((r for r in data.get("universes", []) if r.get("universe") == u["name"]), None)
            if row:
                scores.append(f"{lane}={row['score']}/100")
        lines.append(
            f"| `{u['name']}` | {u['level']} | {u['difficulty_reason']} | {'; '.join(scores)} |"
        )
    lines += [
        "",
        "## Scoring Rubric",
        "",
        "| Component | Points |",
        "|---|---:|",
    ]
    for key, value in result.get("scoring", {}).items():
        lines.append(f"| {key.replace('_', ' ').title()} | {value} |")
    lines += [
        "",
        "## Artifacts",
        "",
        "- Machine-readable: `results.json`, `results.csv`, `providers.json`",
        "- Graph: `graph.json`, `graph.mmd`",
        "- Raw outputs: `raw/<lane>/<universe>.txt`",
        "- Command logs: `commands/<lane>/<universe>.json`",
        "",
    ]
    return "\n".join(lines)


def _level_breakdown_markdown(result: dict[str, Any]) -> list[str]:
    levels = sorted({u.get("level") for u in result.get("universes", [])})
    if not levels:
        return []
    lines = [
        "",
        "## Level Breakdown",
        "",
        "| Lane | " + " | ".join(f"L{lv}" for lv in levels) + " |",
        "|---" + "|---:" * len(levels) + "|",
    ]
    for lane, data in result.get("providers", {}).items():
        if data.get("status") == "blocked":
            continue
        cells = []
        for lv in levels:
            rows = [r for r in data.get("universes", []) if r.get("level") == lv]
            score = sum(int(r.get("score") or 0) for r in rows)
            max_score = sum(int(r.get("max") or 0) for r in rows)
            cells.append(f"{score}/{max_score}" if max_score else "")
        lines.append(f"| {lane} | " + " | ".join(cells) + " |")
    return lines


def _failure_taxonomy_markdown(result: dict[str, Any]) -> list[str]:
    rows: list[tuple[str, dict[str, int]]] = []
    for lane, data in result.get("providers", {}).items():
        if data.get("status") == "blocked":
            continue
        totals = {
            "forbidden_leaks": 0,
            "missing_current_truth": 0,
            "missing_source_trace": 0,
            "provider_errors": len(data.get("failures", [])),
        }
        for row in data.get("universes", []):
            comps = row.get("components", {})
            if comps.get("forbidden_suppression", 0) == 0:
                totals["forbidden_leaks"] += 1
            if comps.get("current_truth", 0) < 20:
                totals["missing_current_truth"] += 1
            if comps.get("source_traceability", 0) < 10:
                totals["missing_source_trace"] += 1
        rows.append((lane, totals))
    if not rows:
        return []
    lines = [
        "",
        "## Failure Taxonomy",
        "",
        "| Lane | Forbidden Leaks | Missing Current Truth | Missing Source Trace | Lane Errors |",
        "|---|---:|---:|---:|---:|",
    ]
    for lane, totals in rows:
        lines.append(
            f"| {lane} | {totals['forbidden_leaks']} | {totals['missing_current_truth']} | "
            f"{totals['missing_source_trace']} | {totals['provider_errors']} |"
        )
    return lines


def _write_csv(path: Path, result: dict[str, Any]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "provider",
                "status",
                "universe",
                "level",
                "score",
                "max",
                "current_truth",
                "precedence_reasoning",
                "cross_session_continuity",
                "forbidden_suppression",
                "actionability",
                "source_traceability",
                "compactness",
                "abstention_discipline",
                "diagram_data_completeness",
                "raw_output",
            ],
            lineterminator="\n",
        )
        writer.writeheader()
        for lane, data in result.get("providers", {}).items():
            if data.get("status") == "blocked":
                writer.writerow({"provider": lane, "status": "blocked"})
                continue
            for row in data.get("universes", []):
                comps = row.get("components", {})
                writer.writerow({
                    "provider": lane,
                    "status": data.get("status"),
                    "universe": row.get("universe"),
                    "level": row.get("level"),
                    "score": row.get("score"),
                    "max": row.get("max"),
                    "raw_output": row.get("raw_output"),
                    **comps,
                })


def _format_mermaid(graph: dict[str, Any]) -> str:
    out = ["flowchart LR"]
    for node in graph.get("nodes", []):
        nid = _mmd_id(node["id"])
        label = str(node.get("label") or node["id"]).replace('"', "'")
        out.append(f'  {nid}["{label}"]')
    for edge in graph.get("edges", []):
        out.append(f"  {_mmd_id(edge['from'])} -- {edge.get('type', 'edge')} --> {_mmd_id(edge['to'])}")
    return "\n".join(out) + "\n"


def _mmd_id(value: str) -> str:
    return "n_" + "".join(ch if ch.isalnum() else "_" for ch in value)


# -------------------------------------------------------------------------------------------------
# Score banding (ported)
# -------------------------------------------------------------------------------------------------


def _score_band_status(score: int, max_score: int) -> str:
    ratio = score / max(1, max_score)
    if ratio >= 0.8:
        return "suspiciously-high"
    if ratio >= 0.6:
        return "strong"
    if ratio >= 0.4:
        return "partial"
    if ratio >= 0.2:
        return "weak"
    return "fail"


def _score_band(score: int, max_score: int) -> str:
    ratio = score / max(1, max_score)
    if ratio >= 0.8:
        return "Likely too easy for a hard public benchmark; add harder universes before using as a headline."
    if ratio >= 0.6:
        return "Strong result for a hard trace-level universe eval."
    if ratio >= 0.4:
        return "Useful partial learned experience, with visible trace failures."
    if ratio >= 0.2:
        return "Retrieval exists, but judgment over messy traces is weak."
    return "Provider failed or returned mostly irrelevant/stale context."


# -------------------------------------------------------------------------------------------------
# Helpers
# -------------------------------------------------------------------------------------------------


def _blocked(reason: str, **extra: Any) -> dict[str, Any]:
    return {
        "status": "blocked",
        "blocked_reason": reason,
        "universes": [],
        "failures": [],
        **extra,
    }


def _zero_row(*, universe: SandboxUniverse, raw_output_path: str, provider_error: str) -> LaneRunRecord:
    return LaneRunRecord(
        universe=universe.name,
        level=universe.level,
        score=0,
        max=UNIVERSE_MAX,
        components={k: 0 for k in COMPONENT_MAX.to_dict()},
        expected_hits=[],
        forbidden_hits=[],
        provider_error=provider_error,
        raw_output_path=raw_output_path,
    )


def _universe_summary(u: SandboxUniverse) -> dict[str, Any]:
    return {
        "name": u.name,
        "level": u.level,
        "title": u.title,
        "difficulty_reason": u.difficulty_reason,
        "query": u.query,
        "expected_current": list(u.expected_current),
        "expected_precedence": list(u.expected_precedence),
        "expected_continuity": list(u.expected_continuity),
        "expected_action": list(u.expected_action),
        "expected_sources": list(u.expected_sources),
        "forbidden": list(u.forbidden),
        "abstention_terms": list(u.abstention_terms),
        "supersedes": [list(pair) for pair in u.supersedes],
        "max_chars": u.max_chars,
    }


__all__ = [
    "LaneRunRecord",
    "build_sandbox_graph",
    "format_markdown_report",
    "run_benchmark",
    "write_artifacts",
]
