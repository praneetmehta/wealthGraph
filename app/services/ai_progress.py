"""Progress estimation for streamed Ollama JSON responses."""

from __future__ import annotations

# Typical daily-brief JSON payload size (chars). Used only for UI estimation —
# Ollama does not expose total output length before generation finishes.
DAILY_BRIEF_EXPECTED_CHARS = 900


def estimate_stream_progress(content_length: int, *, expected_chars: int = DAILY_BRIEF_EXPECTED_CHARS) -> int:
    """
    Map streamed character count to 20–92% while the model is still writing.

    Returns an integer 0–100. Not a true time-remaining estimate.
    """
    if content_length <= 0:
        return 20
    ratio = min(1.0, content_length / max(expected_chars, 1))
    return min(92, 20 + int(ratio * 72))
