"""Atomic simulated transfer operation shared by API and concurrency tests."""
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from finsentry.database import Account, IdempotencyRecord, Transaction, Transfer
from finsentry.config import get_settings

class TransferFailure(Exception):
    def __init__(self, code: str): self.code=code; super().__init__(code)

def confirm_transfer(db: Session, owner_id: int, transfer_id: str, idempotency_key: str, *, after_debit=None):
    """Caller owns Session; this function commits all effects together or rolls back."""
    try:
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
        row=db.get(Transfer,transfer_id)
        if not row or row.user_id != owner_id: raise TransferFailure("TRANSFER_NOT_FOUND")
        digest=sha256(f"{owner_id}|{row.id}|{row.source_id}|{row.destination_id}|{row.amount_minor}".encode()).hexdigest()
        prior=db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.key==idempotency_key))
        if prior:
            if prior.user_id!=owner_id or prior.request_hash!=digest or prior.transfer_id!=row.id: raise TransferFailure("IDEMPOTENCY_CONFLICT")
            raise TransferFailure("TRANSFER_ALREADY_USED")
        if row.status != "PENDING": raise TransferFailure("TRANSFER_ALREADY_USED")
        expiration=row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
        if expiration <= datetime.now(timezone.utc): raise TransferFailure("TRANSFER_EXPIRED")
        src=db.scalar(select(Account).where(Account.id==row.source_id,Account.user_id==owner_id,Account.active.is_(True)))
        dst=db.scalar(select(Account).where(Account.id==row.destination_id,Account.active.is_(True)))
        if not src or not dst or src.id==dst.id: raise TransferFailure("TRANSFER_REVALIDATION_FAILED")
        if row.amount_minor<=0 or row.amount_minor>get_settings().transfer_max_amount_minor or src.balance_minor<row.amount_minor: raise TransferFailure("TRANSFER_REVALIDATION_FAILED")
        # Conditional debit is the final non-negative balance guard. BEGIN IMMEDIATE
        # serializes SQLite writers before reading or mutating transfer state.
        changed=db.execute(Account.__table__.update().where(Account.id==src.id,Account.user_id==owner_id,Account.balance_minor>=row.amount_minor).values(balance_minor=Account.balance_minor-row.amount_minor))
        if changed.rowcount!=1: raise TransferFailure("TRANSFER_REVALIDATION_FAILED")
        if after_debit: after_debit()
        db.execute(Account.__table__.update().where(Account.id==dst.id).values(balance_minor=Account.balance_minor+row.amount_minor))
        row.status="CONFIRMED"; row.idempotency_key=idempotency_key
        db.add(IdempotencyRecord(user_id=owner_id,key=idempotency_key,request_hash=digest,transfer_id=row.id))
        db.add_all([Transaction(account_id=src.id,amount_minor=-row.amount_minor,kind="SIMULATED_TRANSFER",reference=str(uuid4())),Transaction(account_id=dst.id,amount_minor=row.amount_minor,kind="SIMULATED_TRANSFER",reference=str(uuid4()))])
        db.commit(); return row
    except TransferFailure:
        db.rollback(); raise
    except Exception:
        db.rollback(); raise
