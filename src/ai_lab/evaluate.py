"""Small Ollama prompt-set runner with honest latency/status measurements."""

from __future__ import annotations

import argparse
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import socket


@dataclass(frozen=True, slots=True)
class EvaluationResult:
    index: int
    model: str
    elapsed_ms: float
    success: bool
    error: str | None = None


def load_prompts(path: Path) -> list[str]:
    prompts: list[str] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item: Any = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"line {line_number}: invalid JSON") from exc
        prompt = item.get("prompt") if isinstance(item, dict) else None
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError(f"line {line_number}: expected a non-empty 'prompt' string")
        prompts.append(prompt)
    if not prompts:
        raise ValueError("dataset contains no prompts")
    return prompts


def evaluate(base_url: str, model: str, prompts: list[str], timeout: float = 30.0,
             fail_fast: bool = False) -> list[EvaluationResult]:
    if not model.strip():
        raise ValueError("model name must not be empty")
    if not 0.1 <= timeout <= 120:
        raise ValueError("timeout must be between 0.1 and 120 seconds")
    endpoint = base_url.rstrip("/") + "/api/generate"
    results: list[EvaluationResult] = []
    for index, prompt in enumerate(prompts, start=1):
        request = Request(endpoint, data=json.dumps({
            "model": model, "prompt": prompt, "stream": False
        }).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
        started = time.perf_counter()
        error = None
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if not isinstance(payload, dict) or not isinstance(payload.get("response"), str):
                raise ValueError("unexpected response shape")
        except (HTTPError, URLError, TimeoutError, socket.timeout, OSError, ValueError, json.JSONDecodeError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round((time.perf_counter() - started) * 1000, 2)
        results.append(EvaluationResult(index, model, elapsed, error is None, error))
        if error and fail_fast:
            break
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure local Ollama request latency and status; no semantic score is inferred.")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--model", required=True)
    parser.add_argument("--dataset", required=True, type=Path, help="JSONL file with one {prompt: ...} object per line")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--fail-fast", action="store_true")
    parser.add_argument("--output", type=Path, help="Optional JSON report path")
    args = parser.parse_args(argv)
    try:
        prompts = load_prompts(args.dataset)
        results = evaluate(args.base_url, args.model, prompts, args.timeout, args.fail_fast)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    report = {
        "model": args.model,
        "requests": len(results),
        "successes": sum(item.success for item in results),
        "failures": sum(not item.success for item in results),
        "mean_latency_ms": round(sum(item.elapsed_ms for item in results) / len(results), 2),
        "results": [asdict(item) for item in results],
        "note": "Local latency and request status only; this report is not a semantic quality score or cross-hardware benchmark.",
    }
    encoded = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(encoded + "\n", encoding="utf-8")
    print(encoded)
    return 0 if report["failures"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
