from dataclasses import dataclass
from typing import Any, Literal, Protocol

import httpx

ProviderName = Literal["anthropic", "gemini", "openai", "deepseek"]

DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-sonnet-4-20250514",
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "deepseek": "deepseek-chat",
}


@dataclass
class RawLLMResponse:
    text: str
    tokens_in: int = 0
    tokens_out: int = 0


class LLMProviderAdapter(Protocol):
    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        api_key: str,
        temperature: float = 0.2,
        timeout: int = 30,
    ) -> RawLLMResponse: ...


class OpenAICompatibleAdapter:
    """Adapter for OpenAI and DeepSeek chat-completions APIs."""

    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        api_key: str,
        temperature: float = 0.2,
        timeout: int = 30,
    ) -> RawLLMResponse:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                    "response_format": {"type": "json_object"},
                },
            )
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            text = data["choices"][0]["message"]["content"]
            usage = data.get("usage") or {}
            return RawLLMResponse(
                text=str(text),
                tokens_in=int(usage.get("prompt_tokens", 0)),
                tokens_out=int(usage.get("completion_tokens", 0)),
            )


class AnthropicAdapter:
    """Adapter for Anthropic Messages API."""

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        api_key: str,
        temperature: float = 0.2,
        timeout: int = 30,
    ) -> RawLLMResponse:
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        user_messages = [
            {"role": m["role"], "content": m["content"]}
            for m in messages
            if m["role"] != "system"
        ]
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": 2048,
                    "temperature": temperature,
                    "system": "\n\n".join(system_parts),
                    "messages": user_messages,
                },
            )
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            text = "".join(
                block.get("text", "") for block in data.get("content", []) if block.get("type") == "text"
            )
            usage = data.get("usage") or {}
            return RawLLMResponse(
                text=text,
                tokens_in=int(usage.get("input_tokens", 0)),
                tokens_out=int(usage.get("output_tokens", 0)),
            )


class GeminiAdapter:
    """Adapter for Google Gemini generateContent REST API."""

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: str,
        api_key: str,
        temperature: float = 0.2,
        timeout: int = 30,
    ) -> RawLLMResponse:
        system_parts = [m["content"] for m in messages if m["role"] == "system"]
        contents = [
            {
                "role": "model" if m["role"] == "assistant" else "user",
                "parts": [{"text": m["content"]}],
            }
            for m in messages
            if m["role"] != "system"
        ]
        payload: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "responseMimeType": "application/json",
            },
        }
        if system_parts:
            payload["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            resp.raise_for_status()
            data: dict[str, Any] = resp.json()
            candidates = data.get("candidates") or []
            parts = candidates[0]["content"]["parts"] if candidates else []
            text = "".join(p.get("text", "") for p in parts)
            usage = data.get("usageMetadata") or {}
            return RawLLMResponse(
                text=text,
                tokens_in=int(usage.get("promptTokenCount", 0)),
                tokens_out=int(usage.get("candidatesTokenCount", 0)),
            )


_ADAPTERS: dict[str, LLMProviderAdapter] = {
    "anthropic": AnthropicAdapter(),
    "gemini": GeminiAdapter(),
    "openai": OpenAICompatibleAdapter("https://api.openai.com/v1"),
    "deepseek": OpenAICompatibleAdapter("https://api.deepseek.com/v1"),
}


def get_provider_adapter(provider: str) -> LLMProviderAdapter:
    key = provider.lower().strip()
    if key not in _ADAPTERS:
        raise ValueError(f"Unsupported LLM provider: {provider}")
    return _ADAPTERS[key]
