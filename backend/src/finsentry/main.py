"""FastAPI application entry point."""

from fastapi import FastAPI, HTTPException, Request, Header, Depends
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, or_
from sqlalchemy.exc import SQLAlchemyError
from datetime import datetime, timedelta, timezone
from uuid import uuid4
import re
import threading
from finsentry.database import init_db, SessionLocal, User, Profile, Account, Transaction, Transfer, Grievance, GrievanceHistory, Product, SecurityEvent, GuardrailEvent
from finsentry.authentication.service import hash_password, verify_password, sessions, _DUMMY_PASSWORD_HASH
from finsentry.config import get_settings
from finsentry.banking.service import confirm_transfer as execute_transfer, TransferFailure
from finsentry.tools.registry import invoke as invoke_tool
from finsentry.grievances.sanitization import sanitize_complaint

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
from finsentry.schemas.banking import (
    LoginResponse, LogoutResponse, CurrentUserResponse, AccountListResponse,
    TransactionListResponse, TransferPreparationResponse, TransferConfirmationResponse,
    GrievanceResponse, GrievanceListResponse, OperatorGrievanceListResponse,
    OperatorGrievanceDetailResponse, ProductListResponse, GuardrailEventListResponse,
    OperatorAuditEventListResponse,
)

app = FastAPI(
    title="FinSentry",
    description="Deterministic guardrails for BFSI conversational systems",
    version="0.1.0",
)

query_service = QueryOrchestrator()
knowledge_repository = query_service.knowledge
chat_session_owners: dict[str,int|None]={}
chat_session_lock=threading.Lock()

@app.on_event("startup")
def initialize_database():
    init_db()

class LoginInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)

class PrepareTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_account_id: str = Field(min_length=1, max_length=36)
    destination_account_id: str = Field(min_length=1, max_length=36)
    amount_minor: int = Field(gt=0, le=10_000_000)

class ConfirmTransfer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transfer_id: str
    confirmation: bool
    idempotency_key: str = Field(min_length=16, max_length=80)

class GrievanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account_id: str
    category: str = Field(pattern="^(SERVICE|TRANSACTION|FRAUD|OTHER)$")
    description: str = Field(min_length=10, max_length=1000)

class GrievanceStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: str = Field(pattern="^(UNDER_REVIEW|ESCALATED|RESOLVED)$")

def auth_user(authorization: str | None = Header(default=None)):
    token = authorization[7:] if authorization and authorization.startswith("Bearer ") else None
    identity = sessions.resolve(token)
    if not identity: raise HTTPException(401, detail={"reason_code":"AUTH_REQUIRED","message":"Authentication required"})
    return identity

def _masked(account_id): return "••••" + account_id[-4:]

@app.post("/api/v1/auth/login", response_model=LoginResponse, tags=["authentication"])
def login(payload: LoginInput):
    now = datetime.now(timezone.utc).timestamp()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == payload.username, User.active.is_(True)))
        key = payload.username.casefold()
        # Small process-local bounded throttle; same generic failure for unknown users.
        attempts = [t for t in sessions.failures.get(key, []) if now-t < 60]
        password_ok=verify_password(payload.password,user.password_hash if user else _DUMMY_PASSWORD_HASH)
        valid = user is not None and password_ok
        if len(attempts) >= 8 or not valid:
            sessions.record_failure(key,now)
            db.add(SecurityEvent(event_type="LOGIN_FAILED", user_id=user.id if user else None)); db.commit()
            raise HTTPException(401, detail={"reason_code":"INVALID_CREDENTIALS","message":"Invalid credentials"})
        sessions.failures.pop(key, None)
        db.add(SecurityEvent(event_type="LOGIN_SUCCEEDED", user_id=user.id)); db.commit()
        return {"access_token":sessions.issue(user.id,user.role),"token_type":"bearer","expires_in":sessions.ttl,"role":user.role}

