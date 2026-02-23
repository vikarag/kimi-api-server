import asyncio
import json
import logging
import os
import time
from dataclasses import dataclass

from app.config import settings


logger = logging.getLogger(__name__)

MODEL_MAP = {
    "kimi-for-coding": "kimi-code/kimi-for-coding",
}

# OpenAI-compatible model name aliases → internal model keys
OPENAI_MODEL_ALIASES = {
    # OpenAI names → our keys
    "gpt-4o": "kimi-for-coding",
    "gpt-4": "kimi-for-coding",
    "gpt-4-turbo": "kimi-for-coding",
    "gpt-4o-mini": "kimi-for-coding",
    "gpt-3.5-turbo": "kimi-for-coding",
    # Direct Kimi model IDs → our keys
    "kimi-code/kimi-for-coding": "kimi-for-coding",
    "kimi-for-coding": "kimi-for-coding",
}

# Ollama model aliases → actual Ollama model name
OLLAMA_MODELS = {}


@dataclass
class KimiResponse:
    result: str
    model: str
    usage: dict
    duration_ms: int
    is_error: bool = False

    def to_dict(self) -> dict:
        return {
            "result": self.result,
            "model": self.model,
            "usage": self.usage,
            "duration_ms": self.duration_ms,
            "is_error": self.is_error,
        }


