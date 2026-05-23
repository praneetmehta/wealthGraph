import asyncio
import logging
from typing import List

logger = logging.getLogger(__name__)

_SHUTDOWN = object()


class PriceStreamManager:
    """Maintains a set of per-connection asyncio.Queues and broadcasts JSON payloads to all."""

    SHUTDOWN = _SHUTDOWN
    _clients: List[asyncio.Queue] = []
    _shutting_down = False

    @classmethod
    def reset_for_startup(cls) -> None:
        cls._shutting_down = False

    @classmethod
    def is_shutting_down(cls) -> bool:
        return cls._shutting_down

    @classmethod
    async def add_client(cls, queue: asyncio.Queue) -> None:
        cls._clients.append(queue)

    @classmethod
    async def remove_client(cls, queue: asyncio.Queue) -> None:
        if queue in cls._clients:
            cls._clients.remove(queue)

    @classmethod
    async def broadcast(cls, payload: dict) -> None:
        dead_clients = []
        for queue in cls._clients:
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                dead_clients.append(queue)
            except Exception:
                dead_clients.append(queue)

        for dead in dead_clients:
            if dead in cls._clients:
                cls._clients.remove(dead)

    @classmethod
    def close_all_sync(cls) -> int:
        """
        Synchronously signal every SSE client to exit.
        Safe to call from uvicorn's SIGTERM handler before connection drain.
        """
        cls._shutting_down = True
        clients = list(cls._clients)
        for queue in clients:
            try:
                queue.put_nowait(_SHUTDOWN)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    queue.put_nowait(_SHUTDOWN)
                except asyncio.QueueFull:
                    pass
        cls._clients.clear()
        return len(clients)

    @classmethod
    async def disconnect_all(cls) -> None:
        """Async wrapper used during normal app shutdown."""
        closed = cls.close_all_sync()
        if closed:
            logger.info("Disconnected %d SSE price-stream client(s)", closed)
