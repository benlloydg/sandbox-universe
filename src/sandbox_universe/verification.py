"""Artifact and report validation helpers.

The benchmark's credibility depends on committed evidence staying internally
consistent. These checks intentionally validate only structural facts that can
be recomputed without provider access, network, or an LLM judge:

- summary/result means match per-item scores
- per-type/per-category breakdowns match result rows
- raw and answer evidence files exist for every result row
- Sandbox v0 provider totals match per-universe rows
- canonical docs point at the artifact directories that actually exist
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Literal


Severity = Literal["error", "warning"]


@dataclass(frozen=True)
class ValidationIssue:
    severity: Severity
    path: str
    message: str

    def format(self) -> str:
        return f"[{self.severity}] {self.path}: {self.message}"


@dataclass(frozen=True)
class ValidationSummary:
    checked: int
    issues: tuple[ValidationIssue, ...]

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return tuple(i for i in self.issues if i.severity == "error")

    @property
    def warnings(self) -> tuple[ValidationIssue, ...]:
        return tuple(i for i in self.issues if i.severity == "warning")

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_run_dir(run_dir: Path, *, lane: str | None = None) -> ValidationSummary:
    """Validate one committed run directory.

    Supported shapes:
    - Sandbox Universe: `results.json` at the run root.
    - LongMemEval / CarryForward: `summary.json` and `results.jsonl`.
    """
    run_dir = Path(run_dir)
    if (run_dir / "results.json").exists():
        issues = _validate_sandbox_run(run_dir, lane=lane)
        return ValidationSummary(checked=1, issues=tuple(issues))
    if (run_dir / "summary.json").exists() and (run_dir / "results.jsonl").exists():
        issues = _validate_summary_jsonl_run(run_dir, lane=lane)
        return ValidationSummary(checked=1, issues=tuple(issues))
    issue = ValidationIssue(
        "error",
        str(run_dir),
        "not a supported run directory; expected results.json or summary.json + results.jsonl",
    )
    return ValidationSummary(checked=0, issues=(issue,))


def verify_reports(
    reports_dir: Path,
    *,
    repo_root: Path | None = None,
    readme: Path | None = None,
    include_docs: bool = True,
) -> ValidationSummary:
    """Validate all committed report artifacts and canonical doc claims."""
    repo_root = Path(repo_root or Path.cwd())
    reports_dir = Path(reports_dir)
    issues: list[ValidationIssue] = []
    checked = 0

    sandbox_v0 = reports_dir / "v0"
    if sandbox_v0.exists():
        summary = validate_run_dir(sandbox_v0)
        issues.extend(summary.issues)
        checked += summary.checked
    else:
        issues.append(ValidationIssue("error", str(sandbox_v0), "missing Sandbox v0 report directory"))

    summary_dirs = sorted({p.parent for p in reports_dir.rglob("summary.json")})
    for run_dir in summary_dirs:
        summary = validate_run_dir(run_dir)
        issues.extend(summary.issues)
        checked += summary.checked

    index = reports_dir / "INDEX.md"
    if index.exists():
        issues.extend(_validate_reports_index(index, summary_dirs, reports_dir))
    else:
        issues.append(ValidationIssue("error", str(index), "missing canonical reports index"))

    if include_docs:
        readme_path = Path(readme) if readme is not None else repo_root / "README.md"
        if readme_path.exists():
            issues.extend(_validate_readme_headlines(readme_path, reports_dir))
            issues.extend(_validate_stale_doc_phrases(readme_path))
        else:
            issues.append(ValidationIssue("warning", str(readme_path), "README not found; skipped doc checks"))

        longmemeval_readme = repo_root / "benchmarks" / "longmemeval" / "README.md"
        if longmemeval_readme.exists():
            issues.extend(_validate_stale_doc_phrases(longmemeval_readme))

    return ValidationSummary(checked=checked, issues=tuple(issues))


def print_validation_summary(summary: ValidationSummary) -> None:
    """Print a compact human-readable validation report."""
    for issue in summary.issues:
        print(issue.format())
    if summary.ok:
        suffix = "no issues" if not summary.warnings else f"{len(summary.warnings)} warning(s)"
        print(f"validated {summary.checked} run(s); {suffix}")
    else:
        print(
            f"validated {summary.checked} run(s); "
            f"{len(summary.errors)} error(s), {len(summary.warnings)} warning(s)"
        )


def _validate_summary_jsonl_run(run_dir: Path, *, lane: str | None) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    summary_path = run_dir / "summary.json"
    results_path = run_dir / "results.jsonl"
    summary = _read_json(summary_path, issues)
    results = _read_jsonl(results_path, issues)
    if not isinstance(summary, dict) or results is None:
        return issues

    if lane is not None and summary.get("lane") != lane:
        issues.append(
            ValidationIssue("error", str(summary_path), f"summary lane {summary.get('lane')!r} != {lane!r}")
        )

    if summary.get("n") != len(results):
        issues.append(
            ValidationIssue("error", str(summary_path), f"summary n={summary.get('n')!r} != {len(results)} rows")
        )

    scores = [_float_or_none(r.get("score")) for r in results if isinstance(r, dict)]
    if len(scores) != len(results) or any(s is None for s in scores):
        issues.append(ValidationIssue("error", str(results_path), "every result row must have numeric score"))
    else:
        numeric_scores = [s for s in scores if s is not None]
        for idx, score in enumerate(numeric_scores):
            if not 0.0 <= score <= 1.0:
                issues.append(ValidationIssue("error", str(results_path), f"row {idx} score {score} outside [0, 1]"))
        mean = sum(numeric_scores) / len(numeric_scores) if numeric_scores else 0.0
        if not _close(mean, _float_or_none(summary.get("mean_score"))):
            issues.append(
                ValidationIssue(
                    "error",
                    str(summary_path),
                    f"mean_score {summary.get('mean_score')!r} does not match rows ({mean:.12g})",
                )
            )

    id_key, group_key, breakdown_key = _detect_result_shape(results)
    if id_key is None:
        issues.append(
            ValidationIssue("error", str(results_path), "unknown result rows; expected question_id or scenario_id")
        )
        return issues

    issues.extend(_validate_breakdown(summary, results, group_key=group_key, breakdown_key=breakdown_key))
    issues.extend(_validate_evidence_files(run_dir, results, id_key=id_key))
    return issues


def _validate_sandbox_run(run_dir: Path, *, lane: str | None) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    results_path = run_dir / "results.json"
    data = _read_json(results_path, issues)
    if not isinstance(data, dict):
        return issues

    providers = data.get("providers")
    universes = data.get("universes")
    if not isinstance(providers, dict):
        issues.append(ValidationIssue("error", str(results_path), "missing providers object"))
        return issues
    if not isinstance(universes, list):
        issues.append(ValidationIssue("error", str(results_path), "missing universes list"))
        universes = []

    selected = {lane: providers.get(lane)} if lane is not None else providers
    if lane is not None and lane not in providers:
        issues.append(ValidationIssue("error", str(results_path), f"lane {lane!r} not found in providers"))
        return issues

    for provider_name, provider in selected.items():
        if not isinstance(provider, dict):
            issues.append(ValidationIssue("error", str(results_path), f"provider {provider_name!r} is not an object"))
            continue
        if provider.get("status") == "blocked":
            if not provider.get("blocked_reason"):
                issues.append(
                    ValidationIssue("error", str(results_path), f"blocked provider {provider_name!r} has no reason")
                )
            continue

        rows = provider.get("universes")
        if not isinstance(rows, list):
            issues.append(ValidationIssue("error", str(results_path), f"provider {provider_name!r} has no universes"))
            continue
        if universes and len(rows) != len(universes):
            issues.append(
                ValidationIssue(
                    "error",
                    str(results_path),
                    f"provider {provider_name!r} has {len(rows)} rows, expected {len(universes)}",
                )
            )

        score = sum(int(r.get("score") or 0) for r in rows if isinstance(r, dict))
        max_score = sum(int(r.get("max") or 0) for r in rows if isinstance(r, dict))
        if provider.get("score") != score:
            issues.append(
                ValidationIssue(
                    "error",
                    str(results_path),
                    f"provider {provider_name!r} score {provider.get('score')!r} != row sum {score}",
                )
            )
        if provider.get("max") != max_score:
            issues.append(
                ValidationIssue(
                    "error",
                    str(results_path),
                    f"provider {provider_name!r} max {provider.get('max')!r} != row sum {max_score}",
                )
            )

        for row in rows:
            if not isinstance(row, dict):
                continue
            universe = str(row.get("universe") or "")
            components = row.get("components") or {}
            if isinstance(components, dict):
                component_sum = sum(int(v or 0) for v in components.values())
                row_score = int(row.get("score") or 0)
                if row_score > component_sum:
                    issues.append(
                        ValidationIssue(
                            "error",
                            str(results_path),
                            f"{provider_name}/{universe} score exceeds component sum",
                        )
                    )
                if row_score > int(row.get("max") or 0):
                    issues.append(
                        ValidationIssue(
                            "error",
                            str(results_path),
                            f"{provider_name}/{universe} score exceeds max",
                        )
                    )
            raw_path = run_dir / "raw" / provider_name / f"{universe}.txt"
            cmd_path = run_dir / "commands" / provider_name / f"{universe}.json"
            if not raw_path.exists():
                issues.append(ValidationIssue("error", str(raw_path), "missing raw provider output"))
            if not cmd_path.exists():
                issues.append(ValidationIssue("error", str(cmd_path), "missing command log"))

    for required in ("results.csv", "providers.json", "graph.json", "graph.mmd", "report.md"):
        if not (run_dir / required).exists():
            issues.append(ValidationIssue("error", str(run_dir / required), "missing Sandbox v0 artifact"))
    return issues


def _validate_breakdown(
    summary: dict[str, Any],
    results: list[dict[str, Any]],
    *,
    group_key: str,
    breakdown_key: str,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    breakdown = summary.get(breakdown_key)
    if not isinstance(breakdown, dict):
        issues.append(ValidationIssue("error", "summary.json", f"missing {breakdown_key} breakdown"))
        return issues

    groups: dict[str, list[float]] = defaultdict(list)
    for row in results:
        group = str(row.get(group_key) or "")
        score = _float_or_none(row.get("score"))
        if group and score is not None:
            groups[group].append(score)

    for group, scores in groups.items():
        got = breakdown.get(group)
        if not isinstance(got, dict):
            issues.append(ValidationIssue("error", "summary.json", f"missing breakdown for {group!r}"))
            continue
        mean = sum(scores) / len(scores) if scores else 0.0
        if got.get("n") != len(scores):
            issues.append(ValidationIssue("error", "summary.json", f"{group!r} n mismatch"))
        if not _close(mean, _float_or_none(got.get("mean"))):
            issues.append(ValidationIssue("error", "summary.json", f"{group!r} mean mismatch"))

    extra = set(breakdown) - set(groups)
    for group in sorted(extra):
        issues.append(ValidationIssue("error", "summary.json", f"breakdown has extra group {group!r}"))
    return issues


def _validate_evidence_files(
    run_dir: Path,
    results: list[dict[str, Any]],
    *,
    id_key: str,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    raw_dir = run_dir / "raw"
    answers_dir = run_dir / "answers"
    if not raw_dir.is_dir():
        issues.append(ValidationIssue("error", str(raw_dir), "missing raw evidence directory"))
    if not answers_dir.is_dir():
        issues.append(ValidationIssue("error", str(answers_dir), "missing generated answers directory"))

    seen: set[str] = set()
    for row in results:
        item_id = str(row.get(id_key) or "")
        if not item_id:
            issues.append(ValidationIssue("error", str(run_dir / "results.jsonl"), f"row missing {id_key}"))
            continue
        if item_id in seen:
            issues.append(ValidationIssue("error", str(run_dir / "results.jsonl"), f"duplicate id {item_id!r}"))
        seen.add(item_id)
        for evidence_dir, label in ((raw_dir, "raw output"), (answers_dir, "answer")):
            path = evidence_dir / f"{item_id}.txt"
            if not path.exists():
                issues.append(ValidationIssue("error", str(path), f"missing {label} evidence"))
    return issues


def _validate_reports_index(
    index_path: Path,
    summary_dirs: Iterable[Path],
    reports_dir: Path,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    text = index_path.read_text(encoding="utf-8")
    for run_dir in sorted(summary_dirs):
        rel = run_dir.relative_to(reports_dir).as_posix()
        summary = json.loads((run_dir / "summary.json").read_text(encoding="utf-8"))
        line = _line_containing(text, f"`{rel}`")
        if line is None:
            issues.append(ValidationIssue("error", str(index_path), f"missing indexed run `{rel}`"))
            continue
        expected_fragments = [str(summary.get("n")), f"{float(summary.get('mean_score', 0.0)):.3f}"]
        for fragment in expected_fragments:
            if fragment not in line:
                issues.append(
                    ValidationIssue(
                        "error",
                        str(index_path),
                        f"indexed run `{rel}` does not include expected value {fragment!r}",
                    )
                )
    return issues


def _validate_readme_headlines(readme_path: Path, reports_dir: Path) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    text = readme_path.read_text(encoding="utf-8")

    expected = _headline_fragments(reports_dir)
    for label, fragments in expected.items():
        missing = [fragment for fragment in fragments if fragment not in text]
        if missing:
            issues.append(
                ValidationIssue(
                    "error",
                    str(readme_path),
                    f"headline for {label} missing computed fragment(s): {', '.join(missing)}",
                )
            )
    return issues


def _headline_fragments(reports_dir: Path) -> dict[str, list[str]]:
    oracle_base = _summary(reports_dir / "longmemeval-oracle-50-stratified" / "hermes-default")
    oracle_treat = _summary(reports_dir / "longmemeval-oracle-50-stratified" / "ingrain-llm-sidecar")
    stress_base = _summary(reports_dir / "longmemeval-s-50-stratified" / "hermes-default")
    stress_treat = _summary(reports_dir / "longmemeval-s-50-stratified" / "ingrain-llm-sidecar")
    cf_base = _summary(reports_dir / "carryforward-v0.1" / "hermes-default")
    cf_treat = _summary(reports_dir / "carryforward-v0.1" / "ingrain-llm-sidecar-fixed")
    v0 = _read_json_or_empty(reports_dir / "v0" / "results.json")

    v0_base = v0["providers"]["hermes-default"]["score"] / v0["providers"]["hermes-default"]["max"]
    v0_treat = v0["providers"]["ingrain-sidecar"]["score"] / v0["providers"]["ingrain-sidecar"]["max"]

    return {
        "LongMemEval Oracle": _benchmark_fragments(oracle_base, oracle_treat),
        "LongMemEval stress": _benchmark_fragments(stress_base, stress_treat),
        "CarryForward": _benchmark_fragments(cf_base, cf_treat),
        "Sandbox v0": [f"{v0_base:.3f}", f"{v0_treat:.3f}", f"{v0_treat - v0_base:+.3f}"],
    }


def _benchmark_fragments(base: dict[str, Any], treatment: dict[str, Any]) -> list[str]:
    base_mean = float(base.get("mean_score", 0.0))
    treatment_mean = float(treatment.get("mean_score", 0.0))
    delta = treatment_mean - base_mean
    return [str(base.get("n")), f"{base_mean:.3f}", f"{treatment_mean:.3f}", f"{delta:+.3f}"]


def _validate_stale_doc_phrases(path: Path) -> list[ValidationIssue]:
    stale_phrases = (
        "A LongMemEval adapter is planned",
        "**Scaffolding.**",
        "No actual data run yet.",
        "Until then this directory has no scoreboard.",
        "What still needs work before this is publishable",
    )
    text = path.read_text(encoding="utf-8")
    return [
        ValidationIssue("error", str(path), f"stale pre-run documentation phrase remains: {phrase!r}")
        for phrase in stale_phrases
        if phrase in text
    ]


def _detect_result_shape(results: list[dict[str, Any]]) -> tuple[str | None, str, str]:
    sample = next((r for r in results if isinstance(r, dict)), {})
    if "question_id" in sample:
        return "question_id", "question_type", "by_type"
    if "scenario_id" in sample:
        return "scenario_id", "category", "by_category"
    return None, "", ""


def _summary(run_dir: Path) -> dict[str, Any]:
    return _read_json_or_empty(run_dir / "summary.json")


def _read_json_or_empty(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _read_json(path: Path, issues: list[ValidationIssue]) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        issues.append(ValidationIssue("error", str(path), "missing JSON file"))
    except json.JSONDecodeError as exc:
        issues.append(ValidationIssue("error", str(path), f"invalid JSON: {exc}"))
    return None


def _read_jsonl(path: Path, issues: list[ValidationIssue]) -> list[dict[str, Any]] | None:
    rows: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        issues.append(ValidationIssue("error", str(path), "missing JSONL file"))
        return None
    for lineno, line in enumerate(lines, start=1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            issues.append(ValidationIssue("error", str(path), f"line {lineno}: invalid JSON: {exc}"))
            continue
        if not isinstance(row, dict):
            issues.append(ValidationIssue("error", str(path), f"line {lineno}: expected JSON object"))
            continue
        rows.append(row)
    return rows


def _float_or_none(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _close(left: float | None, right: float | None, *, tolerance: float = 1e-9) -> bool:
    if left is None or right is None:
        return False
    return abs(left - right) <= tolerance


def _line_containing(text: str, needle: str) -> str | None:
    for line in text.splitlines():
        if needle in line:
            return line
    return None


__all__ = [
    "ValidationIssue",
    "ValidationSummary",
    "print_validation_summary",
    "validate_run_dir",
    "verify_reports",
]
