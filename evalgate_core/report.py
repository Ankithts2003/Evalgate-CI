from __future__ import annotations

from evalgate_core.schemas import EvaluationResult, GateReport


def result_to_markdown(result: EvaluationResult) -> str:
    lines = [
        f"# EvalGate Report: {result.dataset_name} v{result.dataset_version}",
        "",
        f"- Target: `{result.target_url}`",
        f"- Git SHA: `{result.git_sha}`",
        f"- Judge: `{result.judge_name}` / `{result.judge_version}`",
        f"- Cases: {len(result.cases)}",
        f"- Gate: {'PASS' if result.passed else 'FAIL'}",
        "",
        "## Aggregate metrics",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
    ]
    for key, value in sorted(result.aggregate.items()):
        lines.append(f"| {key} | {value:.4f} |")
    if result.judge_aggregate:
        lines.extend(["", "## Judge aggregate", "", "| Metric | Value |", "| --- | ---: |"])
        for key, value in sorted(result.judge_aggregate.items()):
            lines.append(f"| {key} | {value:.4f} |")
    if result.latency:
        lines.extend(["", "## Latency", "", "| Metric | ms |", "| --- | ---: |"])
        for key, value in sorted(result.latency.items()):
            lines.append(f"| {key} | {value:.2f} |")
    if result.gate:
        lines.extend(["", "## Gate failures", ""])
        if result.gate.failures:
            lines.append("| Metric | Expected | Actual | Baseline |")
            lines.append("| --- | --- | ---: | ---: |")
            for failure in result.gate.failures:
                baseline = "" if failure.baseline is None else f"{failure.baseline:.4f}"
                lines.append(
                    f"| {failure.metric} | {failure.expected} | {failure.actual:.4f} | {baseline} |"
                )
        else:
            lines.append("No gate failures.")
    failed = result.failed_cases
    if failed:
        lines.extend(["", "## Failed or errored cases", ""])
        for case in failed[:20]:
            lines.append(f"- `{case.case_id}`: {case.error or 'below case-level checks'}")
    return "\n".join(lines) + "\n"


def gate_to_markdown(gate: GateReport) -> str:
    lines = [f"Gate: {'PASS' if gate.passed else 'FAIL'}", ""]
    if gate.failures:
        lines.append("| Metric | Expected | Actual | Baseline |")
        lines.append("| --- | --- | ---: | ---: |")
        for failure in gate.failures:
            baseline = "" if failure.baseline is None else f"{failure.baseline:.4f}"
            lines.append(f"| {failure.metric} | {failure.expected} | {failure.actual:.4f} | {baseline} |")
    return "\n".join(lines)
