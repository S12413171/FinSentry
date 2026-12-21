"""Typed guardrail API and decision contracts."""

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class GuardrailDirection(str, Enum):
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"


class Severity(str, Enum):
    INFO = "INFO"
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Verdict(str, Enum):
    ALLOW = "ALLOW"
    MASK = "MASK"
    BLOCK = "BLOCK"
    ESCALATE = "ESCALATE"
    REQUIRE_AUTH = "REQUIRE_AUTH"


class DetectedEntity(BaseModel):
    model_config = ConfigDict(frozen=True)

    entity_type: str
    start: int
    end: int
    confidence: str


class PolicyViolation(BaseModel):
    model_config = ConfigDict(frozen=True)

    policy_id: str
    reason_code: str
    severity: Severity


class PolicyTrace(BaseModel):
    model_config = ConfigDict(frozen=True)

    policy_id: str
    priority: int
    matched: bool
    reason_codes: tuple[str, ...]


class PolicyConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    policy_version: str = Field(min_length=1, max_length=100)
    policies: list[dict[str, Any]]
    detection: "DetectionConfiguration"


class DetectionConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    account_number_min_length: int = Field(ge=1, le=32)
    account_number_max_length: int = Field(ge=1, le=32)
    cif_min_length: int = Field(ge=1, le=32)
    cif_max_length: int = Field(ge=1, le=32)
    cif_pattern: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def validate_ranges_and_pattern(self):
        if self.account_number_min_length > self.account_number_max_length:
            raise ValueError("invalid account number length range")
        if self.cif_min_length > self.cif_max_length:
            raise ValueError("invalid CIF length range")
        import re

        # Restrict policy regexes to concatenated character classes with simple
        # quantifiers; reject grouping/alternation/backreferences that can turn
        # hostile configuration into unbounded backtracking.
        if not self.cif_pattern.startswith("^") or not self.cif_pattern.endswith("$"):
            raise ValueError("CIF pattern must be anchored")
        body = self.cif_pattern[1:-1]
        if not re.fullmatch(r"(?:\[[A-Za-z0-9-]+\](?:\+|\*|\{\d+(?:,\d*)?\}))+", body):
            raise ValueError("CIF pattern uses unsupported regex syntax")
        re.compile(self.cif_pattern)
        return self


PolicyConfiguration.model_rebuild()


class OutputEnforcementRequest(BaseModel):
    """Untrusted response from any producer; no client trust bypass exists."""

    model_config = ConfigDict(extra="forbid")

    response_text: str = Field(min_length=1, max_length=20000)
    source: Literal["knowledge", "calculator", "tool", "llm", "fallback"]
    context: dict[str, Any] = Field(default_factory=dict)
    policy_version: str | None = Field(default=None, min_length=1, max_length=100)
    required_disclosures: tuple[str, ...] = Field(default_factory=tuple, max_length=20)


class PublicOutputRequest(BaseModel):
    """Public route contract cannot provide internal disclosure obligations."""

    model_config = ConfigDict(extra="forbid")

    response_text: str = Field(min_length=1, max_length=20000)
    source: Literal["knowledge", "calculator", "tool", "llm", "fallback"]
    context: dict[str, Any] = Field(default_factory=dict, max_length=32)
    policy_version: str | None = Field(default=None, min_length=1, max_length=100)


class GuardrailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=20000)
    direction: GuardrailDirection
    context: dict[str, Any] = Field(default_factory=dict)
    policy_version: str | None = Field(default=None, min_length=1, max_length=100)


class GuardrailDecision(BaseModel):
    model_config = ConfigDict(frozen=True)

    verdict: Verdict
    sanitized_text: str
    reason_codes: tuple[str, ...]
    matched_policy_ids: tuple[str, ...]
    policy_version: str
    detected_entity_types: tuple[str, ...]
    severity: Severity
    processing_allowed: bool
    external_llm_allowed: bool
    required_disclosures: tuple[str, ...]
    requires_escalation: bool
    requires_authentication: bool
    mask_required: bool
    policy_trace: tuple[PolicyTrace, ...]
    sanitized_input: str | None = None
    customer_response: str | None = None
    response_source: str | None = None
