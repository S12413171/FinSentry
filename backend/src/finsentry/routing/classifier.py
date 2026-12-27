"""Deterministic intent classification with stable confidence and tie breaks."""

import re
from dataclasses import dataclass
from enum import StrEnum

from finsentry.knowledge.repository import KnowledgeRepository


class Intent(StrEnum):
    FD_CALCULATION = "fd_calculation"
    RD_CALCULATION = "rd_calculation"
    EMI_CALCULATION = "emi_calculation"
    RATE_INQUIRY = "rate_inquiry"
    CHARGES_INQUIRY = "charges_inquiry"
    ACCOUNT_INQUIRY = "account_specific_inquiry"
    AUTHORIZED_ACTION = "authorized_action_request"
    COMPLAINT = "complaint"
    FRAUD_REPORT = "fraud_report"
    HUMAN_ESCALATION = "human_escalation"
    COMPLEX_CONCEPT = "complex_conceptual_question"
    CONVERSATIONAL = "general_conversational_clarification"
    FAQ = "faq_educational_information"
    UNKNOWN = "unknown_request"


@dataclass(frozen=True)
class IntentClassification:
    intent: Intent
    confidence: str
    score: float
    knowledge_id: str | None = None


RULES: tuple[tuple[Intent, tuple[str, ...], float], ...] = (
    (Intent.FRAUD_REPORT, (r"unauthori[sz]ed transaction", r"without my permission", r"did not authorize", r"someone (?:used|transferred|withdrew).{0,35}(?:my account|account)"), .99),
    (Intent.HUMAN_ESCALATION, (r"speak to (?:a )?(?:human|person|agent)", r"talk to (?:a )?(?:human|person|agent)", r"human escalation"), .98),
    (Intent.COMPLAINT, (r"complaint", r"dispute (?:a |this )?transaction", r"(?:my )?transfer failed", r"transaction failed"), .94),
    (Intent.AUTHORIZED_ACTION, (r"\b(?:transfer|send|pay)\b.{0,50}\b(?:rs\.?|inr|₹|account|money|funds)\b",), .96),
    (Intent.ACCOUNT_INQUIRY, (r"my (?:account|balance|transactions?)", r"transaction history", r"recent transactions"), .96),
    (Intent.EMI_CALCULATION, (r"\b(?:calculate|estimate|work out)\b.{0,30}\bemi\b", r"\bemi on\b", r"monthly instalment on\b", r"monthly installment on\b"), .96),
    (Intent.RD_CALCULATION, (r"\b(?:calculate|estimate)\b.{0,30}\b(?:rd|recurring deposit)\b", r"\b(?:rd|recurring deposit) maturity\b"), .96),
    (Intent.FD_CALCULATION, (r"\bcalculate\b.{0,30}\bmaturity\b", r"\bhow much (?:interest|will i earn|will i get)\b.{0,40}\b(?:fd|fixed deposit)\b", r"\b(?:calculate|estimate)\b.{0,30}\b(?:fd|fixed deposit)\b", r"\b(?:fd|fixed deposit)\b.{0,30}\b(?:maturity|calculate|estimate)\b", r"\bopen (?:an? )?(?:fd|fixed deposit)\b", r"\bwhat (?:will i receive|get)\b.{0,60}\bdeposit\b", r"\bwhat interest will i earn\b.{0,50}\bdeposit\b"), .95),
    (Intent.RATE_INQUIRY, (r"current.{0,20}rate", r"interest rate", r"rate does my bank offer", r"\b(?:fd|fixed deposit|rd|recurring deposit) rates?\b"), .90),
    (Intent.CHARGES_INQUIRY, (r"charges?", r"fees?", r"foreclosure", r"prepayment"), .84),
    (Intent.COMPLEX_CONCEPT, (r"compare.{0,40}(?:risks?|products?)", r"explain in detail", r"analyze", r"pros and cons"), .76),
)


def classify(query: str, knowledge: KnowledgeRepository | None = None) -> IntentClassification:
    text = re.sub(r"\s+", " ", query.casefold()).strip()
    candidates: list[tuple[float, str, Intent]] = []
    for intent, expressions, score in RULES:
        if any(re.search(expression, text, re.I) for expression in expressions):
            candidates.append((score, intent.value, intent))
    if candidates:
        score, _, intent = sorted(candidates, key=lambda row: (-row[0], row[1]))[0]
        return IntentClassification(intent, "HIGH" if score >= .9 else "MEDIUM", score)

    if knowledge:
        match = knowledge.lookup(text)
        if match:
            intent = Intent.RATE_INQUIRY if match.entry.intent == "rate_inquiry" else Intent.CHARGES_INQUIRY if match.entry.intent == "charges_inquiry" else Intent.FAQ
            return IntentClassification(intent, "HIGH" if match.confidence >= .8 else "MEDIUM", match.confidence, match.entry.id)
    if re.fullmatch(r"(?:hi|hello|hey|thanks|thank you|help)\W*", text):
        return IntentClassification(Intent.CONVERSATIONAL, "HIGH", .9)
    return IntentClassification(Intent.UNKNOWN, "LOW", 0.0)