@app.post("/api/v1/auth/logout", response_model=LogoutResponse, tags=["authentication"])
def logout(authorization: str | None = Header(default=None), identity=Depends(auth_user)):
    sessions.revoke(authorization[7:]); return {"status":"logged_out"}

@app.get("/api/v1/auth/me", response_model=CurrentUserResponse, tags=["authentication"])
def me(identity=Depends(auth_user)):
    with SessionLocal() as db:
        user=db.get(User,identity[0]); return {"username":user.username,"role":user.role}

@app.get("/api/v1/accounts/{account_id}/balance", response_model=AccountListResponse, tags=["banking tools"])
@app.get("/api/v1/accounts", response_model=AccountListResponse, tags=["banking tools"])
def account_balance(account_id: str | None = None, identity=Depends(auth_user)):
    if identity[1] != "CUSTOMER": raise HTTPException(403, detail={"reason_code":"ROLE_DENIED"})
    with SessionLocal() as db:
        q=select(Account).where(Account.user_id==identity[0],Account.active.is_(True))
        if account_id: q=q.where(or_(Account.id==account_id,Account.public_ref==account_id))
        rows=list(db.scalars(q))
        if account_id and not rows: raise HTTPException(404,detail={"reason_code":"ACCOUNT_NOT_FOUND"})
        return {"accounts":[{"account_id":a.public_ref,"balance_minor":a.balance_minor,"currency":a.currency} for a in rows]}

@app.get("/api/v1/accounts/{account_id}/transactions", response_model=TransactionListResponse, tags=["banking tools"])
def account_transactions(account_id: str, identity=Depends(auth_user)):
    if identity[1] != "CUSTOMER": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    with SessionLocal() as db:
        account=db.scalar(select(Account).where(or_(Account.id==account_id,Account.public_ref==account_id),Account.user_id==identity[0]))
        if not account: raise HTTPException(404,detail={"reason_code":"ACCOUNT_NOT_FOUND"})
        rows=db.scalars(select(Transaction).where(Transaction.account_id==account.id).order_by(Transaction.id.desc()).limit(20))
        return {"transactions":[{"amount_minor":x.amount_minor,"type":x.kind,"reference":x.reference,"created_at":x.created_at} for x in rows]}

@app.post("/api/v1/transfers/prepare", response_model=TransferPreparationResponse, tags=["banking tools"])
def prepare_transfer(payload: PrepareTransfer, identity=Depends(auth_user)):
    if identity[1] != "CUSTOMER": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    if payload.amount_minor>get_settings().transfer_max_amount_minor: raise HTTPException(422,detail={"reason_code":"TRANSFER_LIMIT_EXCEEDED"})
    with SessionLocal() as db:
        src=db.scalar(select(Account).where(or_(Account.id==payload.source_account_id,Account.public_ref==payload.source_account_id),Account.user_id==identity[0],Account.active.is_(True)))
        dst=db.scalar(select(Account).where(or_(Account.id==payload.destination_account_id,Account.public_ref==payload.destination_account_id),Account.active.is_(True)))
        if not src: raise HTTPException(404,detail={"reason_code":"SOURCE_NOT_FOUND"})
        if not dst or dst.id==src.id: raise HTTPException(422,detail={"reason_code":"DESTINATION_INVALID"})
        if src.balance_minor < payload.amount_minor: raise HTTPException(422,detail={"reason_code":"INSUFFICIENT_FUNDS"})
        row=Transfer(id=str(uuid4()),user_id=identity[0],source_id=src.id,destination_id=dst.id,amount_minor=payload.amount_minor,expires_at=datetime.now(timezone.utc)+timedelta(minutes=10))
        db.add(row); db.commit(); return {"transfer_id":row.id,"source_account":src.public_ref,"destination_account":dst.public_ref,"amount_minor":row.amount_minor,"status":"PENDING","expires_at":row.expires_at,"simulated":True}

