"""FastAPI application entry point."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from finsentry.guardrails.engine import enforce_output, evaluate
from finsentry.schemas.contracts import (
    GuardrailDecision,
    GuardrailDirection,
    GuardrailRequest,
    OutputEnforcementRequest,
)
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


@app.post(
    "/api/v1/guardrails/input",
    response_model=GuardrailDecision,
    tags=["guardrails"],
)
def evaluate_input(payload: GuardrailRequest) -> GuardrailDecision:
    payload = payload.model_copy(update={"direction": GuardrailDirection.INPUT})
    decision = evaluate(payload)
    return decision.model_copy(update={"policy_trace": ()})


@app.post(
    "/api/v1/guardrails/output",
    response_model=GuardrailDecision,
    tags=["guardrails"],
)
def evaluate_output(payload: OutputEnforcementRequest) -> GuardrailDecision:
    decision = enforce_output(payload)
    return decision.model_copy(update={"policy_trace": ()})


@app.exception_handler(RequestValidationError)
async def safe_validation_error(
    _request: Request,
    _exc: RequestValidationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": "request validation failed",
            "reason_code": "SAFE_VALIDATION_ERROR",
        },
    )
