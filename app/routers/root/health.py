from datetime import UTC, datetime

from fastapi import APIRouter, Request
from loguru import logger
from pydantic import BaseModel, Field

from app import Settings

router = APIRouter()
_logger = logger.bind(classname="HealthRouter")


class HealthResponse(BaseModel):
    status: str = Field(
        ..., description="Health status (healthy, starting, or failure reason)"
    )
    version: str = Field(..., description="Plugin version")
    state: str = Field(..., description="Current lifecycle state")
    timestamp: datetime = Field(..., description="Response timestamp")


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    lifecycle = request.app.state.lifecycle
    return HealthResponse(
        status=lifecycle.status,
        version=Settings.plugin_version,
        state=lifecycle.state,
        timestamp=datetime.now(UTC),
    )
