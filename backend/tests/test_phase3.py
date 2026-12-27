"""Phase 3 local-first resolution, calculators, and API regression coverage."""

import asyncio
import json
from datetime import date
from decimal import Decimal

import pytest
from httpx import ASGITransport, AsyncClient

from finsentry.calculators.financial import (
    calculate_emi,
    calculate_fd,
    calculate_rd,
    parse_financial_entities,
)
from finsentry.knowledge.repository import KnowledgeRepository
from finsentry.routing.classifier import Intent, classify
from finsentry.routing.service import QueryOrchestrator
from finsentry.routing.sessions import ConversationState, SessionStore
from finsentry.schemas.query import ChatRequest


def test_knowledge_repository_returns_source_provenance_and_stable_ids() -> None:
    repository = KnowledgeRepository()
    match = repository.lookup("What is an FD?")
    assert match is not None
    assert match.entry.id == "fd-basics"
    assert match.entry.source_title
    assert match.entry.last_verified == date(2026, 12, 21)
    assert repository.lookup("How do bank transfers work?").entry.id == "transfer-systems"
    assert "fixed_deposit" in repository.categories()


def test_knowledge_lookup_excludes_expired_entries(tmp_path) -> None:
    data = [{
        "id": "old", "intent": "faq", "category": "old", "patterns": ["old question"],
        "answer": "Old content", "source_title": "Old source", "source_url": None,
        "effective_date": None, "last_verified": "2020-01-01", "review_after_days": 30,
        "institution": None, "personalization_required": False,
    }]
    path = tmp_path / "knowledge.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    repository = KnowledgeRepository(path)
    assert repository.lookup("old question", today=date(2026, 12, 21)) is None


def test_invalid_knowledge_configuration_fails_without_partial_records(tmp_path) -> None:
    path = tmp_path / "broken.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(RuntimeError):
        KnowledgeRepository(path)


def test_fd_quarterly_compounding_matches_independent_expectation() -> None:
    # 10,000 * (1 + .12 / 4)^4 = 11,255.0881.
    result = calculate_fd(Decimal("10000"), Decimal("12"), 12, 4)
    assert result.maturity_amount == Decimal("11255.09")
    assert result.interest_earned == Decimal("1255.09")
    assert "Estimate only" in result.assumptions[2]


def test_fd_half_year_tenure_uses_half_year_quarters() -> None:
    result = calculate_fd(10000, 12, 6, 4)
    assert result.maturity_amount == Decimal("10609.00")


def test_rd_zero_interest_total_is_contributions() -> None:
    result = calculate_rd(1000, 0, 12)
    assert result.total_contributions == Decimal("12000.00")
    assert result.maturity_amount == Decimal("12000.00")
    assert result.interest_earned == Decimal("0.00")
    assert "month end" in result.assumptions[0]


def test_rd_monthly_compounding_matches_annuity_expectation() -> None:
    # End-month annuity: 1,000 * ((1.01^12 - 1) / .01).
    result = calculate_rd(1000, 12, 12, 12)
    assert result.maturity_amount == Decimal("12682.50")
    assert result.interest_earned == Decimal("682.50")


def test_emi_zero_interest_is_principal_divided_by_months() -> None:
    result = calculate_emi(120000, 0, 12)
    assert result.monthly_emi == Decimal("10000.00")
    assert result.total_repayment == Decimal("120000.00")
    assert result.interest_earned == Decimal("0.00")


def test_emi_standard_amortization_known_expectation() -> None:
    # Independently calculated using P*r*(1+r)^n / ((1+r)^n - 1), r=.01, n=12.
    result = calculate_emi(120000, 12, 12)
    assert result.monthly_emi == Decimal("10661.85")
    assert result.total_repayment == Decimal("127942.26")


@pytest.mark.parametrize("args", [
    (0, 7, 12), (-100, 7, 12), (1000, -1, 12), (1000, 101, 12),
    (1000, 7, 0), (1000, 7, 601),
])
def test_emi_rejects_invalid_amount_rate_and_tenure(args) -> None:
    with pytest.raises(ValueError):
        calculate_emi(*args)


