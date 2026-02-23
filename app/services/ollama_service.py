import asyncio
import json
import logging
import time

import httpx

from app.config import settings
from app.services.kimi_service import KimiResponse

logger = logging.getLogger(__name__)


class OllamaService:
    def __init__(self):
        self._semaphore = asyncio.Semaphore(settings.max_concurrent)
        self._base_url = settings.ollama_base_url

    async def chat(
        self,
        prompt: str,
        model: str,
        system_prompt: str | None = None,
        **kwargs,
    ) -> KimiResponse:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        return await self.chat_messages(messages=messages, model=model)

    async def chat_messages(
        self,
        messages: list[dict],
        model: str,
    ) -> KimiResponse:
        """Send a chat completion request with pre-built messages list."""
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
        }

        start = time.monotonic()
        async with self._semaphore:
            logger.info("Calling Ollama: model=%s msgs=%d", model, len(messages))
            try:
                async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
                    resp = await client.post(
                        f"{self._base_url}/v1/chat/completions",
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()
            except httpx.TimeoutException:
                duration = int((time.monotonic() - start) * 1000)
                return KimiResponse(
                    result=f"Ollama request timed out after {settings.request_timeout}s",
                    model=model, usage={}, duration_ms=duration, is_error=True,
                )
            except httpx.HTTPStatusError as e:
                duration = int((time.monotonic() - start) * 1000)
                body = e.response.text[:500] if e.response else str(e)
                logger.error("Ollama HTTP error: %s", body)
                return KimiResponse(
                    result=f"Ollama error ({e.response.status_code}): {body}",
                    model=model, usage={}, duration_ms=duration, is_error=True,
                )
            except httpx.ConnectError:
                duration = int((time.monotonic() - start) * 1000)
                return KimiResponse(
                    result=f"Cannot connect to Ollama at {self._base_url}",
                    model=model, usage={}, duration_ms=duration, is_error=True,
                )

        duration = int((time.monotonic() - start) * 1000)

        # Extract content from OpenAI-format response
        content = ""
        choices = data.get("choices", [])
        if choices:
            message = choices[0].get("message", {})
            content = message.get("content", "")

        usage_data = data.get("usage", {})
        usage = {
            "input_tokens": usage_data.get("prompt_tokens", 0),
            "output_tokens": usage_data.get("completion_tokens", 0),
        }

        return KimiResponse(
            result=content,
            model=data.get("model", model),
            usage=usage,
            duration_ms=duration,
        )

    async def chat_stream(
        self,
        prompt: str,
        model: str,
        system_prompt: str | None = None,
        **kwargs,
    ):
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        async for event in self.chat_messages_stream(messages=messages, model=model):
            yield event

    async def chat_messages_stream(
        self,
        messages: list[dict],
        model: str,
    ):
        """Stream chat completion with pre-built messages list.

        Yields (event_type, data) tuples matching KimiService.chat_stream interface:
          ("delta", "partial text")
          ("done", {"result": ..., "model": ..., "usage": ...})
          ("error", "message")
        """
        payload = {
            "model": model,
            "messages": messages,
            "stream": True,
        }

        start = time.monotonic()
        full_text = ""

        async with self._semaphore:
            logger.info("Calling Ollama (streaming): model=%s msgs=%d", model, len(messages))
            try:
                async with httpx.AsyncClient(timeout=settings.request_timeout) as client:
                    async with client.stream(
                        "POST",
                        f"{self._base_url}/v1/chat/completions",
                        json=payload,
                    ) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            payload_str = line[6:]
                            if payload_str == "[DONE]":
                                break
                            try:
                                data = json.loads(payload_str)
                            except json.JSONDecodeError:
                                continue

                            choices = data.get("choices", [])
                            if not choices:
                                continue
                            delta = choices[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                full_text += content
                                yield ("delta", content)

            except httpx.TimeoutException:
                yield ("error", f"Ollama stream timed out after {settings.request_timeout}s")
                return
            except httpx.ConnectError:
                yield ("error", f"Cannot connect to Ollama at {self._base_url}")
                return
            except httpx.HTTPStatusError as e:
                body = e.response.text[:500] if e.response else str(e)
                yield ("error", f"Ollama error ({e.response.status_code}): {body}")
                return

        duration = int((time.monotonic() - start) * 1000)
        yield ("done", {
            "result": full_text,
            "model": model,
            "usage": {"input_tokens": 0, "output_tokens": 0},
        })


# Singleton
ollama_service = OllamaService()
