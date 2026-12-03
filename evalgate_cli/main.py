from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from evalgate_core.config import Settings, dataset_path, get_settings
from evalgate_core.dataset import load_dataset
from evalgate_core.policy import GatePolicy, evaluate_gate, result_from_json
from evalgate_core.report import result_to_markdown
from evalgate_core.runtime import create_runner
from evalgate_core.schemas import EvaluationResult, GateReport


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="evalgate", description="EvalGate CI evaluation toolkit")
    subparsers = parser.add_subparsers(dest="command", required=True)

    evaluate = subparsers.add_parser("evaluate", help="Run a golden dataset against a RAG endpoint")
    evaluate.add_argument("--dataset", help="Dataset path relative to EVALGATE_DATASET_DIR or absolute")
    evaluate.add_argument("--target-url", help="RAG endpoint base URL")
    evaluate.add_argument("--output", default="evals/results/latest.json", help="JSON report path")
    evaluate.add_argument("--baseline", help="Baseline EvaluationResult JSON to compare against")
    evaluate.add_argument("--policy", help="Gate policy YAML/JSON path")
    evaluate.add_argument("--judge", choices=["deterministic", "openai"], help="Judge provider override")
    evaluate.add_argument("--concurrency", type=int, default=None, help="Maximum concurrent cases")
    evaluate.add_argument("--gate", action="store_true", help="Fail the command when the gate fails")
    evaluate.add_argument("--update-baseline", action="store_true", help="Write this result as the baseline")
    evaluate.set_defaults(func=cmd_evaluate)

    validate = subparsers.add_parser("validate-dataset", help="Validate a golden dataset file")
    validate.add_argument("dataset")
    validate.set_defaults(func=cmd_validate_dataset)

    demo = subparsers.add_parser("demo-rag", help="Start the bundled demo RAG service")
    demo.add_argument("--host", default=None)
    demo.add_argument("--port", type=int, default=None)
    demo.set_defaults(func=cmd_demo_rag)

    serve = subparsers.add_parser("serve", help="Start the EvalGate API")
    serve.add_argument("--host", default=None)
    serve.add_argument("--port", type=int, default=None)
    serve.set_defaults(func=cmd_serve)
    return parser


def _load_baseline(path: str | None) -> EvaluationResult | None:
    if not path:
        return None
    baseline_path = Path(path)
    if not baseline_path.exists():
        raise FileNotFoundError(f"baseline not found: {baseline_path}")
    return result_from_json(baseline_path.read_text(encoding="utf-8"))


def _write_report(result: EvaluationResult, output: str) -> tuple[Path, Path]:
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    markdown_path = output_path.with_suffix(".md")
    markdown_path.write_text(result_to_markdown(result), encoding="utf-8")
    return output_path, markdown_path


async def _run_evaluation(args: argparse.Namespace, settings: Settings) -> tuple[EvaluationResult, GateReport | None]:
    dataset = load_dataset(dataset_path(settings, args.dataset))
    target_url = args.target_url or settings.rag_target_url
    runner = create_runner(
        settings,
        target_url=target_url,
        judge_mode=args.judge,
        concurrency=args.concurrency,
    )
    try:
        result = await runner.run(dataset, target_url=target_url)
    finally:
        await runner.client.aclose()
        judge = getattr(runner, "judge", None)
        cache = getattr(judge, "cache", None)
        if cache is not None and hasattr(cache, "aclose"):
            await cache.aclose()

    gate_report = None
    if args.gate or args.baseline:
        baseline = _load_baseline(args.baseline)
        policy = GatePolicy.load(args.policy or settings.policy_path)
        gate_report = evaluate_gate(result, baseline=baseline, policy=policy)
        result.gate = gate_report
        result.passed = gate_report.passed
    return result, gate_report


def cmd_evaluate(args: argparse.Namespace) -> int:
    settings = get_settings()
    result, gate = asyncio.run(_run_evaluation(args, settings))
    output_path, markdown_path = _write_report(result, args.output)

    if args.update_baseline:
        baseline_path = Path(args.baseline or args.output)
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        baseline_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

    print(f"Evaluation {result.result_id}")
    print(f"Dataset: {result.dataset_name} v{result.dataset_version} ({len(result.cases)} cases)")
    print(f"Target: {result.target_url}")
    print(f"JSON report: {output_path}")
    print(f"Markdown report: {markdown_path}")
    if gate is not None:
        print(f"Gate: {'PASS' if gate.passed else 'FAIL'}")
        for failure in gate.failures:
            print(f"  - {failure.metric}: {failure.actual:.4f} ({failure.expected})")
    return 1 if args.gate and gate is not None and not gate.passed else 0


def cmd_validate_dataset(args: argparse.Namespace) -> int:
    dataset = load_dataset(args.dataset)
    print(f"Valid dataset: {dataset.name} v{dataset.version} with {len(dataset.cases)} cases")
    return 0


def cmd_demo_rag(args: argparse.Namespace) -> int:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "evalgate_demo.app:app",
        host=args.host or settings.demo_host,
        port=args.port or settings.demo_port,
        reload=False,
    )
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "evalgate_api.main:app",
        host=args.host or settings.api_host,
        port=args.port or settings.api_port,
        reload=False,
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (FileNotFoundError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