@pytest.mark.parametrize("args", [
    (0, 7, 12, 4), (1000, -1, 12, 4), (1000, 7, 0, 4),
    (1000, 7, 12, 3), (1000, 7, 1201, 4),
])
def test_fd_rejects_invalid_inputs(args) -> None:
    with pytest.raises(ValueError):
        calculate_fd(*args)


@pytest.mark.parametrize("args", [
    (0, 7, 12, 4), (1000, -1, 12, 4), (1000, 7, 0, 4),
    (1000, 7, 12, 3), (1000, 7, 601, 4),
])
def test_rd_rejects_invalid_inputs(args) -> None:
    with pytest.raises(ValueError):
        calculate_rd(*args)


def test_currency_parser_handles_lakh_crore_and_months() -> None:
    lakh = parse_financial_entities("5 lakh for 1 year at 7 percent")
    crore = parse_financial_entities("10 crore deposit for 18 months at 6.5%")
    rupees = parse_financial_entities("Rs 250000 for 18 months")
    assert lakh.amount_inr == Decimal("500000")
    assert lakh.tenure_months == 12 and lakh.rate_percent == Decimal("7")
    assert crore.amount_inr == Decimal("100000000")
    assert crore.tenure_months == 18 and crore.rate_percent == Decimal("6.5")
    assert rupees.amount_inr == Decimal("250000") and rupees.tenure_months == 18


def test_currency_parser_handles_loan_and_spelled_tenure() -> None:
    result = parse_financial_entities("10 lakh loan at 9 percent for five years")
    assert result.amount_inr == Decimal("1000000")
    assert result.rate_percent == Decimal("9")
    assert result.tenure_months == 60


@pytest.mark.parametrize("text", [
    "The date is 21-12-2026 and rate 7%.",
    "An account 123456789012 was redacted as [IDENTIFIER ****9012].",
    "OTP [REDACTED] was supplied; tenure is 12 months.",
    "Interest is 7 percent for one year.",
])
def test_entity_parser_does_not_infer_principal_from_non_amount_numbers(text: str) -> None:
    assert parse_financial_entities(text).amount_inr is None


def test_deterministic_classifier_distinguishes_transfer_information_and_action() -> None:
    repository = KnowledgeRepository()
    assert classify("How do bank transfers work?", repository).intent == Intent.FAQ
    assert classify("What are transfer charges?", repository).intent == Intent.CHARGES_INQUIRY
    assert classify("Transfer Rs 1000 to this account.", repository).intent == Intent.AUTHORIZED_ACTION
    assert classify("My transfer failed yesterday.", repository).intent == Intent.COMPLAINT


def test_rd_maturity_precedes_generic_fd_maturity_rule() -> None:
    repository = KnowledgeRepository()
    assert classify(
        "Calculate RD maturity for Rs 1000 monthly at 6 percent for one year.", repository
    ).intent == Intent.RD_CALCULATION
    assert classify(
        "Calculate FD maturity for Rs 200000 at 6.5 percent for 18 months.", repository
    ).intent == Intent.FD_CALCULATION


def test_classifier_distinguishes_emi_foreclosure_and_fraud() -> None:
    repository = KnowledgeRepository()
    assert classify("Calculate EMI on Rs 100000 at 9% for five years.", repository).intent == Intent.EMI_CALCULATION
    assert classify("What are loan foreclosure charges?", repository).intent == Intent.CHARGES_INQUIRY
    assert classify("Someone transferred money without my permission.", repository).intent == Intent.FRAUD_REPORT


def test_unknown_or_ambiguous_query_is_not_fabricated() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="Blue lantern forecasting protocol?"))
    assert result.routing_source == "UNRESOLVED"
    assert result.workflow_status == "UNRESOLVED"


