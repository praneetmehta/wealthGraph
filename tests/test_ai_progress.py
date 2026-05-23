from app.services.ai_progress import estimate_stream_progress


def test_estimate_stream_progress_grows_with_content():
    assert estimate_stream_progress(0) == 20
    mid = estimate_stream_progress(450)
    late = estimate_stream_progress(900)
    assert mid > 20
    assert late > mid
    assert late <= 92


def test_estimate_stream_progress_caps_at_92():
    assert estimate_stream_progress(5000) == 92
