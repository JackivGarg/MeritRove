import unittest
from unittest.mock import patch

from backend.services.llm_client import _call_groq_model, call_resume_section_llm, call_resume_synthesis_llm


class ResumeLlmRouteTests(unittest.TestCase):
    @patch("backend.services.llm_client._call_models", return_value="{}")
    def test_section_model_uses_prompt_json_not_groq_enforced_json_mode(self, call_models):
        call_resume_section_llm("Return JSON", json_mode=True)
        self.assertFalse(call_models.call_args.kwargs["json_mode"])

    @patch("backend.services.llm_client._call_models", return_value="{}")
    def test_synthesis_model_uses_prompt_json_with_bounded_output(self, call_models):
        call_resume_synthesis_llm("Return JSON", json_mode=True)
        request = call_models.call_args.kwargs
        self.assertFalse(request["json_mode"])
        self.assertLessEqual(request["max_tokens"], 900)

    @patch("backend.services.llm_client._groq_client")
    def test_gpt_oss_uses_low_hidden_reasoning_for_bounded_extraction(self, client):
        client.chat.completions.create.return_value.choices = []
        _call_groq_model(model="openai/gpt-oss-20b", user_prompt="x", system_prompt="", json_mode=False, temperature=0.1, max_tokens=250)
        request = client.chat.completions.create.call_args.kwargs
        self.assertEqual(request["reasoning_effort"], "low")
        self.assertEqual(request["reasoning_format"], "hidden")


if __name__ == "__main__":
    unittest.main()
