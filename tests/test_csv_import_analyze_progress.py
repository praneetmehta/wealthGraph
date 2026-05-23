import pytest

from app.services.csv_import_studio_service import analyze_import_studio


SAMPLE_CSV = (
    b"Date,Company,Shares,Price,Currency,Type\n"
    b"2024-01-15,Apple Inc,10,150.25,USD,Buy\n"
)


@pytest.mark.asyncio
async def test_analyze_import_studio_emits_progress(monkeypatch):
    events: list[dict] = []

    async def fake_resolve(value, *, module_type):
        return "AAPL", "Apple Inc.", "resolved_name", 0.94

    def on_progress(event: dict) -> None:
        events.append(event)

    monkeypatch.setattr(
        "app.services.security_resolution.resolve_identifier_for_module",
        fake_resolve,
    )

    await analyze_import_studio(SAMPLE_CSV, on_progress=on_progress)

    assert events
    assert events[0]["phase"] == "parsing"
    phases = {event["phase"] for event in events}
    assert "mapping" in phases
    assert "resolving" in phases or "rows" in phases
    assert events[-1]["progress"] == 100
