from .base import LLMProvider


class GeminiProvider(LLMProvider):
    def complete(self, system: str, user: str, max_tokens: int = 1024) -> str:
        import google.generativeai as genai
        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(self.model, system_instruction=system)
        resp = model.generate_content(
            user,
            generation_config={"max_output_tokens": max_tokens, "temperature": 0.4},
        )
        return (resp.text or "").strip()
