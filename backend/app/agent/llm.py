"""Minimal Gemini client over REST, so no extra SDK is needed."""
import asyncio

import httpx

URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


class GeminiLLM:
    def __init__(self, api_key: str, model: str):
        self.api_key, self.model = api_key, model

    async def generate(self, system: str, contents: list, tools: list) -> tuple[dict, dict]:
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents,
                "tools": [{"functionDeclarations": tools}]}
        async with httpx.AsyncClient(timeout=60) as http:
            for attempt in range(4):
                response = await http.post(URL.format(self.model), json=body,
                                           headers={"x-goog-api-key": self.api_key})
                if response.status_code not in (429, 500, 503) or attempt == 3:
                    break
                await asyncio.sleep(5 * (attempt + 1))
        if response.status_code != 200:
            raise RuntimeError(f"Gemini error {response.status_code}: {response.text[:300]}")
        data = response.json()
        # The content is stored and sent back unchanged: it carries thought signatures.
        content = (data.get("candidates") or [{}])[0].get("content") or {"role": "model", "parts": []}
        return content, data.get("usageMetadata", {})
