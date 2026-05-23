import logging

import uvicorn.server

logger = logging.getLogger(__name__)


def install_uvicorn_shutdown_hook() -> None:
    """Close SSE streams when uvicorn receives SIGTERM (reload), before it waits on connections."""
    if getattr(uvicorn.server.Server.handle_exit, "_sse_hook_installed", False):
        return

    original = uvicorn.server.Server.handle_exit

    def handle_exit_with_sse(self, sig, frame):
        from app.services.price_stream import PriceStreamManager

        closed = PriceStreamManager.close_all_sync()
        if closed:
            logger.info("Closed %d SSE price-stream client(s) for shutdown", closed)
        original(self, sig, frame)

    handle_exit_with_sse._sse_hook_installed = True  # type: ignore[attr-defined]
    uvicorn.server.Server.handle_exit = handle_exit_with_sse
