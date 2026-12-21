"""Typed health endpoint contract."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Minimal liveness response."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok"]
    service: Literal["finsentry"]
