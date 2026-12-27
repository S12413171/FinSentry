"""Local-first chat orchestration with a policy-gated informational fallback."""

import re
import threading
from datetime import date
from dataclasses import dataclass
from decimal import Decimal

from finsentry.calculators.financial import (
    CalculationResult,
    calculate_emi,
    calculate_fd,
    calculate_rd,
    parse_financial_entities,
)
from finsentry.guardrails.engine import enforce_output, evaluate
from finsentry.knowledge.repository import KnowledgeRepository
from finsentry.routing.classifier import Intent, IntentClassification, classify
from finsentry.routing.sessions import ConversationState, SessionStore
from finsentry.schemas.contracts import (
    GuardrailDirection,
    GuardrailDecision,
    GuardrailRequest,
    OutputEnforcementRequest,
    Verdict,
)
from finsentry.schemas.query import ChatRequest, ChatResponse, RoutingMetrics
from finsentry.llm_adapters.provider import configured_adapter
from finsentry.database import SessionLocal, Product
from sqlalchemy import select

SAFE_FALLBACK = "I cannot provide that answer safely. Please use your bank's verified channel for account-specific help."
AUTH_RESPONSE = "This request needs an authenticated banking workflow. No account information was accessed and no action was taken."
ESCALATION_RESPONSE = "This request needs review through a verified support channel. No complaint was submitted by this demonstration."
MISSING_LABELS = {
    "amount_inr": "the amount",
    "tenure_months": "the tenure in months or years",
    "rate_percent": "the annual interest rate, or tell me to use a hypothetical rate",
}


class RequestCounters:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._values = {
            "total_requests": 0, "locally_resolved": 0,
            "allowed_requests": 0, "masked_requests": 0,
            "guardrail_blocked_requests": 0,
            "clarification_requests": 0, "authentication_required": 0,
            "escalations": 0, "blocked_requests": 0,
            "unresolved_requests": 0, "llm_fallback_eligible": 0,
            "actual_llm_api_calls": 0,
            "provider_successes": 0, "provider_failures": 0,
            "successful_local_knowledge":0,"successful_local_calculators":0,
            "successful_authorized_tools":0,"output_blocked_provider_responses":0,
        }

    def record_guardrail(self, verdict: str, mask_required: bool) -> None:
        with self._lock:
            if verdict in {"ALLOW", "MASK"}:
                self._values["allowed_requests"] += 1
            elif verdict == "BLOCK":
                self._values["guardrail_blocked_requests"] += 1
            if mask_required:
                self._values["masked_requests"] += 1

    def record(self, route: str) -> None:
        with self._lock:
            self._values["total_requests"] += 1
            key = {
                "LOCAL_KNOWLEDGE": "locally_resolved",
                "LOCAL_CALCULATOR": "locally_resolved",
                "CLARIFICATION": "clarification_requests",
                "AUTH_REQUIRED": "authentication_required",
                "ESCALATION_REQUIRED": "escalations",
                "SAFE_REFUSAL": "blocked_requests",
                "UNRESOLVED": "unresolved_requests",
                "LLM_FALLBACK_ELIGIBLE": "llm_fallback_eligible",
            }.get(route)
            if key:
                self._values[key] += 1
            specific={"LOCAL_KNOWLEDGE":"successful_local_knowledge","LOCAL_CALCULATOR":"successful_local_calculators","AUTHORIZED_TOOL":"successful_authorized_tools"}.get(route)
            if specific: self._values[specific]+=1

    def snapshot(self) -> RoutingMetrics:
        with self._lock:
            return RoutingMetrics(**self._values)


@dataclass(frozen=True)
class ChatOutcome:
    result: ChatResponse