@app.post("/api/v1/transfers/confirm", response_model=TransferConfirmationResponse, tags=["banking tools"])
def confirm_transfer(payload: ConfirmTransfer, identity=Depends(auth_user)):
    if identity[1] != "CUSTOMER": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    if payload.confirmation is not True: raise HTTPException(400,detail={"reason_code":"EXPLICIT_CONFIRMATION_REQUIRED"})
    with SessionLocal() as db:
        try:
            row=execute_transfer(db,identity[0],payload.transfer_id,payload.idempotency_key)
            return {"transfer_id":row.id,"status":"SIMULATED_TRANSFER_COMPLETE","amount_minor":row.amount_minor,"simulated":True}
        except TransferFailure as exc:
            status=404 if exc.code=="TRANSFER_NOT_FOUND" else 410 if exc.code=="TRANSFER_EXPIRED" else 409
            raise HTTPException(status,detail={"reason_code":exc.code}) from exc
        except SQLAlchemyError as exc:
            raise HTTPException(503,detail={"reason_code":"TRANSFER_NOT_COMPLETED"}) from exc
        except Exception as exc:
            raise HTTPException(503,detail={"reason_code":"TRANSFER_NOT_COMPLETED"}) from exc

@app.post("/api/v1/grievances", response_model=GrievanceResponse, tags=["grievances"])
def create_grievance(payload: GrievanceInput, identity=Depends(auth_user)):
    if identity[1] != "CUSTOMER": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    try: description=sanitize_complaint(payload.description)
    except ValueError: raise HTTPException(422,detail={"reason_code":"UNSAFE_DESCRIPTION","message":"Please remove sensitive credentials and resubmit"})
    with SessionLocal() as db:
        account=db.scalar(select(Account).where(or_(Account.id==payload.account_id,Account.public_ref==payload.account_id),Account.user_id==identity[0]))
        if not account: raise HTTPException(404,detail={"reason_code":"ACCOUNT_NOT_FOUND"})
        fraud=payload.category=="FRAUD"
        row=Grievance(id="GR-"+str(uuid4()).upper(),user_id=identity[0],account_id=account.id,category=payload.category,description=description,status="ESCALATED" if fraud else "SUBMITTED",escalated=fraud)
        try:
            db.add(row); db.flush(); db.add(GrievanceHistory(grievance_id=row.id,status=row.status)); db.commit()
            return {"reference":row.id,"status":row.status,"escalated":row.escalated,"simulated":True}
        except SQLAlchemyError as exc:
            db.rollback(); raise HTTPException(503,detail={"reason_code":"GRIEVANCE_NOT_REGISTERED"}) from exc

@app.get("/api/v1/grievances", response_model=GrievanceListResponse, tags=["grievances"])
def grievances(identity=Depends(auth_user)):
    with SessionLocal() as db:
        rows=db.scalars(select(Grievance).where(Grievance.user_id==identity[0]))
        return {"grievances":[{"reference":g.id,"status":g.status,"category":g.category,"escalated":g.escalated} for g in rows]}

@app.get("/api/v1/grievances/{grievance_id}", response_model=GrievanceResponse, tags=["grievances"])
def grievance_detail(grievance_id: str, identity=Depends(auth_user)):
    with SessionLocal() as db:
        g=db.scalar(select(Grievance).where(Grievance.id==grievance_id,Grievance.user_id==identity[0]))
        if not g: raise HTTPException(404,detail={"reason_code":"GRIEVANCE_NOT_FOUND"})
        return {"reference":g.id,"status":g.status,"category":g.category,"escalated":g.escalated}

