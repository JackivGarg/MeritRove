import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from backend.services import llm_client


def chunk(text):
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=text))])


class InterviewStreamProviderTests(unittest.TestCase):
    def client(self, chunks):
        client = MagicMock()
        create = client.with_options.return_value.chat.completions.create
        create.return_value.__enter__.return_value = chunks
        return client, create

    def test_provider_streams_content_without_private_reasoning_or_json_buffer_mode(self):
        client, create = self.client(iter([chunk("first"), chunk(" second")]))
        deltas = []
        with patch.object(llm_client, "_groq_client", client), patch.object(llm_client, "_provider_available", return_value=True), \
             patch.dict("os.environ", {"GROQ_INTERVIEW_STREAM_PRIMARY": "openai/gpt-oss-20b"}):
            result = llm_client.call_llm_stream("whole answer", "system", on_delta=deltas.append)
        self.assertEqual(result, "first second")
        self.assertEqual(deltas, ["first", " second"])
        self.assertTrue(create.call_args.kwargs["stream"])
        self.assertFalse(create.call_args.kwargs["include_reasoning"])
        self.assertNotIn("response_format", create.call_args.kwargs)
        client.with_options.assert_called_once_with(timeout=12.0, max_retries=0)

    def test_failure_after_partial_content_does_not_start_contradictory_completion(self):
        def failing():
            yield chunk("partial")
            raise RuntimeError("stream lost")
        client, create = self.client(failing())
        with patch.object(llm_client, "_groq_client", client), patch.object(llm_client, "_provider_available", return_value=True):
            with self.assertRaisesRegex(RuntimeError, "stream lost"):
                llm_client.call_llm_stream("answer", on_delta=lambda _: None)
        create.assert_called_once()


if __name__ == "__main__":
    unittest.main()
