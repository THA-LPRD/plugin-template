from contextlib import asynccontextmanager

from fastapi import FastAPI
from loguru import logger

from app import Settings
from app.lifecycle import Lifecycle
from app.routers.root import router

_logger = logger.bind(classname="Main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _logger.info("Starting plugin")

    lifecycle = Lifecycle()
    app.state.lifecycle = lifecycle

    try:
        await lifecycle.start()
        _logger.info("Plugin is ready to serve")
    except RuntimeError as e:
        _logger.error(f"Lifecycle failed: {e}")

    yield

    _logger.info("Shutting down plugin")


app = FastAPI(
    title="LPRD Plugin",
    version=Settings.plugin_version,
    description="LPRD plugin template",
    lifespan=lifespan,
)

app.include_router(router)
