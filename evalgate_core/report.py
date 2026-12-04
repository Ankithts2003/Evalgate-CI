from __future__ import annotations

from evalgate_core.schemas import EvaluationResult, GateReport


def _gate_label(result: EvaluationResult) -> str:
    if result.gate is not None:
        return result.gate.status.upper()
    return "PASS" if result.passed else "FAIL"


def result_to_markdown(result: EvaluationResult) -> str:
    lines = [
        f"# EvalGate Report: {result.dataset_name} v{result.dataset_version}",
        "",
        f"- Target: `{result.target_url}`",
        f"- Git SHA: `{result.git_sha}`",
        f"- Judge: `{result.judge_name}` / `{result.judge_version}`",
        f"- Dataset hash: `{result.dataset_hash or 'unversioned'}`",
        f"- Cases: {len(result.cases)}",
        f"- Gate: {_gate_label(result)}",
        "",
    ]
    if result.gate is not None and result.gate.status == "inconclusive":
        action = result.gate.on_inconclusive
        if action == "fail":
            lines.append("- CI: inconclusive blocks the job.")
        elif action == "require_review":
            lines.append("- CI: needs a person to read the report. The job stays green.")
        else:
            lines.append("- CI: inconclusive is a warning. The job stays green.")
        lines.append("")
    lines += [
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
    if result.usage and any(value != 0 for value in result.usage.values()):
        lines.extend(["", "## Usage", "", "| Metric | Value |", "| --- | ---: |"])
        for key, value in sorted(result.usage.items()):
            lines.append(f"| {key} | {value:.0f} |")
    if result.cost and any(value != 0 for value in result.cost.values()):
        lines.extend(["", "## Cost", "", "| Metric | USD |", "| --- | ---: |"])
        for key, value in sorted(result.cost.items()):
            lines.append(f"| {key} | {value:.6f} |")
    if result.latency:
        lines.extend(["", "## Latency", "", "| Metric | ms |", "| --- | ---: |"])
        for key, value in sorted(result.latency.items()):
            lines.append(f"| {key} | {value:.2f} |")
    if result.gate and result.gate.comparisons:
        lines.extend(
            [
                "",
                "## Regression intervals",
                "",
                "| Metric | Drop | CI low | CI high | Allowance | N | Method | Verdict |",
                "| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
            ]
        )
        for item in result.gate.comparisons:
            low = "" if item.ci_low is None else f"{item.ci_low:.4f}"
            high = "" if item.ci_high is None else f"{item.ci_high:.4f}"
            lines.append(
                f"| {item.metric} | {item.drop:.4f} | {low} | {high} | {item.allowance:.4f} | "
                f"{item.n} | {item.method} | {item.verdict} |"
            )
        inconclusive = [item for item in result.gate.comparisons if item.verdict == "inconclusive"]
        if inconclusive:
            lines.extend(["", "Inconclusive means the allowance sits inside the interval. That is not evidence the change is safe.", ""])
    if result.gate:
        lines.extend(["", "## Gate failures", ""])
        if result.gate.failures:
            lines.append("| Metric | Expected | Actual | Baseline |")
            lines.append("| --- | --- | ---: | ---: |")
            for failure in result.gate.failures:
                baseline = "" if failure.baseline is None else f"{failure.baseline:.4f}"
                interval = ""
                if failure.ci_low is not None and failure.ci_high is not None:
                    interval = f" [{failure.ci_low:.4f}, {failure.ci_high:.4f}]"
                lines.append(
                    f"| {failure.metric} | {failure.expected} | {failure.actual:.4f}{interval} | {baseline} |"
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
    lines = [f"Gate: {gate.status.upper()}", ""]
    if gate.failures:
        lines.append("| Metric | Expected | Actual | Baseline |")
        lines.append("| --- | --- | ---: | ---: |")
        for failure in gate.failures:
            baseline = "" if failure.baseline is None else f"{failure.baseline:.4f}"
            lines.append(f"| {failure.metric} | {failure.expected} | {failure.actual:.4f} | {baseline} |")
    return "\n".join(lines)
