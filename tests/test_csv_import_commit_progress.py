import pytest
from datetime import date, datetime, timezone

from app.schemas.csv_import import CsvImportPreviewResponse, CsvImportPreviewRow
from app.services.csv_import_service import commit_preview_rows


def _preview_row(**kwargs) -> CsvImportPreviewRow:
    defaults = {
        "row_number": 1,
        "module_type": "stock",
        "transaction_type": "buy",
        "identifier": "AAPL",
        "friendly_name": "Apple Inc.",
        "quantity": 10.0,
        "price_per_unit": 150.0,
        "currency": "USD",
        "action": "asset_created",
        "trade_date": date(2024, 1, 15),
        "trade_timestamp": datetime(2024, 1, 15, tzinfo=timezone.utc),
    }
    defaults.update(kwargs)
    return CsvImportPreviewRow(**defaults)


@pytest.mark.asyncio
async def test_commit_preview_rows_emits_progress(monkeypatch):
    events: list[dict] = []
    scheduled: list[int] = []

    async def fake_persist(session, user_id, row, *, import_hash):
        return "asset_created", 1, 10

    async def fake_splits(session, user_id, *, source):
        class Result:
            applied = 0

        return Result()

    def fake_schedule(user_id: int) -> None:
        scheduled.append(user_id)

    async def fake_apply_up_to(session, user_id, asset_id, as_of, *, source="auto"):
        return []

    monkeypatch.setattr("app.services.csv_import_service._persist_row", fake_persist)
    monkeypatch.setattr(
        "app.services.corporate_action_service.auto_apply_splits_for_user",
        fake_splits,
    )
    monkeypatch.setattr(
        "app.services.corporate_action_service.apply_yahoo_splits_for_asset_up_to",
        fake_apply_up_to,
    )
    monkeypatch.setattr(
        "app.services.snapshot_rebuild_jobs.schedule_snapshot_rebuild_after_import",
        fake_schedule,
    )
    monkeypatch.setattr(
        "app.services.csv_import_service.get_user_import_hashes",
        lambda session, user_id: set(),
    )
    monkeypatch.setattr(
        "app.services.csv_import_service.create_import_batch",
        lambda session, user_id, source: type("Batch", (), {"id": 1, "summary_json": {}})(),
    )
    monkeypatch.setattr("app.services.csv_import_service.record_batch_item", lambda *args, **kwargs: None)

    preview = CsvImportPreviewResponse(
        preview=[_preview_row()],
        summary={"asset_created": 1},
        errors=[],
    )

    class FakeUser:
        id = 1

    class FakeSession:
        def add(self, obj):
            return None

        def flush(self):
            return None

        def commit(self):
            return None

        def exec(self, stmt):
            fake_item = type(
                "Item",
                (),
                {
                    "row_number": 1,
                    "action": "asset_created",
                    "asset_id": 1,
                    "transaction_id": 10,
                    "asset_created": True,
                    "preview_json": {"trade_date": "2024-01-15"},
                },
            )()
            return type(
                "Result",
                (),
                {"all": lambda self: [fake_item], "first": lambda self: None},
            )()

    def on_progress(event: dict) -> None:
        events.append(event)

    result = await commit_preview_rows(
        FakeSession(),
        FakeUser(),
        preview,
        on_progress=on_progress,
    )

    assert events
    assert events[0]["phase"] == "importing"
    phases = {event["phase"] for event in events}
    assert "postprocess" in phases
    assert "finalizing" in phases
    assert events[-1]["progress"] == 100
    assert result.total_transactions == 1
    assert result.snapshot_rebuild_recommended is True
    assert result.snapshot_impact == "minor"
    assert result.snapshot_rebuild_auto is False
    assert scheduled == []