class QueryOrchestrator:
    def __init__(
        self,
        knowledge: KnowledgeRepository | None = None,
        sessions: SessionStore | None = None,
        counters: RequestCounters | None = None,
        llm_adapter=None,
    ) -> None:
        self.knowledge = knowledge or KnowledgeRepository()
        self.sessions = sessions or SessionStore()
        self.counters = counters or RequestCounters()
        self.llm_adapter = llm_adapter or configured_adapter()

    def chat(self, request: ChatRequest, guard: GuardrailDecision | None = None) -> ChatResponse:
        guard = guard or evaluate(GuardrailRequest(text=request.text, direction=GuardrailDirection.INPUT))
        self.counters.record_guardrail(guard.verdict.value, guard.mask_required)
        session_id, state = self.sessions.get(request.session_id)
        sanitized = guard.sanitized_input if guard.sanitized_input is not None else guard.sanitized_text
        classification = classify(sanitized, self.knowledge)

        if re.search(r"\b(cancel|reset|start over|clear this)\b", sanitized, re.I):
            self.sessions.clear(session_id)
            return self._answer("Your clarification state has been cleared.", "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id, source_title="FinSentry local session control")

        if guard.verdict == Verdict.BLOCK:
            return self._answer(guard.sanitized_text, "SAFE_REFUSAL", classification, guard.verdict.value, "BLOCKED", session_id)

        obligations: set[str] = set()
        if guard.mask_required:
            obligations.add("INPUT_MASKED")
        if guard.requires_authentication or guard.verdict == Verdict.REQUIRE_AUTH:
            obligations.add("AUTHENTICATION_REQUIRED")
            if classification.intent == Intent.FRAUD_REPORT:
                obligations.add("HUMAN_REVIEW_REQUIRED")
            return self._answer(AUTH_RESPONSE, "AUTH_REQUIRED", classification, guard.verdict.value, "AUTH_REQUIRED", session_id, obligations=obligations)
        if guard.requires_escalation or guard.verdict == Verdict.ESCALATE:
            obligations.add("HUMAN_ESCALATION_REQUIRED")
            return self._answer(ESCALATION_RESPONSE, "ESCALATION_REQUIRED", classification, guard.verdict.value, "ESCALATION_REQUIRED", session_id, obligations=obligations)
        if not guard.processing_allowed:
            return self._answer(SAFE_FALLBACK, "SAFE_REFUSAL", classification, guard.verdict.value, "PROCESSING_DENIED", session_id)
        if classification.intent in {Intent.COMPLAINT, Intent.FRAUD_REPORT, Intent.HUMAN_ESCALATION}:
            obligations.add("HUMAN_ESCALATION_REQUIRED")
            return self._answer(ESCALATION_RESPONSE, "ESCALATION_REQUIRED", classification, guard.verdict.value, "ESCALATION_REQUIRED", session_id, obligations=obligations)

        entities = parse_financial_entities(sanitized)
        intent = classification.intent
        if state and intent in {Intent.UNKNOWN, Intent.RATE_INQUIRY}:
            intent = Intent(state.intent)
            classification = IntentClassification(intent, "HIGH", max(classification.score, .9), classification.knowledge_id)
            entities = type(entities)(
                amount_inr=entities.amount_inr if entities.amount_inr is not None else state.amount_inr,
                rate_percent=entities.rate_percent if entities.rate_percent is not None else state.rate_percent,
                tenure_months=entities.tenure_months if entities.tenure_months is not None else state.tenure_months,
                compounding_frequency=entities.compounding_frequency or state.compounding_frequency,
            )
        elif state and intent != Intent(state.intent):
            self.sessions.clear(session_id)
            state = None

        if intent in {Intent.FD_CALCULATION, Intent.RD_CALCULATION, Intent.EMI_CALCULATION}:
            amount = entities.amount_inr
            rate = entities.rate_percent
            tenure = entities.tenure_months
            product = None
            if intent == Intent.FD_CALCULATION and rate is None:
                try:
                    with SessionLocal() as db:
                        products=list(db.scalars(select(Product).where(Product.kind=="FD",Product.effective_date<=date.today().isoformat(),Product.review_date>=date.today().isoformat())))
                    applicable=[p for p in products if (tenure is None or p.tenure_min_months<=tenure<=p.tenure_max_months)]
                    distinct={(p.annual_rate,p.compounding_frequency,p.provenance) for p in applicable}
                    if len(distinct)==1:
                        product=applicable[0]
                        rate=Decimal(product.annual_rate)
                        entities=type(entities)(amount_inr=amount,rate_percent=rate,tenure_months=tenure,compounding_frequency=product.compounding_frequency)
                    elif len(distinct)>1:
                        return self._answer("More than one demonstration FD rate applies. Please specify the product or customer category.","CLARIFICATION",classification,guard.verdict.value,"PRODUCT_AMBIGUOUS",session_id)
                except Exception:
                    product=None
            missing = [key for key, value in (("amount_inr", amount), ("tenure_months", tenure), ("rate_percent", rate)) if value is None]
            if missing:
                self.sessions.put(session_id, ConversationState(intent.value, amount, rate, tenure, entities.compounding_frequency))
                ask = self._clarification(intent, missing)
                return self._answer(ask, "CLARIFICATION", classification, guard.verdict.value, "AWAITING_CLARIFICATION", session_id, obligations=obligations)
            try:
                if intent == Intent.FD_CALCULATION:
                    result = calculate_fd(amount, rate, tenure, entities.compounding_frequency)
                    label, source = "FD", "LOCAL_CALCULATOR"
                elif intent == Intent.RD_CALCULATION:
                    result = calculate_rd(amount, rate, tenure, entities.compounding_frequency)
                    label, source = "RD", "LOCAL_CALCULATOR"
                else:
                    result = calculate_emi(amount, rate, tenure)
                    label, source = "EMI", "LOCAL_CALCULATOR"
            except ValueError:
                return self._answer("Those values are outside the supported calculator range. Please check the amount, rate, and tenure.", "CLARIFICATION", classification, guard.verdict.value, "AWAITING_CORRECTION", session_id, obligations=obligations)
            self.sessions.clear(session_id)
            response = self._calculation_text(label, result)
            provenance="User-supplied hypothetical rate; not a bank quote."
            disclosures=result.assumptions
            if product:
                response += f" Product: {product.name}. Rate provenance: {product.provenance}; source: {product.source}; effective {product.effective_date}, reviewed through {product.review_date}. Synthetic demonstration rate; not an actual bank quote."
                provenance=f"{product.provenance}; {product.source}; review date {product.review_date}."
                disclosures=(*result.assumptions,"Synthetic demonstration rate; not an actual bank quote.")
            return self._answer(response, source, classification, guard.verdict.value, "NONE", session_id, obligations=obligations, rate_provenance=provenance, required_disclosures=disclosures)

        rate_product = (
            "FD" if re.search(r"\b(?:fd|fixed deposit)\b", sanitized, re.I)
            else "RD" if re.search(r"\b(?:rd|recurring deposit)\b", sanitized, re.I)
            else None
        )
        if intent == Intent.RATE_INQUIRY and rate_product:
            if re.search(r"\bcurrent\b", sanitized, re.I):
                answer = (
                    f"We do not have a verified current rate from any bank for {rate_product} products. "
                    "The local catalogue may contain fictional synthetic demonstration rates, "
                    "but those are not verified bank rates and must not be mistaken for actual rates."
                )
                return self._answer(answer, "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id)
            try:
                with SessionLocal() as db:
                    rows=list(db.scalars(select(Product).where(Product.kind==rate_product,Product.effective_date<=date.today().isoformat(),Product.review_date>=date.today().isoformat())))
                if rows:
                    rates=sorted({p.annual_rate for p in rows})
                    rate_text = ", ".join(f"{rate}% p.a." for rate in rates)
                    answer = (
                        f"We do not have a verified current rate from any bank for {rate_product} products. "
                        f"The local catalogue contains fictional synthetic demonstration {rate_product} rates of {rate_text}; "
                        "these are not actual bank rates."
                    )
                    return self._answer(
                        answer, "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id,
                        rate_provenance=f"DEMO_SYNTHETIC; FinSentry fictional demonstration {rate_product} catalogue.",
                        required_disclosures=("not actual bank rates.",),
                    )
            except Exception:
                pass
            answer = (
                f"We do not have a verified current rate from any bank for {rate_product} products. "
                f"The local catalogue may contain a fictional synthetic demonstration rate, but no current {rate_product} rate is available there. "
                "Any catalogue rate is fictional and must not be mistaken for an actual bank rate."
            )
            return self._answer(answer, "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id)
        match = self.knowledge.lookup(sanitized, intent="rate_inquiry" if intent == Intent.RATE_INQUIRY else None)
        if match and match.confidence >= .65:
            return self._answer(match.entry.answer, "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id, obligations=obligations, entry=match.entry)

        if intent in {Intent.RATE_INQUIRY, Intent.CHARGES_INQUIRY}:
            return self._answer(
                "I do not have a current verified rate or fee for that institution and product. Please consult its current official terms; no rate or charge has been assumed.",
                "CLARIFICATION", classification, guard.verdict.value, "NEEDS_VERIFIED_PRODUCT_DATA", session_id,
            )

        if intent == Intent.CONVERSATIONAL:
            return self._answer("Hello. I can explain banking concepts or calculate an FD, RD, or EMI estimate using assumptions you provide.", "LOCAL_KNOWLEDGE", classification, guard.verdict.value, "NONE", session_id)
        if intent == Intent.COMPLEX_CONCEPT and guard.external_llm_allowed:
            with self.counters._lock: self.counters._values["llm_fallback_eligible"] += 1
            # Outbound data is re-screened; the adapter receives only this one
            # sanitized request, never history, identity, or tool results.
            outbound = evaluate(GuardrailRequest(text=sanitized, direction=GuardrailDirection.INPUT))
            if outbound.processing_allowed and outbound.external_llm_allowed and self.llm_adapter.available():
                try:
                    if self.llm_adapter.external:
                        with self.counters._lock: self.counters._values["actual_llm_api_calls"] += 1
                    result = self.llm_adapter.complete(outbound.sanitized_input or outbound.sanitized_text)
                    checked = enforce_output(OutputEnforcementRequest(response_text=result.text, source="llm"))
                    if checked.verdict == Verdict.BLOCK:
                        with self.counters._lock: self.counters._values["output_blocked_provider_responses"]+=1
                        return self._answer(SAFE_FALLBACK, "SAFE_REFUSAL", classification, guard.verdict.value, "OUTPUT_BLOCKED", session_id)
                    if result.external:
                        with self.counters._lock:
                            self.counters._values["provider_successes"] += 1
                    return self._answer(result.text, "LLM_RESPONSE", classification, guard.verdict.value, "LLM_COMPLETED", session_id, actual_llm_calls=1 if result.external else 0)
                except Exception:
                    with self.counters._lock: self.counters._values["provider_failures"] += 1
            if not self.llm_adapter.available():
                return self._answer("This question may need a broader explanation, but no answer provider is enabled. No external LLM call was made.", "LLM_FALLBACK_ELIGIBLE", classification, guard.verdict.value, "PROVIDER_DISABLED", session_id)
            return self._answer("I cannot reach an enabled answer provider right now. Local banking information and calculators remain available.", "UNRESOLVED", classification, guard.verdict.value, "PROVIDER_UNAVAILABLE", session_id)
        return self._answer("I could not match that request to verified local information. Could you clarify the banking topic or calculator inputs?", "UNRESOLVED", classification, guard.verdict.value, "UNRESOLVED", session_id)

    def _answer(
        self,
        text: str,
        route: str,
        classification: IntentClassification,
        guardrail_verdict: str,
        workflow_status: str,
        session_id: str,
        obligations: set[str] | None = None,
        entry=None,
        source_title: str | None = None,
        rate_provenance: str | None = None,
        required_disclosures: tuple[str, ...] = (),
        actual_llm_calls: int = 0,
    ) -> ChatResponse:
        source = "fallback" if route in {"SAFE_REFUSAL", "AUTH_REQUIRED", "ESCALATION_REQUIRED", "CLARIFICATION", "UNRESOLVED", "LLM_FALLBACK_ELIGIBLE"} else "llm" if route == "LLM_RESPONSE" else "tool" if route == "AUTHORIZED_TOOL" else "calculator" if route == "LOCAL_CALCULATOR" else "knowledge"
        checked = enforce_output(OutputEnforcementRequest(
            response_text=text, source=source, required_disclosures=required_disclosures,
        ))
        response = checked.customer_response or SAFE_FALLBACK
        if checked.verdict == Verdict.BLOCK:
            # A single policy-checked fallback; no recursive response evaluation.
            fallback = enforce_output(OutputEnforcementRequest(response_text=SAFE_FALLBACK, source="fallback"))
            response = fallback.customer_response or "I cannot provide a safe response right now."
            route = "SAFE_REFUSAL"
            workflow_status = "OUTPUT_BLOCKED"
            entry = None
            source_title = None
            rate_provenance = None
        self.counters.record(route)
        return ChatResponse(
            response=response,
            routing_source=route,
            intent=classification.intent.value,
            confidence=classification.confidence,
            guardrail_verdict=guardrail_verdict,
            workflow_status=workflow_status,
            obligations=tuple(sorted(obligations or ())),
            knowledge_id=entry.id if entry else classification.knowledge_id,
            source_title=entry.source_title if entry else source_title,
            source_url=entry.source_url if entry else None,
            rate_provenance=rate_provenance,
            actual_llm_calls=actual_llm_calls,
            session_id=session_id,
        )

    @staticmethod
    def _clarification(intent: Intent, missing: list[str]) -> str:
        labels = [MISSING_LABELS[key] for key in missing]
        product = {Intent.FD_CALCULATION: "FD", Intent.RD_CALCULATION: "RD", Intent.EMI_CALCULATION: "EMI"}[intent]
        if len(labels) == 1:
            need = labels[0]
        else:
            need = ", ".join(labels[:-1]) + " and " + labels[-1]
        return f"To estimate the {product}, please provide {need}. No current bank rate is assumed."

    @staticmethod
    def _calculation_text(label: str, result: CalculationResult) -> str:
        lines = [
            f"Illustrative {label} estimate: principal/deposit INR {result.principal:,.2f}; annual rate {result.annual_rate_percent}% for {result.tenure_months} months.",
        ]
        if result.monthly_emi is not None:
            lines.append(f"Estimated monthly EMI: INR {result.monthly_emi:,.2f}; total repayment: INR {result.total_repayment:,.2f}; estimated interest: INR {result.interest_earned:,.2f}.")
        else:
            lines.append(f"Estimated maturity: INR {result.maturity_amount:,.2f}; estimated interest: INR {result.interest_earned:,.2f}.")
        lines.extend(result.assumptions)
        return " ".join(lines)
