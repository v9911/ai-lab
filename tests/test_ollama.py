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