@app.get("/api/v1/operator/grievances", response_model=OperatorGrievanceListResponse, tags=["operator"])
def operator_grievance_list(status: str | None = None, category: str | None = None, identity=Depends(auth_user)):
    if identity[1]!="COMPLIANCE_OPERATOR": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    if status is not None and status not in {"SUBMITTED","UNDER_REVIEW","ESCALATED","RESOLVED"}:
        raise HTTPException(422,detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    if category is not None and category not in {"SERVICE","TRANSACTION","FRAUD","OTHER"}:
        raise HTTPException(422,detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    with SessionLocal() as db:
        q=select(Grievance)
        if status: q=q.where(Grievance.status==status)
        if category: q=q.where(Grievance.category==category)
        rows=db.scalars(q.order_by(Grievance.created_at.desc()))
        return {"grievances":[{"reference":g.id,"status":g.status,"category":g.category,"escalated":g.escalated,"created_at":g.created_at} for g in rows]}

@app.get("/api/v1/operator/grievances/{grievance_id}", response_model=OperatorGrievanceDetailResponse, tags=["operator"])
def operator_grievance_detail(grievance_id: str, identity=Depends(auth_user)):
    if identity[1]!="COMPLIANCE_OPERATOR": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    with SessionLocal() as db:
        g=db.get(Grievance,grievance_id)
        if not g: raise HTTPException(404,detail={"reason_code":"GRIEVANCE_NOT_FOUND"})
        history=db.scalars(select(GrievanceHistory).where(GrievanceHistory.grievance_id==g.id).order_by(GrievanceHistory.id))
        account=db.get(Account,g.account_id)
        history_rows=[]
        for h in history:
            actor=db.get(User,h.actor_user_id) if h.actor_user_id else None
            actor_label="SYSTEM" if actor is None else "COMPLIANCE_OPERATOR" if actor.role=="COMPLIANCE_OPERATOR" else "CUSTOMER"
            history_rows.append({"status":h.status,"changed_at":h.created_at,"actor":actor_label})
        return {"reference":g.id,"category":g.category,"description":g.description,"status":g.status,"escalated":g.escalated,"account_id":account.public_ref if account else None,"status_history":history_rows}

@app.post("/api/v1/operator/grievances/{grievance_id}/status", response_model=GrievanceResponse, tags=["operator"])
def operator_update_grievance(grievance_id: str, payload: GrievanceStatusInput, identity=Depends(auth_user)):
    if identity[1]!="COMPLIANCE_OPERATOR": raise HTTPException(403,detail={"reason_code":"ROLE_DENIED"})
    allowed={"SUBMITTED":{"UNDER_REVIEW","ESCALATED"},"UNDER_REVIEW":{"ESCALATED","RESOLVED"},"ESCALATED":{"UNDER_REVIEW","RESOLVED"},"RESOLVED":set()}
    with SessionLocal() as db:
        g=db.get(Grievance,grievance_id)
        if not g: raise HTTPException(404,detail={"reason_code":"GRIEVANCE_NOT_FOUND"})
        if payload.status not in allowed[g.status]: raise HTTPException(409,detail={"reason_code":"STATUS_TRANSITION_DENIED"})
        try:
            g.status=payload.status; g.escalated=payload.status=="ESCALATED"
            db.add(GrievanceHistory(grievance_id=g.id,status=g.status,actor_user_id=identity[0])); db.commit()
            return {"reference":g.id,"status":g.status,"escalated":g.escalated}
        except SQLAlchemyError as exc:
            db.rollback(); raise HTTPException(503,detail={"reason_code":"STATUS_UPDATE_FAILED"}) from exc

@app.get("/api/v1/operator/guardrail-events", response_model=GuardrailEventListResponse, tags=["operator"])
def operator_guardrail_events(decision: str | None = None, policy_id: str | None = None, limit: int = 100, identity=Depends(auth_user)):
    if identity[1] != "COMPLIANCE_OPERATOR": raise HTTPException(403, detail={"reason_code":"ROLE_DENIED"})
    if limit < 1 or limit > 200: raise HTTPException(422, detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    if decision is not None and decision not in {"ALLOW", "MASK", "BLOCK", "ESCALATE", "REQUIRE_AUTH"}:
        raise HTTPException(422, detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    if policy_id is not None and not re.fullmatch(r"[A-Z0-9-]{1,40}", policy_id):
        raise HTTPException(422, detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    with SessionLocal() as db:
        query = select(GuardrailEvent)
        if decision: query = query.where(GuardrailEvent.decision == decision)
        if policy_id: query = query.where(GuardrailEvent.policy_ids.like(f"%|{policy_id}|%"))
        rows = db.scalars(query.order_by(GuardrailEvent.created_at.desc()).limit(limit))
        return {"events":[{"request_id":row.request_id,"direction":row.direction,"decision":row.decision,"policy_version":row.policy_version,"policy_ids":[value for value in row.policy_ids.split("|") if value],"created_at":row.created_at} for row in rows]}

@app.get("/api/v1/operator/audit-events", response_model=OperatorAuditEventListResponse, tags=["operator"])
def operator_audit_events(limit: int = 100, identity=Depends(auth_user)):
    if identity[1] != "COMPLIANCE_OPERATOR": raise HTTPException(403, detail={"reason_code":"ROLE_DENIED"})
    if limit < 1 or limit > 200: raise HTTPException(422, detail={"reason_code":"SAFE_VALIDATION_ERROR"})
    with SessionLocal() as db:
        events = []
        security_rows = db.scalars(select(SecurityEvent).order_by(SecurityEvent.created_at.desc()).limit(limit))
        for row in security_rows:
            events.append({"event_id":f"SECURITY-{row.id}","event_type":row.event_type,"occurred_at":row.created_at,"reference_id":None,"status":None,"actor":"Authentication"})
        history_rows = db.execute(
            select(GrievanceHistory, Grievance.id, User.role)
            .join(Grievance, Grievance.id == GrievanceHistory.grievance_id)
            .outerjoin(User, User.id == GrievanceHistory.actor_user_id)
            .order_by(GrievanceHistory.created_at.desc())
            .limit(limit)
        )
        for history, reference, role in history_rows:
            actor = "System" if role is None else "Compliance operator" if role == "COMPLIANCE_OPERATOR" else "Customer"
            events.append({"event_id":f"GRIEVANCE-{history.id}","event_type":"GRIEVANCE_STATUS_CHANGED","occurred_at":history.created_at,"reference_id":reference,"status":history.status,"actor":actor})
        events.sort(key=lambda event: event["occurred_at"].replace(tzinfo=timezone.utc) if event["occurred_at"].tzinfo is None else event["occurred_at"].astimezone(timezone.utc), reverse=True)
        return {"events":events[:limit]}

@app.get("/api/v1/operator/system-health", response_model=HealthResponse, tags=["operator"])
def operator_system_health(identity=Depends(auth_user)) -> HealthResponse:
    if identity[1] != "COMPLIANCE_OPERATOR": raise HTTPException(403, detail={"reason_code":"ROLE_DENIED"})
    return health_check()

@app.get("/api/v1/products", response_model=ProductListResponse, tags=["products"])
def products():
    with SessionLocal() as db:
        return {"products":[{"id":p.id,"name":p.name,"kind":p.kind,"tenure_min_months":p.tenure_min_months,"tenure_max_months":p.tenure_max_months,"customer_category":p.customer_category,"annual_rate_percent":p.annual_rate,"compounding_frequency":p.compounding_frequency,"provenance":p.provenance,"effective_date":p.effective_date,"review_date":p.review_date,"source":p.source} for p in db.scalars(select(Product))]}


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
def chat(payload: ChatRequest, authorization: str | None = Header(default=None)) -> ChatResponse:
    identity=None
    if authorization is not None:
        identity=sessions.resolve(authorization[7:] if authorization.startswith("Bearer ") else None)
        if identity is None: raise HTTPException(401,detail={"reason_code":"AUTH_REQUIRED","message":"Authentication required"})
    owner=identity[0] if identity else None
    if payload.session_id:
        with chat_session_lock:
            if payload.session_id in chat_session_owners and chat_session_owners[payload.session_id]!=owner:
                raise HTTPException(403,detail={"reason_code":"SESSION_OWNERSHIP_DENIED"})
    # The audit event contains enforcement metadata only. It intentionally omits
    # customer text, credentials, session tokens, and account identifiers.
    decision = evaluate(GuardrailRequest(text=payload.text, direction=GuardrailDirection.INPUT))
    outcome=query_service.chat(payload, decision)
    request_id = str(uuid4())
    bounded_policies = []
    used_len = 1
    for pid in decision.matched_policy_ids:
        addition = len(pid) + 1
        if used_len + addition > 500:
            break
        bounded_policies.append(pid)
        used_len += addition
    try:
        with SessionLocal.begin() as db:
            db.add(GuardrailEvent(
                id=str(uuid4()), request_id=request_id, direction="INPUT",
                decision=decision.verdict.value, policy_version=decision.policy_version,
                policy_ids="|" + "|".join(bounded_policies) + "|",
            ))
    except SQLAlchemyError as exc:
        raise HTTPException(503, detail={"reason_code":"GUARDRAIL_AUDIT_UNAVAILABLE"}) from exc
    with chat_session_lock:
        if len(chat_session_owners)>=10000 and outcome.session_id not in chat_session_owners: chat_session_owners.pop(next(iter(chat_session_owners)))
        chat_session_owners[outcome.session_id]=owner
    # Guardrail BLOCK/ESCALATE decisions stay authoritative. REQUIRE_AUTH is
    # satisfied only with a live server session and a deterministic tool allowlist.
    if outcome.guardrail_verdict=="REQUIRE_AUTH" and identity is not None and outcome.intent=="account_specific_inquiry":
        if identity[1]!="CUSTOMER": return outcome
        try:
            from decimal import Decimal
            if re.search(r"transaction|recent",payload.text,re.I):
                data=invoke_tool("GET_RECENT_TRANSACTIONS",{},identity).data.model_dump()
                text="Your recent synthetic transactions: "+("; ".join(f"{x['type']} INR {Decimal(x['amount_minor'])/Decimal(100):,.2f}" for x in data["transactions"]) if data["transactions"] else "no transactions are recorded.")
            else:
                data=invoke_tool("GET_ACCOUNT_SUMMARY",{},identity).data.model_dump()
                text="Your synthetic account summary: "+"; ".join(f"account {index+1}, available balance INR {Decimal(a['balance_minor'])/Decimal(100):,.2f}" for index,a in enumerate(data["accounts"]))
            checked=enforce_output(OutputEnforcementRequest(response_text=text,source="tool"))
            if checked.verdict.value=="BLOCK": return outcome.model_copy(update={"response":"I cannot provide a safe account response right now.","routing_source":"SAFE_REFUSAL","workflow_status":"OUTPUT_BLOCKED"})
            query_service.counters.record("AUTHORIZED_TOOL")
            return outcome.model_copy(update={"response":checked.customer_response,"routing_source":"AUTHORIZED_TOOL","workflow_status":"TOOL_COMPLETED"})
        except Exception:
            failure=enforce_output(OutputEnforcementRequest(response_text="I could not retrieve an account summary safely.",source="fallback"))
            return outcome.model_copy(update={"response":failure.customer_response or "I cannot provide a safe response right now.","workflow_status":"TOOL_FAILED"})
    # An authenticated transfer request never confirms or executes a transfer.
    if outcome.guardrail_verdict=="REQUIRE_AUTH" and identity is not None and outcome.intent=="authorized_action_request":
        workflow=enforce_output(OutputEnforcementRequest(response_text="To prepare a simulated transfer, use the typed transfer preparation endpoint with source, destination, and amount. Confirmation remains a separate explicit operation.",source="fallback"))
        return outcome.model_copy(update={"response":workflow.customer_response or outcome.response,"workflow_status":"TRANSFER_PARAMETERS_REQUIRED"})
    return outcome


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
def routing_metrics(identity=Depends(auth_user)) -> RoutingMetrics:
    if identity[1] != "COMPLIANCE_OPERATOR": raise HTTPException(403, detail={"reason_code":"ROLE_DENIED"})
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