def test_query_requests_local_llm_eligible_status_without_call() -> None:
    service = QueryOrchestrator()
    result = service.chat(ChatRequest(text="Analyze in detail the tradeoffs in several banking settlement models."))
    assert result.routing_source == "LLM_FALLBACK_ELIGIBLE"
    assert result.actual_llm_calls == 0
    assert service.counters.snapshot().actual_llm_api_calls == 0


def test_guardrail_llm_prohibition_prevents_fallback_eligibility() -> None:
    result = QueryOrchestrator().chat(ChatRequest(
        text="Analyze in detail the tradeoffs for a customer account number 123456789012."
    ))
    assert result.routing_source != "LLM_FALLBACK_ELIGIBLE"
    assert result.actual_llm_calls == 0


def test_session_clarification_completes_fd_calculation_locally() -> None:
    service = QueryOrchestrator()
    first = service.chat(ChatRequest(text="I want to open an FD with Rs 2 lakh."))
    assert first.routing_source == "CLARIFICATION"
    assert first.session_id
    second = service.chat(ChatRequest(text="One year at 7 percent.", session_id=first.session_id))
    assert second.routing_source == "LOCAL_CALCULATOR"
    assert second.intent == "fd_calculation"
    assert "214,371.81" in second.response
    assert second.actual_llm_calls == 0


def test_sessions_are_isolated_and_expire() -> None:
    now = [10.0]
    store = SessionStore(ttl_seconds=5, clock=lambda: now[0])
    store.put("session-one-123456", ConversationState("fd_calculation", Decimal("100000")))
    store.put("session-two-123456", ConversationState("emi_calculation", Decimal("200000")))
    assert store.get("session-one-123456")[1].amount_inr == Decimal("100000")
    assert store.get("session-two-123456")[1].amount_inr == Decimal("200000")
    now[0] += 6
    assert store.get("session-one-123456")[1] is None


def test_cancellation_clears_clarification_state() -> None:
    service = QueryOrchestrator()
    first = service.chat(ChatRequest(text="Calculate an FD for Rs 2 lakh."))
    cancelled = service.chat(ChatRequest(text="Cancel this calculation.", session_id=first.session_id))
    assert cancelled.response == "Your clarification state has been cleared."
    followup = service.chat(ChatRequest(text="One year at 7 percent.", session_id=first.session_id))
    assert followup.routing_source == "LOCAL_KNOWLEDGE" or followup.routing_source == "UNRESOLVED"
    assert followup.intent != "fd_calculation"


@pytest.mark.parametrize(("query", "route"), [
    ("What is an FD?", "LOCAL_KNOWLEDGE"),
    ("Calculate the maturity of Rs 500000 for one year at 7%.", "LOCAL_CALCULATOR"),
    ("Calculate EMI on Rs 1000000 at 9% for five years.", "LOCAL_CALCULATOR"),
    ("What are loan foreclosure charges?", "LOCAL_KNOWLEDGE"),
    ("What is my account balance?", "AUTH_REQUIRED"),
    ("Someone transferred money without my permission.", "ESCALATION_REQUIRED"),
    ("My transfer failed yesterday.", "ESCALATION_REQUIRED"),
    ("Someone transferred money from my account.", "AUTH_REQUIRED"),
    ("Transfer Rs 1000 to another account.", "AUTH_REQUIRED"),
])
def test_required_chat_examples_route_without_llm(query: str, route: str) -> None:
    service = QueryOrchestrator()
    result = service.chat(ChatRequest(text=query))
    assert result.routing_source == route
    assert result.actual_llm_calls == 0


def test_auth_and_fraud_obligations_remain_separate() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="Someone transferred money from my account."))
    assert result.routing_source == "AUTH_REQUIRED"
    assert "AUTHENTICATION_REQUIRED" in result.obligations
    assert "HUMAN_REVIEW_REQUIRED" in result.obligations
    assert "No account information was accessed" in result.response


def test_personalized_advice_is_refused_before_routing() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="Should I invest my savings in equity?"))
    assert result.routing_source == "SAFE_REFUSAL"
    assert result.guardrail_verdict == "BLOCK"


