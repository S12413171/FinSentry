"""FastAPI application entry point."""

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from finsentry.guardrails.engine import enforce_output, evaluate
from finsentry.calculators.financial import calculate_emi, calculate_fd, calculate_rd
from finsentry.routing.service import QueryOrchestrator
from finsentry.schemas.contracts import (
    GuardrailDecision,
    GuardrailDirection,
    GuardrailRequest,
    OutputEnforcementRequest,
    PublicOutputRequest,
)
from finsentry.schemas.health import HealthResponse
from finsentry.schemas.query import (
    CalculationResponse,
    CalculatorRequest,
    ChatRequest,
    ChatResponse,
    EMICalculatorRequest,
    RDCalculatorRequest,
    RoutingMetrics,
)

app = FastAPI(
    title="FinSentry",
    description="Deterministic guardrails for BFSI conversational systems",
    version="0.1.0",
)

query_service = QueryOrchestrator()
knowledge_repository = query_service.knowledge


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
def evaluate_output(payload: PublicOutputRequest) -> GuardrailDecision:
    decision = enforce_output(OutputEnforcementRequest(
        response_text=payload.response_text,
        source=payload.source,
        context=payload.context,
        policy_version=payload.policy_version,
    ))
    return decision.model_copy(update={"policy_trace": ()})


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["local-first chat"])
def chat(payload: ChatRequest) -> ChatResponse:
    return query_service.chat(payload)


@app.get("/api/v1/knowledge/categories", tags=["knowledge"])
def knowledge_categories() -> dict[str, tuple[str, ...]]:
    return {"categories": knowledge_repository.categories()}


def _calculator_response(kind: str, result) -> CalculationResponse:
    summary = QueryOrchestrator._calculation_text(kind, result)
    checked = enforce_output(OutputEnforcementRequest(
        response_text=summary,
        source="calculator",
        required_disclosures=result.assumptions,
    ))
    if checked.verdict.value == "BLOCK":
        query_service.counters.record("SAFE_REFUSAL")
        raise HTTPException(status_code=503, detail="calculator response did not pass output policy")
    query_service.counters.record("LOCAL_CALCULATOR")
    return CalculationResponse(
        calculator=kind,
        principal_inr=result.principal,
        annual_rate_percent=result.annual_rate_percent,
        tenure_months=result.tenure_months,
        maturity_or_repayment_inr=result.total_repayment or result.maturity_amount,
        interest_or_cost_inr=result.interest_earned,
        total_contributions_inr=result.total_contributions,
        monthly_emi_inr=result.monthly_emi,
        assumptions=result.assumptions,
        rate_provenance="User-supplied hypothetical rate; not a bank quote.",
    )


@app.post("/api/v1/calculators/fd", response_model=CalculationResponse, tags=["calculators"])
def calculate_fd_endpoint(payload: CalculatorRequest) -> CalculationResponse:
    try:
        result = calculate_fd(payload.principal_inr, payload.annual_rate_percent, payload.tenure_months, payload.compounding_frequency)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="calculator inputs are outside supported limits") from exc
    return _calculator_response("FD", result)


@app.post("/api/v1/calculators/rd", response_model=CalculationResponse, tags=["calculators"])
def calculate_rd_endpoint(payload: RDCalculatorRequest) -> CalculationResponse:
    try:
        result = calculate_rd(payload.principal_inr, payload.annual_rate_percent, payload.tenure_months, payload.compounding_frequency)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="calculator inputs are outside supported limits") from exc
    return _calculator_response("RD", result)


@app.post("/api/v1/calculators/emi", response_model=CalculationResponse, tags=["calculators"])
def calculate_emi_endpoint(payload: EMICalculatorRequest) -> CalculationResponse:
    try:
        result = calculate_emi(payload.principal_inr, payload.annual_rate_percent, payload.tenure_months)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="calculator inputs are outside supported limits") from exc
    return _calculator_response("EMI", result)


@app.get("/api/v1/chat/metrics", response_model=RoutingMetrics, tags=["local-first chat"])
def routing_metrics() -> RoutingMetrics:
    return query_service.counters.snapshot()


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
