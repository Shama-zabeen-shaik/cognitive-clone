"""FastAPI application factory for the Seventh Sense backend.

Starts the Bluetooth RFCOMM bridge on startup when
``SEVENTH_SENSE_BLUETOOTH_ENABLED=true`` is set in the environment / .env.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.paths import frontend_dist_dir
from app.storage.db import init_db

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start optional services on startup; clean up on shutdown."""
    settings = get_settings()
    configure_logging(settings.log_level)
    init_db()

    # ---- Bluetooth RFCOMM bridge (optional) ---------------------------------
    if settings.bluetooth_enabled:
        from app.services.bluetooth_bridge import start_bluetooth_bridge

        loop = asyncio.get_event_loop()
        start_bluetooth_bridge(loop)
        logger.info("Bluetooth bridge started (SEVENTH_SENSE_BLUETOOTH_ENABLED=true)")
    else:
        logger.info(
            "Bluetooth bridge disabled (set SEVENTH_SENSE_BLUETOOTH_ENABLED=true to enable)"
        )

    yield  # application runs here

    # ---- Shutdown -----------------------------------------------------------
    if settings.bluetooth_enabled:
        from app.services.bluetooth_bridge import stop_bluetooth_bridge

        stop_bluetooth_bridge()
        logger.info("Bluetooth bridge stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)
    frontend_dist = frontend_dist_dir()
    if (frontend_dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="dashboard")
    return app


app = create_app()
