"""Deterministic allowlisted tools. Authorization is checked before dispatch."""
from dataclasses import dataclass
from typing import Callable, Type
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, or_
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from finsentry.database import SessionLocal, Account, Transaction, Transfer, Grievance, GrievanceHistory

class StrictInput(BaseModel): model_config=ConfigDict(extra="forbid")
class AccountInput(StrictInput): account_id: str | None = Field(default=None,max_length=36)
class PrepareInput(StrictInput): source_account_id:str; destination_account_id:str; amount_minor:int=Field(gt=0,le=10_000_000)
class ConfirmInput(StrictInput): transfer_id:str; confirmation:bool; idempotency_key:str=Field(min_length=16,max_length=80)
class DisputeInput(StrictInput): account_id:str; category:str=Field(pattern="^(SERVICE|TRANSACTION|FRAUD|OTHER)$"); description:str=Field(min_length=10,max_length=1000)
class GrievanceInput(StrictInput): grievance_id:str
class AccountRecord(BaseModel): account_id:str; balance_minor:int; currency:str
class AccountData(BaseModel): accounts:list[AccountRecord]
class TransactionRecord(BaseModel): amount_minor:int; type:str; reference:str
class TransactionData(BaseModel): transactions:list[TransactionRecord]
class TransferData(BaseModel): transfer_id:str; status:str; amount_minor:int; simulated:bool=False
class GrievanceData(BaseModel): reference:str; status:str; category:str|None=None; escalated:bool
class ToolResult(BaseModel): model_config=ConfigDict(extra="forbid"); data:AccountData|TransactionData|TransferData|GrievanceData

@dataclass(frozen=True)
class AuthorizationDecision:
    allowed:bool
    reason_code:str

@dataclass(frozen=True)
class ToolSpec:
    name:str; input_model:Type[BaseModel]; output_model:Type[BaseModel]; role:str
    authenticated:bool; ownership:bool; confirmation:bool; mutates:bool; handler:Callable

    def authorize(self,identity):
        if self.authenticated and identity is None: return AuthorizationDecision(False,"AUTH_REQUIRED")
        if identity is None or identity[1]!=self.role: return AuthorizationDecision(False,"ROLE_DENIED")
        return AuthorizationDecision(True,"AUTHORIZED")

def _account(owner, args):
    q=select(Account).where(Account.user_id==owner,Account.active.is_(True))
    if args.account_id: q=q.where(or_(Account.id==args.account_id,Account.public_ref==args.account_id))
    with SessionLocal() as db:
        rows=list(db.scalars(q))
        if args.account_id and not rows: raise PermissionError("ACCOUNT_NOT_FOUND")
        return {"accounts":[{"account_id":x.public_ref,"balance_minor":x.balance_minor,"currency":x.currency} for x in rows]}

def _balance(owner,args):
    result=_account(owner,args)
    if not result["accounts"]: raise PermissionError("ACCOUNT_NOT_FOUND")
    return {"accounts":result["accounts"]}

def _transactions(owner,args):
    with SessionLocal() as db:
        q=select(Transaction).join(Account,Transaction.account_id==Account.id).where(Account.user_id==owner,Account.active.is_(True))
        if args.account_id: q=q.where(or_(Account.id==args.account_id,Account.public_ref==args.account_id))
        rows=db.scalars(q.order_by(Transaction.id.desc()).limit(20))
        return {"transactions":[{"amount_minor":x.amount_minor,"type":x.kind,"reference":x.reference} for x in rows]}

def _prepare(owner,args):
    from finsentry.config import get_settings
    if args.amount_minor>get_settings().transfer_max_amount_minor: raise ValueError("TRANSFER_LIMIT_EXCEEDED")
    with SessionLocal() as db:
        src=db.scalar(select(Account).where(or_(Account.id==args.source_account_id,Account.public_ref==args.source_account_id),Account.user_id==owner,Account.active.is_(True)))
        dst=db.scalar(select(Account).where(or_(Account.id==args.destination_account_id,Account.public_ref==args.destination_account_id),Account.active.is_(True)))
        if not src or not dst or src.id==dst.id: raise PermissionError("TRANSFER_NOT_AUTHORIZED")
        if src.balance_minor<args.amount_minor: raise ValueError("INSUFFICIENT_FUNDS")
        row=Transfer(id=str(uuid4()),user_id=owner,source_id=src.id,destination_id=dst.id,amount_minor=args.amount_minor,expires_at=datetime.now(timezone.utc)+timedelta(minutes=10))
        db.add(row); db.commit(); return {"transfer_id":row.id,"status":"PENDING","amount_minor":row.amount_minor,"simulated":True}

