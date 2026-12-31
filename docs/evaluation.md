# Local model evaluation runner

The `ai-lab-evaluate` command sends a bounded JSONL prompt set to a selected Ollama model and records request success/failure plus wall-clock latency.

## Dataset contract

Each non-empty line must be a JSON object with a non-empty `prompt` string:

```json
{"prompt":"Explain a health endpoint in two sentences."}
```

A starter dataset is available at [examples/prompts.jsonl](../examples/prompts.jsonl).

## Example

```bash
PYTHONPATH=src python -m ai_lab.evaluate \
  --model qwen2.5-coder:14b \
  --dataset examples/prompts.jsonl \
  --timeout 45 \
  --output reports/local-run.json
```

The report includes request count, successes, failures, mean elapsed time, and per-request status. It does not store generated response text or infer a semantic quality score.

## Interpretation

- Run on the same machine and setup when comparing repeat observations.
- Record model, quantization, runtime, hardware, context settings, and prompt dataset in your experiment notes.
- Latency is affected by cold starts, memory pressure, concurrency, and prompt length.
- A local result is not a universal or cross-hardware benchmark.
- Only use prompts that are appropriate to send to the configured model/server.

## Failure behavior

The runner uses a request timeout, records request errors, and continues unless `--fail-fast` is set. It returns a non-zero process exit code if any request failed. Dataset parse and configuration errors stop before requests are sent.
