"""Command-line entry point for the Ollama diagnostic."""

from __future__ import annotations

import argparse
import os
import sys

from ai_lab.ollama import OllamaClient, OllamaClientError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-lab-doctor",
        description="Check an Ollama server and list installed model names (no prompts are sent).",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434"),
        help="Ollama base URL (default: OLLAMA_HOST or http://127.0.0.1:11434)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=3.0,
        help="Request timeout in seconds (0.1–60; default: 3)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        status = OllamaClient(base_url=args.base_url, timeout=args.timeout).inspect()
    except (OllamaClientError, ValueError) as exc:
        print(f"Ollama check failed: {exc}", file=sys.stderr)
        return 1

    print(f"Connected to Ollama {status.version} at {args.base_url.rstrip('/')}")
    print(f"Installed models ({len(status.model_names)}):")
    if status.model_names:
        for name in status.model_names:
            print(f"- {name}")
    else:
        print("- none")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