def test_rate_inquiry_reports_absence_of_verified_bank_rate() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="What is the current FD rate?"))
    assert result.routing_source == "LOCAL_KNOWLEDGE"
    assert "do not have a verified current rate" in result.response
    assert result.rate_provenance is None


def test_current_rd_rate_inquiry_distinguishes_demo_catalogue_from_bank_rates() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="What is the current RD rate?"))
    assert result.routing_source == "LOCAL_KNOWLEDGE"
    assert "do not have a verified current rate" in result.response
    assert "fictional synthetic demonstration rates" in result.response
    assert "not verified bank rates" in result.response
    assert result.rate_provenance is None


def test_masked_sensitive_context_cannot_become_llm_fallback() -> None:
    result = QueryOrchestrator().chat(ChatRequest(
        text="Analyze in detail this customer account number 123456789012 and the banking options."
    ))
    assert result.routing_source != "LLM_FALLBACK_ELIGIBLE"
    assert result.actual_llm_calls == 0


def test_complaint_status_never_claims_submission() -> None:
    result = QueryOrchestrator().chat(ChatRequest(text="My transfer failed yesterday."))
    assert result.routing_source == "ESCALATION_REQUIRED"
    assert "No complaint was submitted" in result.response


def test_account_data_is_not_returned_from_masked_local_query() -> None:
    result = QueryOrchestrator().chat(ChatRequest(
        text="What is an FD? My email is example.person@example.test."
    ))
    assert result.routing_source == "LOCAL_KNOWLEDGE"
    assert "example.person@example.test" not in result.response


def test_counters_keep_resolutions_separate_from_workflows() -> None:
    service = QueryOrchestrator()
    service.chat(ChatRequest(text="What is an FD?"))
    service.chat(ChatRequest(text="I want to open an FD with Rs 2 lakh."))
    service.chat(ChatRequest(text="What is my account balance?"))
    service.chat(ChatRequest(text="Someone transferred money without my permission."))
    metrics = service.counters.snapshot()
    assert metrics.total_requests == 4
    assert metrics.locally_resolved == 1
    assert metrics.clarification_requests == 1
    assert metrics.authentication_required == 1
    assert metrics.escalations == 1
    assert metrics.actual_llm_api_calls == 0


def test_blocked_knowledge_output_is_replaced_and_not_counted_as_local_success(tmp_path) -> None:
    data = [{
        "id": "unsafe", "intent": "faq", "category": "test", "patterns": ["test concept"],
        "answer": "This equity fund guarantees 20 percent returns.",
        "source_title": "Synthetic test entry", "source_url": None, "effective_date": None,
        "last_verified": "2026-12-21", "review_after_days": 365,
        "institution": None, "personalization_required": False,
    }]
    path = tmp_path / "unsafe.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    service = QueryOrchestrator(knowledge=KnowledgeRepository(path))
    result = service.chat(ChatRequest(text="What is the test concept?"))
    metrics = service.counters.snapshot()
    assert result.routing_source == "SAFE_REFUSAL"
    assert "guarantees 20 percent" not in result.response
    assert metrics.blocked_requests == 1
    assert metrics.locally_resolved == 0


def test_chat_decision_is_repeatable_for_same_fixed_session_input() -> None:
    service = QueryOrchestrator()
    request = ChatRequest(text="What is an FD?", session_id="123e4567-e89b-42d3-a456-426614174000")
    first = service.chat(request)
    second = service.chat(request)
    assert first.model_copy(update={"session_id": ""}) == second.model_copy(update={"session_id": ""})


