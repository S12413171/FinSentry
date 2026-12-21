"""Decimal-based illustrative FD, RD, and EMI calculations and entity parsing."""

import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, localcontext

CENT = Decimal("0.01")
ZERO = Decimal("0")
ONE = Decimal("1")


def _decimal(value: Decimal | str | int) -> Decimal:
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("invalid numeric input") from exc
    if not result.is_finite():
        raise ValueError("numeric inputs must be finite")
    return result


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class CalculationResult:
    principal: Decimal
    annual_rate_percent: Decimal
    tenure_months: int
    compounding_frequency: int
    maturity_amount: Decimal
    interest_earned: Decimal
    total_contributions: Decimal | None = None
    total_repayment: Decimal | None = None
    monthly_emi: Decimal | None = None
    assumptions: tuple[str, ...] = ()


def calculate_fd(
    principal: Decimal | str | int,
    annual_rate_percent: Decimal | str | int,
    tenure_months: int,
    compounding_frequency: int = 4,
) -> CalculationResult:
    p, annual = _decimal(principal), _decimal(annual_rate_percent)
    if p <= ZERO or annual < ZERO or annual > Decimal("100"):
        raise ValueError("principal must be positive and annual rate must be between 0 and 100")
    if not 1 <= tenure_months <= 1200 or compounding_frequency not in {1, 2, 4, 12}:
        raise ValueError("unsupported tenure or compounding frequency")
    with localcontext() as ctx:
        ctx.prec = 32
        periods = Decimal(tenure_months * compounding_frequency) / Decimal(12)
        factor = ONE + annual / Decimal(100 * compounding_frequency)
        maturity = p * (factor ** periods)
    rounded = _money(maturity)
    return CalculationResult(
        principal=_money(p), annual_rate_percent=annual,
        tenure_months=tenure_months,
        compounding_frequency=compounding_frequency,
        maturity_amount=rounded, interest_earned=_money(rounded - p),
        assumptions=("Nominal annual rate compounded at the selected frequency.",
                     "Fractional periods use Decimal exponentiation; actual bank terms may differ.",
                     "Estimate only; not a contract quote or guaranteed outcome."),
    )


def calculate_rd(
    monthly_deposit: Decimal | str | int,
    annual_rate_percent: Decimal | str | int,
    tenure_months: int,
    compounding_frequency: int = 4,
) -> CalculationResult:
    deposit, annual = _decimal(monthly_deposit), _decimal(annual_rate_percent)
    if deposit <= ZERO or annual < ZERO or annual > Decimal("100"):
        raise ValueError("monthly deposit must be positive and annual rate must be between 0 and 100")
    if not 1 <= tenure_months <= 600 or compounding_frequency not in {1, 2, 4, 12}:
        raise ValueError("unsupported tenure or compounding frequency")
    with localcontext() as ctx:
        ctx.prec = 32
        # Convert nominal m-times-per-year rate to an equivalent monthly rate.
        monthly_rate = (ONE + annual / Decimal(100 * compounding_frequency)) ** (
            Decimal(compounding_frequency) / Decimal(12)
        ) - ONE
        if monthly_rate == ZERO:
            maturity = deposit * tenure_months
        else:
            maturity = deposit * (((ONE + monthly_rate) ** tenure_months - ONE) / monthly_rate)
    contributions = deposit * tenure_months
    rounded = _money(maturity)
    return CalculationResult(
        principal=_money(deposit), annual_rate_percent=annual,
        tenure_months=tenure_months,
        compounding_frequency=compounding_frequency,
        maturity_amount=rounded, interest_earned=_money(rounded - contributions),
        total_contributions=_money(contributions),
        assumptions=("Monthly instalments are made at each month end.",
                     "The nominal annual rate is converted to an equivalent monthly rate using the selected frequency.",
                     "Illustrative annuity model; actual RD schedules and bank terms may differ."),
    )


