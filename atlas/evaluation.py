"""Reproducible offline routing and optional live-model evaluation."""

from __future__ import annotations

import argparse
import json
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .config import PROJECT_ROOT, Settings
from .llm import LocalModelClient
from .model_routing import route_query
from .user_profile import UserProfile


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    id: str
    prompt: str
    expected_domain: str


def load_cases(path: Path) -> list[EvaluationCase]:
    cases = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            value = json.loads(line)
            cases.append(EvaluationCase(**value))
        except (json.JSONDecodeError, TypeError) as error:
            raise ValueError(f"Invalid evaluation case at {path}:{number}") from error
    if not cases:
        raise ValueError("The evaluation corpus is empty")
    return cases


def resource_snapshot() -> dict:
    snapshot: dict[str, object] = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith(("MemTotal:", "MemAvailable:")):
                key, value = line.split(":", 1)
                snapshot[key] = value.strip()
    except OSError:
        pass
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if result.returncode == 0:
            snapshot["nvidia"] = result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return snapshot


def evaluate_routing(cases: list[EvaluationCase], minimum_confidence: float) -> list[dict]:
    results = []
    for case in cases:
        route = route_query(case.prompt, minimum_confidence)
        results.append(
            {
                "id": case.id,
                "prompt": case.prompt,
                "expected": case.expected_domain,
                "actual": route.domain.value,
                "confidence": route.confidence,
                "reason": route.reason,
                "passed": route.domain.value == case.expected_domain,
            }
        )
    return results


def select_balanced_cases(cases: list[EvaluationCase], limit: int | None) -> list[EvaluationCase]:
    """Select a deterministic domain-balanced subset for short live runs."""
    if limit is None or limit >= len(cases):
        return cases
    if limit <= 0:
        raise ValueError("The live evaluation limit must be positive")
    buckets: dict[str, list[EvaluationCase]] = {}
    for case in cases:
        buckets.setdefault(case.expected_domain, []).append(case)
    selected: list[EvaluationCase] = []
    while len(selected) < limit:
        added = False
        for domain in sorted(buckets):
            bucket = buckets[domain]
            if bucket:
                selected.append(bucket.pop(0))
                added = True
                if len(selected) == limit:
                    break
        if not added:
            break
    return selected


def evaluate_live(cases: list[EvaluationCase], settings: Settings) -> list[dict]:
    client = LocalModelClient(
        settings.llm_base_url,
        settings.llm_model,
        settings.system_prompt_path,
        settings.llm_timeout,
        settings.llm_max_tokens,
        settings.llm_allow_remote,
    )
    profile = UserProfile.load(settings.user_profile_path)
    models = {
        "general": settings.llm_model,
        "code": settings.llm_code_model,
        "math": settings.llm_math_model,
    }
    results = []
    for case in cases:
        started = time.monotonic()
        try:
            decision = client.decide(
                case.prompt,
                [],
                model=models[case.expected_domain],
                profile=profile,
                specialty=case.expected_domain,
            )
            results.append(
                {
                    "id": case.id,
                    "model": models[case.expected_domain],
                    "latency_seconds": round(time.monotonic() - started, 3),
                    "protocol_ok": decision.kind == "answer",
                    "answer": decision.message,
                }
            )
        except Exception as error:
            results.append(
                {
                    "id": case.id,
                    "model": models[case.expected_domain],
                    "latency_seconds": round(time.monotonic() - started, 3),
                    "protocol_ok": False,
                    "error": str(error),
                }
            )
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate Atlas routing and local models")
    parser.add_argument("--cases", type=Path, default=PROJECT_ROOT / "evals" / "cases.jsonl")
    parser.add_argument("--live", action="store_true", help="Also send prompts to the local models")
    parser.add_argument("--limit", type=int, help="Limit live prompts while keeping full offline routing")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    settings = Settings.from_env()
    cases = load_cases(args.cases)
    routing = evaluate_routing(cases, settings.routing_min_confidence)
    selected = select_balanced_cases(cases, args.limit)
    report = {
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "case_count": len(cases),
        "routing_passed": sum(item["passed"] for item in routing),
        "routing": routing,
        "resources_before": resource_snapshot(),
        "live": evaluate_live(selected, settings) if args.live else [],
        "resources_after": resource_snapshot(),
    }
    output = args.output or PROJECT_ROOT / "reports" / "latest-evaluation.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Routing: {report['routing_passed']}/{len(cases)} passed")
    if args.live:
        live_ok = sum(item.get("protocol_ok", False) for item in report["live"])
        print(f"Live protocol: {live_ok}/{len(report['live'])} passed")
    print(f"Report: {output}")
    return 0 if report["routing_passed"] == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