class KimiService:
    def __init__(self):
        self._semaphore = asyncio.Semaphore(settings.max_concurrent)
        self._cli_path = settings.kimi_cli_path

    @staticmethod
    def resolve_model(model_name: str | None) -> tuple[str, str, str]:
        """Resolve any model name to (key, model_id, backend).

        backend is "kimi" or "ollama".
        """
        if not model_name:
            model_key = settings.default_model
        else:
            model_key = OPENAI_MODEL_ALIASES.get(model_name, model_name)

        # Check for ollama/ prefix (e.g. "ollama/llama3.1:8b")
        if model_name and model_name.startswith("ollama/"):
            ollama_model = model_name[7:]  # strip "ollama/"
            return model_name, ollama_model, "ollama"

        # Check if it's a known Ollama model
        if model_key in OLLAMA_MODELS:
            return model_key, OLLAMA_MODELS[model_key], "ollama"

        model_id = MODEL_MAP.get(model_key, model_key)
        return model_key, model_id, "kimi"

    async def _run_cli(
        self,
        prompt: str,
        model: str | None = None,
        system_prompt: str | None = None,
        max_budget_usd: float | None = None,
        allowed_tools: list[str] | None = None,
        timeout: int | None = None,
    ) -> KimiResponse:
        model_key = model or settings.default_model
        model_id = MODEL_MAP.get(model_key, model_key)
        timeout = timeout or settings.request_timeout

        cmd = [
            self._cli_path,
            "--print",
            "--output-format", "stream-json",
            "--model", model_id,
            "-p", prompt,
        ]

        if system_prompt:
            # Kimi doesn't have a direct system prompt flag, prepend to prompt
            prompt = f"{system_prompt}\n\n{prompt}"
            cmd[-1] = prompt  # Replace the -p argument

        start = time.monotonic()

        async with self._semaphore:
            logger.info("Running kimi CLI: model=%s prompt_len=%d", model_key, len(prompt))
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
                duration = int((time.monotonic() - start) * 1000)
                return KimiResponse(
                    result=f"Request timed out after {timeout}s",
                    model=model_id,
                    usage={},
                    duration_ms=duration,
                    is_error=True,
                )
            except FileNotFoundError:
                duration = int((time.monotonic() - start) * 1000)
                return KimiResponse(
                    result=f"Kimi CLI not found at {self._cli_path}",
                    model=model_id,
                    usage={},
                    duration_ms=duration,
                    is_error=True,
                )

        duration = int((time.monotonic() - start) * 1000)

        if proc.returncode != 0:
            error_msg = stderr.decode().strip() if stderr else f"CLI exited with code {proc.returncode}"
            logger.error("Kimi CLI error: %s", error_msg)
            return KimiResponse(
                result=error_msg,
                model=model_id,
                usage={},
                duration_ms=duration,
                is_error=True,
            )

        # Parse JSON output
        raw = stdout.decode().strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            # If not valid JSON, return raw text
            return KimiResponse(
                result=raw,
                model=model_id,
                usage={},
                duration_ms=duration,
            )

        # Extract result text from JSON response
        result_text = self._extract_text_from_response(data)
        usage = {
            "input_tokens": data.get("usage", {}).get("input_tokens", 0),
            "output_tokens": data.get("usage", {}).get("output_tokens", 0),
            "cost_usd": data.get("usage", {}).get("cost_usd", 0),
        }

        return KimiResponse(
            result=result_text,
            model=data.get("model", model_id),
            usage=usage,
            duration_ms=duration,
        )

    def _extract_text_from_response(self, data: dict) -> str:
        """Extract text content from Kimi response."""
        content = data.get("content", [])
        if isinstance(content, list):
            texts = []
            for item in content:
                if isinstance(item, dict):
                    if item.get("type") == "text":
                        texts.append(item.get("text", ""))
            return "\n".join(texts)
        elif isinstance(content, str):
            return content
        return str(data)

    async def chat(
        self,
        prompt: str,
        model: str | None = None,
        system_prompt: str | None = None,
        max_budget_usd: float | None = None,
    ) -> KimiResponse:
        return await self._run_cli(
            prompt=prompt,
            model=model,
            system_prompt=system_prompt,
            max_budget_usd=max_budget_usd,
        )

    async def chat_stream(
        self,
        prompt: str,
        model: str | None = None,
        system_prompt: str | None = None,
        max_budget_usd: float | None = None,
    ):
        """Stream chat response using kimi CLI.

        Yields (event_type, data) tuples:
          ("delta", "partial text")   — text chunk
          ("done", {"result": ..., "usage": ...})  — final result
          ("error", "message")        — error
        """
        model_key, model_id, _ = self.resolve_model(model)
        timeout = settings.request_timeout

        cmd = [
            self._cli_path,
            "--print",
            "--output-format", "stream-json",
            "--model", model_id,
            "-p", prompt,
        ]

        if system_prompt:
            # Prepend system prompt to the prompt
            full_prompt = f"{system_prompt}\n\n{prompt}"
            cmd[-1] = full_prompt

        async with self._semaphore:
            logger.info("Running kimi CLI (streaming): model=%s prompt_len=%d", model_key, len(prompt))
            try:
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
            except FileNotFoundError:
                yield ("error", f"Kimi CLI not found at {self._cli_path}")
                return

            last_text = ""
            try:
                async def read_with_timeout():
                    return await proc.stdout.readline()

                while True:
                    try:
                        line = await asyncio.wait_for(read_with_timeout(), timeout=timeout)
                    except asyncio.TimeoutError:
                        proc.kill()
                        await proc.wait()
                        yield ("error", f"Stream timed out after {timeout}s")
                        return

                    if not line:
                        break

                    line_str = line.decode().strip()
                    if not line_str:
                        continue

                    try:
                        data = json.loads(line_str)
                    except json.JSONDecodeError:
                        continue

                    # Kimi stream-json outputs the full message
                    role = data.get("role", "")
                    content = data.get("content", [])
                    
                    if role == "assistant" and content:
                        full_text = self._extract_text_from_response(data)
                        # Yield only the new delta
                        if full_text and len(full_text) > len(last_text):
                            delta = full_text[len(last_text):]
                            last_text = full_text
                            yield ("delta", delta)

            except Exception as e:
                logger.error("Stream error: %s", e)
                yield ("error", str(e))

            await proc.wait()
            
            # Final done event
            yield ("done", {"result": last_text, "model": model_id, "usage": {"input_tokens": 0, "output_tokens": 0}})

    async def code(
        self,
        prompt: str,
        model: str | None = None,
        allowed_tools: list[str] | None = None,
        max_budget_usd: float | None = None,
    ) -> KimiResponse:
        # Kimi CLI uses --yolo for auto-approve mode which is similar to code mode
        # For now, just use regular chat as kimi handles tools differently
        return await self._run_cli(
            prompt=prompt,
            model=model,
            max_budget_usd=max_budget_usd,
        )

    async def analyze(
        self,
        prompt: str,
        context_files: list[str] | None = None,
        model: str | None = None,
        max_budget_usd: float | None = None,
    ) -> KimiResponse:
        full_prompt = prompt
        if context_files:
            file_contents = []
            for fpath in context_files:
                try:
                    with open(fpath, "r") as f:
                        content = f.read()
                    file_contents.append(f"--- {fpath} ---\n{content}")
                except Exception as e:
                    file_contents.append(f"--- {fpath} ---\n[Error reading: {e}]")
            full_prompt = (
                "Context files:\n\n"
                + "\n\n".join(file_contents)
                + "\n\n---\n\nTask:\n"
                + prompt
            )

        return await self._run_cli(
            prompt=full_prompt,
            model=model,
            max_budget_usd=max_budget_usd,
        )


# Singleton
kimi_service = KimiService()