def _confirm(owner,args):
    if args.confirmation is not True: raise ValueError("EXPLICIT_CONFIRMATION_REQUIRED")
    from finsentry.banking.service import confirm_transfer, TransferFailure
    with SessionLocal() as db:
        row=confirm_transfer(db,owner,args.transfer_id,args.idempotency_key)
        return {"transfer_id":row.id,"status":"SIMULATED_TRANSFER_COMPLETE","amount_minor":row.amount_minor,"simulated":True}

def _register(owner,args):
    if re_sensitive(args.description): raise ValueError("SANITIZATION_REQUIRED")
    with SessionLocal() as db:
        account=db.scalar(select(Account).where(or_(Account.id==args.account_id,Account.public_ref==args.account_id),Account.user_id==owner))
        if not account: raise PermissionError("ACCOUNT_NOT_FOUND")
        fraud=args.category=="FRAUD"; status="ESCALATED" if fraud else "SUBMITTED"
        row=Grievance(id="GR-"+str(uuid4()).upper(),user_id=owner,account_id=account.id,category=args.category,description=args.description,status=status,escalated=fraud)
        db.add(row); db.flush(); db.add(GrievanceHistory(grievance_id=row.id,status=status)); db.commit()
        return {"reference":row.id,"status":status,"escalated":fraud}

def re_sensitive(text):
    import re
    return bool(re.search(r"(?i)\b(?:\d[ -]?){12,19}\b|\b\d{12}\b|\b(?:otp|pin|cvv|cvc)\s*[:#-]?\s*\d{3,8}\b",text))

def _grievance(owner,args):
    with SessionLocal() as db:
        row=db.scalar(select(Grievance).where(Grievance.id==args.grievance_id,Grievance.user_id==owner))
        if not row: raise PermissionError("GRIEVANCE_NOT_FOUND")
        return {"reference":row.id,"status":row.status,"category":row.category,"escalated":row.escalated}

TOOLS={
"GET_ACCOUNT_SUMMARY":ToolSpec("GET_ACCOUNT_SUMMARY",AccountInput,ToolResult,"CUSTOMER",True,True,False,False,_account),
"GET_ACCOUNT_BALANCE":ToolSpec("GET_ACCOUNT_BALANCE",AccountInput,ToolResult,"CUSTOMER",True,True,False,False,_balance),
"GET_RECENT_TRANSACTIONS":ToolSpec("GET_RECENT_TRANSACTIONS",AccountInput,ToolResult,"CUSTOMER",True,True,False,False,_transactions),
"PREPARE_TRANSFER":ToolSpec("PREPARE_TRANSFER",PrepareInput,ToolResult,"CUSTOMER",True,True,False,True,_prepare),
"CONFIRM_TRANSFER":ToolSpec("CONFIRM_TRANSFER",ConfirmInput,ToolResult,"CUSTOMER",True,True,True,True,_confirm),
"REGISTER_DISPUTE":ToolSpec("REGISTER_DISPUTE",DisputeInput,ToolResult,"CUSTOMER",True,True,False,True,_register),
"GET_GRIEVANCE_STATUS":ToolSpec("GET_GRIEVANCE_STATUS",GrievanceInput,ToolResult,"CUSTOMER",True,True,False,False,_grievance),
}

def invoke(name:str, arguments:dict, identity:tuple[int,str]|None):
    spec=TOOLS.get(name)
    if spec is None: raise PermissionError("TOOL_NOT_ALLOWED")
    decision=spec.authorize(identity)
    if not decision.allowed: raise PermissionError(decision.reason_code)
    parsed=spec.input_model.model_validate(arguments)
    data=spec.handler(identity[0],parsed)
    return spec.output_model.model_validate({"data":data})