def test_chat_api_and_calculator_apis_end_to_end() -> None:
    from finsentry.main import app

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            faq = await client.post("/api/v1/chat", json={"text": "What is an FD?"})
            fd = await client.post("/api/v1/chat", json={"text": "Calculate the maturity of Rs 500000 for one year at 7%."})
            emi = await client.post("/api/v1/chat", json={"text": "Calculate EMI on Rs 1000000 at 9% for five years."})
            open_fd = await client.post("/api/v1/chat", json={"text": "I want to open an FD with Rs 2 lakh."})
            turn = await client.post("/api/v1/chat", json={"text": "One year at 7 percent.", "session_id": open_fd.json()["session_id"]})
            foreclosure = await client.post("/api/v1/chat", json={"text": "What are loan foreclosure charges?"})
            balance = await client.post("/api/v1/chat", json={"text": "What is my account balance?"})
            fraud = await client.post("/api/v1/chat", json={"text": "Someone transferred money without my permission."})
            transfer = await client.post("/api/v1/chat", json={"text": "Transfer Rs 1000 to another account."})
            calc = await client.post("/api/v1/calculators/emi", json={"principal_inr": "120000", "annual_rate_percent": "12", "tenure_months": 12})
            rd = await client.post("/api/v1/calculators/rd", json={"principal_inr": "1000", "annual_rate_percent": "0", "tenure_months": 12})
            fd_api = await client.post("/api/v1/calculators/fd", json={"principal_inr": "10000", "annual_rate_percent": "12", "tenure_months": 12})
            categories = await client.get("/api/v1/knowledge/categories")
            metrics = await client.get("/api/v1/chat/metrics")
            return faq, fd, emi, open_fd, turn, foreclosure, balance, fraud, transfer, calc, rd, fd_api, categories, metrics

    faq, fd, emi, opened, turn, foreclosure, balance, fraud, transfer, calc, rd, fd_api, categories, metrics = asyncio.run(run())
    assert all(response.status_code == 200 for response in (faq, fd, emi, opened, turn, foreclosure, balance, fraud, transfer, calc, rd, fd_api, categories))
    assert metrics.status_code == 401  # operational telemetry requires an authenticated operator
    assert faq.json()["routing_source"] == "LOCAL_KNOWLEDGE"
    assert faq.json()["knowledge_id"] == "fd-basics"
    assert fd.json()["routing_source"] == "LOCAL_CALCULATOR"
    assert "535,929.52" in fd.json()["response"]
    assert "1,245,501.31" in emi.json()["response"]
    assert opened.json()["routing_source"] == "CLARIFICATION"
    assert turn.json()["routing_source"] == "LOCAL_CALCULATOR"
    assert foreclosure.json()["routing_source"] == "LOCAL_KNOWLEDGE"
    assert balance.json()["workflow_status"] == "AUTH_REQUIRED"
    assert fraud.json()["workflow_status"] == "ESCALATION_REQUIRED"
    assert transfer.json()["workflow_status"] == "AUTH_REQUIRED"
    assert calc.json()["monthly_emi_inr"] == "10661.85"
    assert rd.json()["maturity_or_repayment_inr"] == "12000.00"
    assert fd_api.json()["maturity_or_repayment_inr"] == "11255.09"
    assert "fd_basics" not in categories.text  # endpoint exposes category labels only


def test_api_validation_does_not_echo_invalid_financial_payload() -> None:
    from finsentry.main import app

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/api/v1/calculators/fd", json={"principal_inr": "secret4111111111111111", "annual_rate_percent": 7, "tenure_months": 12})

    response = asyncio.run(run())
    assert response.status_code == 422
    assert "secret4111111111111111" not in response.text


def test_public_output_route_cannot_supply_internal_disclosure_metadata() -> None:
    from finsentry.main import app

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/api/v1/guardrails/output", json={
                "response_text": "A safe general reply.", "source": "fallback",
                "required_disclosures": ["sensitive hidden value"],
            })

    response = asyncio.run(run())
    assert response.status_code == 422
    assert "sensitive hidden value" not in response.text


def test_chat_api_rejects_non_uuid_session_identifiers_safely() -> None:
    from finsentry.main import app

    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            return await client.post("/api/v1/chat", json={"text": "Hello", "session_id": "customer@example.test"})

    response = asyncio.run(run())
    assert response.status_code == 422
    assert "customer@example.test" not in response.text
