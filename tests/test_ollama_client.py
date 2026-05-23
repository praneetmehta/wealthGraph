"""Tests for Ollama JSON response parsing."""

import json

import pytest

from app.services.ollama_client import parse_json_object


def test_parse_json_object_from_plain_payload():
    parsed = parse_json_object('{"headline":"Hi","items":[]}')
    assert parsed["headline"] == "Hi"


def test_parse_json_object_strips_markdown_fence():
    raw = """```json
{"headline":"Hi","items":[{"kind":"tip","title":"A","detail":"B","priority":"low"}]}
```"""
    parsed = parse_json_object(raw)
    assert len(parsed["items"]) == 1


def test_parse_json_object_ignores_trailing_text():
    payload = {
        "headline": "SPY strength supports holdings",
        "items": [
            {
                "kind": "insight",
                "title": "Watch SPY",
                "detail": "Headlines show SPY at record highs.",
                "priority": "high",
            }
        ],
    }
    raw = json.dumps(payload) + "\n\nExtra commentary that phi sometimes appends."
    parsed = parse_json_object(raw)
    assert parsed["headline"] == payload["headline"]
    assert len(parsed["items"]) == 1


def test_parse_json_object_extracts_first_balanced_object():
    raw = (
        'Preamble text {"headline":"Ok","items":[{"kind":"tip","title":"T","detail":"D","priority":"low"}]} '
        '{"ignored": true}'
    )
    parsed = parse_json_object(raw)
    assert parsed["headline"] == "Ok"


def test_parse_json_object_raises_on_empty():
    with pytest.raises(ValueError, match="Empty response"):
        parse_json_object("   ")
