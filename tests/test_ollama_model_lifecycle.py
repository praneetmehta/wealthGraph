"""Ollama model load/unload helpers."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.services.ollama_client import (
    list_loaded_models,
    model_is_loaded,
    unload_model,
)


@pytest.mark.asyncio
async def test_unload_model_posts_keep_alive_zero():
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_client = AsyncMock()
    mock_client.post = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.services.ollama_client.httpx.AsyncClient", return_value=mock_client):
        await unload_model(model="llama3.2:latest")

    mock_client.post.assert_awaited_once()
    call_args = mock_client.post.call_args
    assert call_args[0][0].endswith("/api/generate")
    assert call_args[1]["json"]["keep_alive"] == 0
    assert call_args[1]["json"]["model"] == "llama3.2:latest"


@pytest.mark.asyncio
async def test_list_loaded_models():
    mock_response = MagicMock()
    mock_response.raise_for_status = MagicMock()
    mock_response.json.return_value = {
        "models": [{"name": "llama3.2:latest", "size": 123}],
    }
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=None)

    with patch("app.services.ollama_client.httpx.AsyncClient", return_value=mock_client):
        names = await list_loaded_models()

    assert names == ["llama3.2:latest"]


def test_model_is_loaded_matches_tag_and_base():
    loaded = ["llama3.2:latest"]
    assert model_is_loaded(loaded, "llama3.2:latest") is True
    assert model_is_loaded(loaded, "llama3.2") is True
    assert model_is_loaded(loaded, "mistral") is False