def calculate_emi(
    principal: Decimal | str | int,
    annual_rate_percent: Decimal | str | int,
    tenure_months: int,
) -> CalculationResult:
    p, annual = _decimal(principal), _decimal(annual_rate_percent)
    if p <= ZERO or annual < ZERO or annual > Decimal("100"):
        raise ValueError("principal must be positive and annual rate must be between 0 and 100")
    if not 1 <= tenure_months <= 600:
        raise ValueError("tenure must be between 1 and 600 months")
    with localcontext() as ctx:
        ctx.prec = 32
        monthly_rate = annual / Decimal(1200)
        if monthly_rate == ZERO:
            emi = p / Decimal(tenure_months)
        else:
            factor = (ONE + monthly_rate) ** tenure_months
            emi = p * monthly_rate * factor / (factor - ONE)
        total = emi * tenure_months
    return CalculationResult(
        principal=_money(p), annual_rate_percent=annual,
        tenure_months=tenure_months, compounding_frequency=12,
        maturity_amount=_money(total), interest_earned=_money(total - p),
        total_repayment=_money(total), monthly_emi=_money(emi),
        assumptions=("Standard fixed-rate monthly amortization formula.",
                     "Fees, rate resets, dates, and lender rounding can change the actual schedule."),
    )


@dataclass(frozen=True)
class ExtractedEntities:
    amount_inr: Decimal | None = None
    rate_percent: Decimal | None = None
    tenure_months: int | None = None
    compounding_frequency: int = 4


NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
AMOUNT_RE = re.compile(
    r"(?:(?:₹|\brs\.?|\binr)\s*)?\b(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|lac|lacs|crore|crores|cr)?\b",
    re.I,
)


def parse_financial_entities(text: str) -> ExtractedEntities:
    # Guardrail-masked values contain brackets/asterisks and never match as amounts.
    amount: Decimal | None = None
    for match in AMOUNT_RE.finditer(text):
        raw = match.group(1).replace(",", "")
        after = text[match.end():match.end() + 16]
        if re.match(r"\s*(?:%|percent\b|months?\b|mos?\b|years?\b|yrs?\b)", after, re.I):
            continue
        try:
            candidate = Decimal(raw)
        except InvalidOperation:
            continue
        scale = (match.group(2) or "").casefold()
        currency_marker = text[match.start():match.start(1)].strip()
        if scale in {"lakh", "lakhs", "lac", "lacs"}:
            candidate *= Decimal(100000)
        elif scale in {"crore", "crores", "cr"}:
            candidate *= Decimal(10000000)
        before = text[max(0, match.start() - 20):match.start()].casefold()
        explicit_amount_context = bool(scale or currency_marker or re.search(
            r"\b(?:amount|principal|deposit|loan|balance|of|for|on)\s*$", before
        ))
        if not explicit_amount_context:
            continue
        # Avoid treating a bare year/date/rate or long reference as a principal.
        if len(raw.replace(".", "")) > 10 and not scale and not currency_marker:
            continue
        amount = candidate
        break

    rate: Decimal | None = None
    rate_match = re.search(r"(?<![\w])([0-9]{1,2}(?:\.[0-9]{1,4})?)\s*(?:%|percent\b)", text, re.I)
    if rate_match:
        rate = Decimal(rate_match.group(1))

    tenure: int | None = None
    tenure_match = re.search(
        r"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s*[- ]?\s*(months?|mos?|years?|yrs?)\b",
        text, re.I,
    )
    if tenure_match:
        raw_tenure = tenure_match.group(1).casefold()
        number = NUMBER_WORDS.get(raw_tenure, int(raw_tenure) if raw_tenure.isdigit() else 0)
        unit = tenure_match.group(2).casefold()
        tenure = number * 12 if unit.startswith(("y", "yr")) else number

    frequency = 4
    if re.search(r"\bmonthly compounding\b", text, re.I):
        frequency = 12
    elif re.search(r"\bsemi[- ]?annual(?:ly)?\b", text, re.I):
        frequency = 2
    elif re.search(r"\bannual(?:ly)? compounding\b", text, re.I):
        frequency = 1
    elif re.search(r"\bquarterly\b", text, re.I):
        frequency = 4
    return ExtractedEntities(amount, rate, tenure, frequency)
