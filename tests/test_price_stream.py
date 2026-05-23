import asyncio

import pytest

from app.services.price_stream import PriceStreamManager


@pytest.fixture(autouse=True)
def clear_clients():
    PriceStreamManager._clients.clear()
    PriceStreamManager.reset_for_startup()
    yield
    PriceStreamManager._clients.clear()
    PriceStreamManager.reset_for_startup()


@pytest.mark.asyncio
async def test_disconnect_all_closes_sse_clients():
    queue = asyncio.Queue(maxsize=10)
    await PriceStreamManager.add_client(queue)

    await PriceStreamManager.disconnect_all()

    assert queue.get_nowait() is PriceStreamManager.SHUTDOWN
    assert PriceStreamManager._clients == []
    assert PriceStreamManager.is_shutting_down()


def test_close_all_sync_is_immediate():
    queue = asyncio.Queue(maxsize=10)
    PriceStreamManager._clients.append(queue)

    closed = PriceStreamManager.close_all_sync()

    assert closed == 1
    assert queue.get_nowait() is PriceStreamManager.SHUTDOWN
    assert PriceStreamManager.is_shutting_down()
