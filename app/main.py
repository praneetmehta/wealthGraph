from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.analytics_router import router as analytics_router
from app.api.asset_router import router as asset_router
from app.api.auth_router import router as auth_router
from app.api.chat_router import router as chat_router
from app.api.corporate_action_router import router as corporate_action_router
from app.api.news_router import router as news_router
from app.api.profile_router import router as profile_router
from app.api.snapshot_router import router as snapshot_router
from app.db.session import init_db
from app.services.price_stream import PriceStreamManager
from app.services.registry import registry
from app.services.scheduler import shutdown_scheduler, start_scheduler
from app.shutdown_hooks import install_uvicorn_shutdown_hook


@asynccontextmanager
async def lifespan(app: FastAPI):
    install_uvicorn_shutdown_hook()
    PriceStreamManager.reset_for_startup()
    init_db()
    registry.discover_modules()
    start_scheduler()
    yield
    await PriceStreamManager.disconnect_all()
    shutdown_scheduler()


app = FastAPI(title="WealthGraph", lifespan=lifespan)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://192.168.178.80:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(asset_router)
app.include_router(chat_router)
app.include_router(corporate_action_router)
app.include_router(snapshot_router)
app.include_router(profile_router)
app.include_router(analytics_router)
app.include_router(news_router)


@app.get("/")
async def root():
    return {"message": "Welcome to WealthGraph API"}
