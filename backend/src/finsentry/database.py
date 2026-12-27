"""SQLite persistence and synthetic demonstration data."""
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Integer, ForeignKey, DateTime, Boolean, event, CheckConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from uuid import uuid4
from finsentry.config import get_settings

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    role: Mapped[str] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Profile(Base):
    __tablename__ = "profiles"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    display_name: Mapped[str] = mapped_column(String(80))

class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    public_ref: Mapped[str] = mapped_column(String(36), unique=True, default=lambda: str(uuid4()))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    balance_minor: Mapped[int] = mapped_column(Integer)
    __table_args__ = (CheckConstraint("balance_minor >= 0", name="ck_account_balance_nonnegative"),)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"), index=True)
    amount_minor: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))
    reference: Mapped[str] = mapped_column(String(40), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Transfer(Base):
    __tablename__ = "transfers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    source_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    destination_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    amount_minor: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    idempotency_key: Mapped[str | None] = mapped_column(String(80), unique=True)

class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    key: Mapped[str] = mapped_column(String(80), unique=True)
    request_hash: Mapped[str] = mapped_column(String(64))
    transfer_id: Mapped[str] = mapped_column(ForeignKey("transfers.id"))

class Grievance(Base):
    __tablename__ = "grievances"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_id: Mapped[str] = mapped_column(ForeignKey("accounts.id"))
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[str] = mapped_column(String(1000))
    status: Mapped[str] = mapped_column(String(20), default="SUBMITTED")
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class GrievanceHistory(Base):
    __tablename__ = "grievance_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    grievance_id: Mapped[str] = mapped_column(ForeignKey("grievances.id"))
    status: Mapped[str] = mapped_column(String(20))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    annual_rate: Mapped[str] = mapped_column(String(20))
    provenance: Mapped[str] = mapped_column(String(30))
    effective_date: Mapped[str] = mapped_column(String(10))
    review_date: Mapped[str] = mapped_column(String(10))
    tenure_min_months: Mapped[int] = mapped_column(Integer, default=1)
    tenure_max_months: Mapped[int] = mapped_column(Integer, default=60)
    customer_category: Mapped[str] = mapped_column(String(30), default="ALL")
    compounding_frequency: Mapped[int] = mapped_column(Integer, default=4)
    source: Mapped[str] = mapped_column(String(120), default="FinSentry synthetic demonstration data")

class SecurityEvent(Base):
    __tablename__ = "security_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(40))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

class GuardrailEvent(Base):
    """Metadata-only record of chat input enforcement; never stores request text."""
    __tablename__ = "guardrail_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    direction: Mapped[str] = mapped_column(String(12))
    decision: Mapped[str] = mapped_column(String(20), index=True)
    policy_version: Mapped[str] = mapped_column(String(100))
    policy_ids: Mapped[str] = mapped_column(String(500), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)

engine = create_engine(get_settings().database_url, connect_args={"check_same_thread": False} if get_settings().database_url.startswith("sqlite") else {})
if get_settings().database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _fk(dbapi_connection, _record):
        dbapi_connection.execute("PRAGMA foreign_keys=ON")
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)

def init_db():
    Base.metadata.create_all(engine)
    # Non-destructive additive upgrades for databases created by earlier Phase 4
    # checkpoints. SQLite create_all does not add columns to existing tables.
    if engine.dialect.name=="sqlite":
        additions={
            "products":{
                "tenure_min_months":"INTEGER NOT NULL DEFAULT 1",
                "tenure_max_months":"INTEGER NOT NULL DEFAULT 60",
                "customer_category":"VARCHAR(30) NOT NULL DEFAULT 'ALL'",
                "compounding_frequency":"INTEGER NOT NULL DEFAULT 4",
                "source":"VARCHAR(120) NOT NULL DEFAULT 'FinSentry synthetic demonstration data'",
            },
            "grievance_history":{"actor_user_id":"INTEGER REFERENCES users(id)"},
            "accounts":{"public_ref":"VARCHAR(36)"},
        }
        with engine.begin() as conn:
            for table,columns in additions.items():
                present={row[1] for row in conn.exec_driver_sql(f"PRAGMA table_info({table})")}
                for name,definition in columns.items():
                    if name not in present: conn.exec_driver_sql(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
            conn.exec_driver_sql("CREATE UNIQUE INDEX IF NOT EXISTS ux_accounts_public_ref ON accounts(public_ref)")
            missing=conn.exec_driver_sql("SELECT id FROM accounts WHERE public_ref IS NULL").fetchall()
            for (account_id,) in missing: conn.exec_driver_sql("UPDATE accounts SET public_ref=? WHERE id=?",(str(uuid4()),account_id))
