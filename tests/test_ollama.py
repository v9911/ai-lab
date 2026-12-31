import io
import json
import socket
import unittest
from contextlib import redirect_stderr, redirect_stdout
from urllib.error import HTTPError, URLError
from unittest.mock import Mock, patch

from ai_lab.cli import main
from ai_lab.ollama import OllamaClient, OllamaClientError


class FakeResponse:
    def __init__(self, payload, status=200):
        self.status = status
        self.payload = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def read(self):
        return self.payload


class OllamaClientTests(unittest.TestCase):
    def test_inspects_version_and_returns_model_names_only(self):
        responses = [
            FakeResponse({"version": "0.5.7"}),
            FakeResponse({"models": [{"name": "qwen2.5-coder:14b", "size": 9000}, {"name": "llama3.1:8b"}]}),
        ]
        with patch("ai_lab.ollama.urlopen", side_effect=responses) as open_url:
            result = OllamaClient().inspect()
        self.assertEqual(result.version, "0.5.7")
        self.assertEqual(result.model_names, ("llama3.1:8b", "qwen2.5-coder:14b"))
        self.assertEqual(open_url.call_count, 2)
        self.assertTrue(all(call.kwargs["timeout"] == 3.0 for call in open_url.call_args_list))

    def test_rejects_invalid_base_urls_and_timeouts(self):
        invalid_urls = ["", "localhost:11434", "ftp://localhost", "http://user:pass@localhost"]
        for url in invalid_urls:
            with self.subTest(url=url), self.assertRaises(ValueError):
                OllamaClient(base_url=url)
        with self.assertRaises(ValueError):
            OllamaClient(timeout=0)
        with self.assertRaises(ValueError):
            OllamaClient(timeout=61)

    def test_reports_http_errors(self):
        error = HTTPError("http://localhost/api/version", 503, "Unavailable", {}, None)
        with patch("ai_lab.ollama.urlopen", side_effect=error):
            with self.assertRaisesRegex(OllamaClientError, "HTTP 503"):
                OllamaClient().inspect()

    def test_reports_connection_timeouts(self):
        with patch("ai_lab.ollama.urlopen", side_effect=URLError(socket.timeout("timed out"))):
            with self.assertRaisesRegex(OllamaClientError, "Timed out"):
                OllamaClient().inspect()

    def test_reports_malformed_json(self):
        bad_response = Mock()
        bad_response.status = 200
        bad_response.read.return_value = b"not-json"
        bad_response.__enter__ = Mock(return_value=bad_response)
        bad_response.__exit__ = Mock(return_value=False)
        with patch("ai_lab.ollama.urlopen", return_value=bad_response):
            with self.assertRaisesRegex(OllamaClientError, "invalid JSON"):
                OllamaClient().inspect()

    def test_cli_prints_only_model_names(self):
        responses = [
            FakeResponse({"version": "0.5.7"}),
            FakeResponse({"models": [{"name": "qwen2.5-coder:14b", "size": 9000}]}),
        ]
        stdout = io.StringIO()
        with patch("ai_lab.ollama.urlopen", side_effect=responses), redirect_stdout(stdout):
            exit_code = main(["--base-url", "http://127.0.0.1:11434"])
        self.assertEqual(exit_code, 0)
        self.assertIn("Ollama 0.5.7", stdout.getvalue())
        self.assertIn("qwen2.5-coder:14b", stdout.getvalue())
        self.assertNotIn("9000", stdout.getvalue())

    def test_cli_returns_nonzero_for_unavailable_server(self):
        stderr = io.StringIO()
        with patch("ai_lab.ollama.urlopen", side_effect=URLError("connection refused")), redirect_stderr(stderr):
            exit_code = main([])
        self.assertEqual(exit_code, 1)
        self.assertIn("Could not connect", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()


class EvaluationRunnerTests(unittest.TestCase):
    def test_loads_prompt_jsonl_and_rejects_empty_dataset(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from ai_lab.evaluate import load_prompts
        with TemporaryDirectory() as directory:
            dataset = Path(directory) / "prompts.jsonl"
            dataset.write_text('{"prompt":"hello"}\\n\\n{"prompt":"world"}\\n', encoding="utf-8")
            self.assertEqual(load_prompts(dataset), ["hello", "world"])
            dataset.write_text(" \\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "no prompts"):
                load_prompts(dataset)

    def test_records_success_and_latency_without_semantic_score(self):
        from ai_lab.evaluate import evaluate
        response = FakeResponse({"response": "sample answer"})
        with patch("ai_lab.evaluate.urlopen", return_value=response):
            result = evaluate("http://localhost:11434", "test-model", ["hello"])
        self.assertEqual(len(result), 1)
        self.assertTrue(result[0].success)
        self.assertGreaterEqual(result[0].elapsed_ms, 0)
        self.assertIsNone(result[0].error)

    def test_fail_fast_stops_after_first_failed_request(self):
        from ai_lab.evaluate import evaluate
        with patch("ai_lab.evaluate.urlopen", side_effect=URLError("offline")):
            result = evaluate("http://localhost:11434", "test-model", ["one", "two"], fail_fast=True)
        self.assertEqual(len(result), 1)
        self.assertFalse(result[0].success)


    def test_evaluation_records_malformed_response_as_failure(self):
        from ai_lab.evaluate import evaluate
        with patch("ai_lab.evaluate.urlopen", return_value=FakeResponse({"unexpected": True})):
            result = evaluate("http://localhost:11434", "test-model", ["hello"])
        self.assertFalse(result[0].success)
        self.assertIn("unexpected response shape", result[0].error)

    def test_evaluation_rejects_invalid_timeout_before_request(self):
        from ai_lab.evaluate import evaluate
        with patch("ai_lab.evaluate.urlopen") as open_url:
            with self.assertRaisesRegex(ValueError, "timeout"):
                evaluate("http://localhost:11434", "test-model", ["hello"], timeout=0)
        open_url.assert_not_called()

    def test_evaluation_validates_non_empty_model(self):
        from ai_lab.evaluate import evaluate
        with self.assertRaisesRegex(ValueError, "model name"):
            evaluate("http://localhost:11434", " ", ["hello"])
