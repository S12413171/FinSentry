"""FastAPI application entry point."""

from fastapi import FastAPI

from finsentry.schemas.health import HealthResponse

app = FastAPI(
    title="FinSentry",
    description="Deterministic guardrails for BFSI conversational systems",
    version="0.1.0",
)


@app.get("/healthz", response_model=HealthResponse, tags=["health"])
def health_check() -> HealthResponse:
    """Report process liveness without exposing runtime configuration."""
    return HealthResponse(status="ok", service="finsentry")
