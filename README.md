<div align="center">

<img src="https://capsule-render.vercel.app/api?type=rect&height=175&color=0:0B1020,50:172554,100:312E81&text=AI%20LAB&fontSize=58&fontColor=F8FAFC&fontAlignY=42&desc=Explore%20models.%20Test%20systems.%20Keep%20the%20evidence.&descSize=15&descColor=C7D2FE&descAlignY=68" width="100%" alt="AI Lab — Explore models. Test systems. Keep the evidence." />

**A practical workspace for local LLMs, agents, retrieval, and AI-powered developer tools.**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Local models](https://img.shields.io/badge/Focus-Local_AI-7C3AED)
![Status](https://img.shields.io/badge/Status-Early_development-orange)

</div>

---

## First utility: Ollama Doctor

Ollama Doctor checks whether an Ollama server is reachable, reads its version, and lists installed model names. It uses only Python's standard library at runtime and sends **no prompts** to a model.

The diagnostic calls two read-only endpoints:

- `GET /api/version` — confirms the server responds and reports its version.
- `GET /api/tags` — reads installed model names; size and other model metadata are not printed.

## Requirements

- Python 3.11 or newer
- Ollama running locally, or a reachable Ollama server

## Run from the repository

```bash
PYTHONPATH=src python -m ai_lab.cli --help
PYTHONPATH=src python -m ai_lab.cli
PYTHONPATH=src python -m ai_lab.cli --base-url http://127.0.0.1:11434 --timeout 5
```

To install the local command in an environment:

```bash
python -m pip install .
ai-lab-doctor --base-url http://127.0.0.1:11434
```

Set `OLLAMA_HOST` to change the default server URL. The command accepts only HTTP(S) URLs without embedded credentials, query strings, or fragments. Request timeouts must be between 0.1 and 60 seconds.

## Example output

```text
Connected to Ollama 0.5.7 at http://127.0.0.1:11434
Installed models (2):
- llama3.1:8b
- qwen2.5-coder:14b
```

The version and model names above illustrate the output format; actual values depend on the local Ollama server.

## Tests

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Tests mock HTTP responses and cover successful inspection, invalid configuration, HTTP errors, timeouts, malformed JSON, and CLI output. They do not require a running Ollama server.

## Local evaluation runner\n\nRun a small prompt dataset against a selected Ollama model and collect latency and request status (not a semantic score):\n\n```bash\nPYTHONPATH=src python -m ai_lab.evaluate --model qwen2.5-coder:14b --dataset examples/prompts.jsonl --timeout 45 --output reports/local-run.json\n```\n\nThe runner supports JSONL prompt datasets, request timeouts, per-request result records, aggregate success/failure counts, optional fail-fast behavior, and an output report. It does not persist model responses. See [evaluation notes](docs/evaluation.md) for interpretation limits and reproducibility guidance.\n\n## Research tracks

- Local model setup and resource measurements
- Agent workflows with explicit tool boundaries
- Retrieval-augmented generation and document grounding
- MCP integrations
- Reproducible evaluation and failure analysis

New experiments should record their model/provider, environment, configuration, procedure, evidence, and limitations. Results from one machine should not be presented as universal benchmarks.

## Safety and privacy

Ollama Doctor performs GET requests only. It never submits prompts, prints environment variables, or outputs model metadata beyond the model names. Do not send sensitive documents or credentials to a model or provider without reviewing its data-handling behavior.

## License

See the [LICENSE](LICENSE) file.
