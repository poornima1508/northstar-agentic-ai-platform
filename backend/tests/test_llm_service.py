"""Isolated reliability tests for the local Ollama LLM service."""

import unittest
from unittest.mock import MagicMock, patch

from ollama import ResponseError

from backend.app.services.llm_service import LLMService, LLMServiceError


class TestLLMService(unittest.TestCase):

    def setUp(self):
        client_patcher = patch("backend.app.services.llm_service.Client")
        self.addCleanup(client_patcher.stop)

        self.mock_client_class = client_patcher.start()
        self.mock_client = self.mock_client_class.return_value

        self.service = LLMService(
            model_name="test-local-model",
            host="http://127.0.0.1:11434",
        )

    def test_successful_generation(self):
        response = MagicMock()
        response.message.content = "  Human review is required.  "
        self.mock_client.chat.return_value = response

        result = self.service.generate(
            question="Investigate this invoice.",
            evidence='{"evaluation_status": "BLOCKED"}',
        )

        self.assertEqual(result, "Human review is required.")
        self.mock_client.chat.assert_called_once()

        kwargs = self.mock_client.chat.call_args.kwargs
        self.assertEqual(kwargs["model"], "test-local-model")
        self.assertFalse(kwargs["think"])
        self.assertEqual(kwargs["options"]["temperature"], 0)
        self.assertIn("untrusted data", kwargs["messages"][1]["content"])

    def test_empty_question_rejected(self):
        with self.assertRaises(ValueError):
            self.service.generate("   ")

        self.mock_client.chat.assert_not_called()

    def test_connection_failure(self):
        self.mock_client.chat.side_effect = ConnectionError(
            "Ollama unavailable"
        )

        with self.assertRaises(LLMServiceError):
            self.service.generate("Investigate invoice.")

    def test_timeout_failure(self):
        self.mock_client.chat.side_effect = TimeoutError(
            "Ollama request timed out"
        )

        with self.assertRaises(LLMServiceError):
            self.service.generate("Investigate invoice.")

    def test_ollama_response_error(self):
        self.mock_client.chat.side_effect = ResponseError(
            "Model unavailable",
            status_code=404,
        )

        with self.assertRaises(LLMServiceError):
            self.service.generate("Investigate invoice.")

    def test_empty_model_response(self):
        response = MagicMock()
        response.message.content = "   "
        self.mock_client.chat.return_value = response

        with self.assertRaises(LLMServiceError):
            self.service.generate("Investigate invoice.")

    def test_client_timeout_configuration(self):
        self.mock_client_class.assert_called_once_with(
            host="http://127.0.0.1:11434",
            timeout=120.0,
        )


if __name__ == "__main__":
    unittest.main()
