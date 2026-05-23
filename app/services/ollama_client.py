"""Thin async client for a local Ollama instance."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

import httpx

from app.db.config import settings

logger = logging.getLogger(__name__)

_JSON_FENCE_PATTERN = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL | re.IGNORECASE)


def _base_url() -> str:
    return settings.OLLAMA_BASE_URL.rstrip("/")


def _model_name() -> str:
    return settings.OLLAMA_MODEL


def model_is_available(model_names: List[str], target: str) -> bool:
    target_base = target.split(":")[0]
    for name in model_names:
        if name == target or name.startswith(f"{target}:"):
            return True
        if name.split(":")[0] == target_base:
            return True
    return False


def _model_is_available(model_names: List[str], target: str) -> bool:
    return model_is_available(model_names, target)


def _strip_response_wrappers(text: str) -> str:
    cleaned = text.strip()
    fence = _JSON_FENCE_PATTERN.match(cleaned)
    if fence:
        return fence.group(1).strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    return cleaned


def _extract_balanced_object(text: str) -> Optional[str]:
    """Return the first balanced {...} slice, respecting JSON string escaping."""
    start = text.find("{")
    if start < 0:
        return None

    depth = 0
    in_string = False
    escape = False

    for index in range(start, len(text)):
        char = text[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start:index + 1]

    return None


def _repair_json_text(text: str) -> str:
    """Best-effort cleanup for common model JSON mistakes."""
    cleaned = re.sub(r",(\s*[}\]])", r"\1", text)
    return cleaned


def parse_json_object(content: str) -> Dict[str, Any]:
    """
    Parse a JSON object from model output.

    Reasoning models (e.g. Phi) may wrap JSON in markdown fences, emit thinking
    tags, or append trailing text that breaks a plain ``json.loads`` call.
    """
    text = _strip_response_wrappers(content.strip())
    if not text:
        raise ValueError("Empty response from Ollama")

    candidates: List[str] = [text]
    sliced = text[text.find("{"):] if "{" in text else text
    if sliced not in candidates:
        candidates.append(sliced)

    balanced = _extract_balanced_object(text)
    if balanced and balanced not in candidates:
        candidates.append(balanced)

    repaired = _repair_json_text(text)
    if repaired not in candidates:
        candidates.append(repaired)
    repaired_balanced = _extract_balanced_object(repaired)
    if repaired_balanced and repaired_balanced not in candidates:
        candidates.append(repaired_balanced)

    last_error: Optional[Exception] = None
    for candidate in candidates:
        for loader in (json.loads, _raw_decode):
            try:
                parsed = loader(candidate)
            except json.JSONDecodeError as exc:
                last_error = exc
                continue
            if isinstance(parsed, dict):
                return parsed
            last_error = ValueError("Ollama response was not a JSON object")

    message = str(last_error) if last_error else "invalid JSON"
    logger.debug("Failed to parse Ollama JSON (%s chars): %s", len(content), message)
    raise ValueError(f"Could not parse JSON from Ollama response: {message}")


def _raw_decode(text: str) -> Any:
    parsed, _end = json.JSONDecoder().raw_decode(text)
    return parsed


async def list_ollama_models() -> List[str]:
    """Return model names reported by the local Ollama instance."""
    async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
        response = await client.get(f"{_base_url()}/api/tags")
        response.raise_for_status()
        payload = response.json()
    return [str(item.get("name", "")) for item in payload.get("models", [])]


async def get_ollama_status(model: Optional[str] = None) -> Tuple[bool, Optional[str]]:
    """
    Return (available, message).
    Available when Ollama responds and the target model is present.
    """
    target = model or _model_name()
    try:
        model_names = await list_ollama_models()
    except httpx.ConnectError:
        return False, "Cannot reach Ollama — start it locally (ollama serve)"
    except httpx.TimeoutException:
        return False, "Ollama timed out — check that it is running"
    except Exception as exc:
        logger.debug("Ollama status check failed: %s", exc)
        return False, "Ollama is not responding"

    if not _model_is_available(model_names, target):
        return False, f"Model '{target}' not found — run: ollama pull {target}"

    return True, None


ContentCallback = Callable[[str, int], None]
TokenCallback = Callable[[str], None]


async def warm_model(*, model: Optional[str] = None, keep_alive: Optional[str] = None) -> None:
    """Load the model into memory with an extended keep-alive window."""
    target = model or _model_name()
    alive = keep_alive if keep_alive is not None else settings.OLLAMA_KEEP_ALIVE
    body = {
        "model": target,
        "prompt": " ",
        "stream": False,
        "keep_alive": alive,
        "options": {"num_predict": 1},
    }
    timeout = settings.OLLAMA_WARM_TIMEOUT_SECONDS
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{_base_url()}/api/generate", json=body)
        response.raise_for_status()


async def unload_model(*, model: Optional[str] = None) -> None:
    """Unload the model from Ollama memory (keep_alive=0)."""
    target = model or _model_name()
    body = {
        "model": target,
        "prompt": " ",
        "stream": False,
        "keep_alive": 0,
        "options": {"num_predict": 1},
    }
    timeout = settings.OLLAMA_TIMEOUT_SECONDS
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{_base_url()}/api/generate", json=body)
        response.raise_for_status()


async def list_loaded_models() -> List[str]:
    """Return model names currently loaded in Ollama memory."""
    async with httpx.AsyncClient(timeout=settings.OLLAMA_TIMEOUT_SECONDS) as client:
        response = await client.get(f"{_base_url()}/api/ps")
        response.raise_for_status()
        payload = response.json()
    return [str(item.get("name", "")) for item in payload.get("models", []) if item.get("name")]


def model_is_loaded(loaded_names: List[str], target: str) -> bool:
    """True when ``target`` matches a loaded Ollama model name."""
    return model_is_available(loaded_names, target)


async def chat_stream_text(
    messages: List[Dict[str, str]],
    *,
    model: Optional[str] = None,
    keep_alive: Optional[str] = None,
    on_token: Optional[TokenCallback] = None,
) -> str:
    """Stream a plain-text assistant reply (not JSON)."""
    body: Dict[str, Any] = {
        "model": model or _model_name(),
        "messages": messages,
        "stream": True,
    }
    if keep_alive is not None:
        body["keep_alive"] = keep_alive
    elif settings.OLLAMA_KEEP_ALIVE:
        body["keep_alive"] = settings.OLLAMA_KEEP_ALIVE

    content_parts: List[str] = []
    async with httpx.AsyncClient(timeout=settings.OLLAMA_GENERATE_TIMEOUT_SECONDS) as client:
        async with client.stream("POST", f"{_base_url()}/api/chat", json=body) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("done"):
                    break
                piece = chunk.get("message", {}).get("content", "")
                if not piece:
                    continue
                content_parts.append(piece)
                if on_token:
                    on_token(piece)

    return "".join(content_parts)


async def chat_json_stream(
    messages: List[Dict[str, str]],
    *,
    model: Optional[str] = None,
    on_content: Optional[ContentCallback] = None,
) -> Dict[str, Any]:
    """
    Stream Ollama chat and parse JSON from the assembled assistant message.

    Invokes on_content(full_text_so_far, latest_chunk_len) as tokens arrive.
    """
    body = {
        "model": model or _model_name(),
        "messages": messages,
        "stream": True,
        "format": "json",
    }

    content_parts: List[str] = []

    async with httpx.AsyncClient(timeout=settings.OLLAMA_GENERATE_TIMEOUT_SECONDS) as client:
        async with client.stream("POST", f"{_base_url()}/api/chat", json=body) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                chunk = json.loads(line)
                if chunk.get("done"):
                    break
                piece = chunk.get("message", {}).get("content", "")
                if not piece:
                    continue
                content_parts.append(piece)
                if on_content:
                    on_content("".join(content_parts), len(piece))

    content = "".join(content_parts)
    return parse_json_object(content)


async def chat_json(
    messages: List[Dict[str, str]],
    *,
    model: Optional[str] = None,
    timeout_seconds: Optional[float] = None,
) -> Dict[str, Any]:
    """Call Ollama chat API and parse a JSON object from the assistant message."""
    body = {
        "model": model or _model_name(),
        "messages": messages,
        "stream": False,
        "format": "json",
    }

    timeout = timeout_seconds or settings.OLLAMA_GENERATE_TIMEOUT_SECONDS
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(f"{_base_url()}/api/chat", json=body)
        response.raise_for_status()
        payload = response.json()

    content = payload.get("message", {}).get("content", "")
    return parse_json_object(content)
