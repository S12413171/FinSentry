"""Typed public contracts for local query resolution and calculators."""

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=20000)
    session_id: str | None = Field(
        default=None,
        min_length=36,
        max_length=36,
        pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$",
    )


class ChatResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    response: str
    routing_source: Literal[
        "LOCAL_KNOWLEDGE", "LOCAL_CALCULATOR", "CLARIFICATION",
        "AUTH_REQUIRED", "ESCALATION_REQUIRED", "SAFE_REFUSAL", "AUTHORIZED_TOOL",
        "LLM_FALLBACK_ELIGIBLE", "LLM_RESPONSE", "UNRESOLVED",
    ]
    intent: str
    confidence: Literal["HIGH", "MEDIUM", "LOW"]
    guardrail_verdict: str
    workflow_status: str
    obligations: tuple[str, ...] = ()
    knowledge_id: str | None = None
    source_title: str | None = None
    source_url: str | None = None
    rate_provenance: str | None = None
    actual_llm_calls: int = 0
    session_id: str


class CalculatorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    principal_inr: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    annual_rate_percent: Decimal = Field(ge=0, le=100, max_digits=7, decimal_places=4)
    tenure_months: int = Field(ge=1, le=1200)
    compounding_frequency: Literal[1, 2, 4, 12] = 4


class RDCalculatorRequest(CalculatorRequest):
    tenure_months: int = Field(ge=1, le=600)


class EMICalculatorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    principal_inr: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    annual_rate_percent: Decimal = Field(ge=0, le=100, max_digits=7, decimal_places=4)
    tenure_months: int = Field(ge=1, le=600)


class CalculationResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    calculator: Literal["FD", "RD", "EMI"]
    principal_inr: Decimal
    annual_rate_percent: Decimal
    tenure_months: int
    maturity_or_repayment_inr: Decimal
    interest_or_cost_inr: Decimal
    total_contributions_inr: Decimal | None = None
    monthly_emi_inr: Decimal | None = None
    assumptions: tuple[str, ...]
    rate_provenance: str


class RoutingMetrics(BaseModel):
    total_requests: int
    locally_resolved: int
    allowed_requests: int = 0
    masked_requests: int = 0
    guardrail_blocked_requests: int = 0
    clarification_requests: int
    authentication_required: int
    escalations: int
    blocked_requests: int
    unresolved_requests: int
    llm_fallback_eligible: int
    actual_llm_api_calls: int
    provider_successes: int = 0
    provider_failures: int = 0
    successful_local_knowledge: int = 0
    successful_local_calculators: int = 0
    successful_authorized_tools: int = 0
    output_blocked_provider_responses: int = 0
