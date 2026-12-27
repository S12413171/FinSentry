from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from sqlalchemy import create_engine, select, func, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import OperationalError
import pytest

from finsentry.database import Base, User, Account, Transfer, Transaction, IdempotencyRecord, Product
from finsentry.banking.service import confirm_transfer, TransferFailure

def isolated_db(path):
    engine=create_engine(f"sqlite:///{path}",connect_args={"check_same_thread":False,"timeout":10})
    @event.listens_for(engine,"connect")
    def fk(conn,_): conn.execute("PRAGMA foreign_keys=ON")
    Base.metadata.create_all(engine)
    return engine,sessionmaker(engine,expire_on_commit=False)

def transfer_fixture(factory, amount=10000, expiry=None):
    with factory.begin() as db:
        u=User(username="owner",password_hash="x",role="CUSTOMER"); other=User(username="other",password_hash="x",role="CUSTOMER"); db.add_all([u,other]); db.flush()
        a=Account(id="source-0001",user_id=u.id,balance_minor=100000); b=Account(id="dest-00002",user_id=other.id,balance_minor=50000); db.add_all([a,b]); db.flush()
        t=Transfer(id="transfer-0001",user_id=u.id,source_id=a.id,destination_id=b.id,amount_minor=amount,expires_at=expiry or datetime.now(timezone.utc)+timedelta(minutes=5)); db.add(t)
        return u.id,other.id

def balances(factory):
    with factory() as db: return db.get(Account,"source-0001").balance_minor,db.get(Account,"dest-00002").balance_minor,db.scalar(select(func.count(Transaction.id)))

def test_concurrent_confirmation_commits_exactly_once(tmp_path):
    _,factory=isolated_db(tmp_path/"concurrent.db"); owner,_=transfer_fixture(factory)
    def confirm(_):
        with factory() as db:
            try: confirm_transfer(db,owner,"transfer-0001","concurrent-key-0000001"); return "ok"
            except TransferFailure as exc: return exc.code
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(confirm,range(2)))
    assert results.count("ok")==1
    assert balances(factory)==(90000,60000,2)
    with factory() as db: assert db.scalar(select(func.count(IdempotencyRecord.id)))==1

def test_transfer_failure_after_debit_rolls_back_all_rows(tmp_path):
    _,factory=isolated_db(tmp_path/"rollback.db"); owner,_=transfer_fixture(factory)
    with factory() as db:
        with pytest.raises(RuntimeError):
            confirm_transfer(db,owner,"transfer-0001","rollback-key-0000001",after_debit=lambda:(_ for _ in ()).throw(RuntimeError("injected")))
    assert balances(factory)==(100000,50000,0)
    with factory() as db:
        assert db.scalar(select(Transfer).where(Transfer.id=="transfer-0001")).status=="PENDING"
        assert db.scalar(select(func.count(IdempotencyRecord.id)))==0

def test_transfer_rejects_wrong_owner_expiry_and_idempotency_reuse(tmp_path):
    _,factory=isolated_db(tmp_path/"authtransfer.db"); owner,other=transfer_fixture(factory)
    with factory() as db, pytest.raises(TransferFailure,match="TRANSFER_NOT_FOUND"):
        confirm_transfer(db,other,"transfer-0001","not-authorized-key-000001")
    with factory() as db, pytest.raises(TransferFailure,match="IDEMPOTENCY_CONFLICT"):
        t=Transfer(id="transfer-0002",user_id=owner,source_id="source-0001",destination_id="dest-00002",amount_minor=1,expires_at=datetime.now(timezone.utc)+timedelta(minutes=5)); db.add(t); db.commit()
        db.add(IdempotencyRecord(user_id=owner,key="reused-idempotency-key-001",request_hash=hashlib.sha256(b"other").hexdigest(),transfer_id=t.id)); db.commit()
        confirm_transfer(db,owner,t.id,"reused-idempotency-key-001")

def test_expired_and_insufficient_transfers_do_not_change_balances(tmp_path):
    _,factory=isolated_db(tmp_path/"limits.db"); owner,_=transfer_fixture(factory,amount=200000,expiry=datetime.now(timezone.utc)-timedelta(seconds=2))
    with factory() as db, pytest.raises(TransferFailure,match="TRANSFER_EXPIRED"):
        confirm_transfer(db,owner,"transfer-0001","expired-transfer-key-00001")
    assert balances(factory)==(100000,50000,0)

def test_insufficient_funds_and_repeat_confirmation_are_rejected(tmp_path):
    _,factory=isolated_db(tmp_path/"insufficient.db"); owner,_=transfer_fixture(factory,amount=200000)
    with factory() as db, pytest.raises(TransferFailure,match="TRANSFER_REVALIDATION_FAILED"):
        confirm_transfer(db,owner,"transfer-0001","insufficient-key-0000001")
    assert balances(factory)==(100000,50000,0)
    with factory.begin() as db:
        row=db.get(Transfer,"transfer-0001"); row.amount_minor=1000
    with factory() as db: confirm_transfer(db,owner,"transfer-0001","single-use-key-0000001")
    with factory() as db, pytest.raises(TransferFailure,match="TRANSFER_ALREADY_USED"):
        confirm_transfer(db,owner,"transfer-0001","single-use-key-0000001")
    assert balances(factory)==(99000,51000,2)

def test_product_backed_fd_query_uses_fresh_synthetic_rate_and_zero_llm(tmp_path,monkeypatch):
    engine,factory=isolated_db(tmp_path/"products.db")
    monkeypatch.setattr("finsentry.routing.service.SessionLocal",factory)
    with factory.begin() as db:
        db.add(Product(id="fd-demo",name="Demo FD",kind="FD",annual_rate="6.50",provenance="DEMO_SYNTHETIC",effective_date="2026-01-01",review_date="2027-01-01",tenure_min_months=1,tenure_max_months=60,customer_category="ALL",compounding_frequency=4,source="FinSentry demo dataset"))
        db.add(Product(id="rd-demo",name="Demo RD",kind="RD",annual_rate="6.25",provenance="DEMO_SYNTHETIC",effective_date="2026-01-01",review_date="2027-01-01",tenure_min_months=1,tenure_max_months=60,customer_category="ALL",compounding_frequency=4,source="FinSentry demo dataset"))
    from finsentry.routing.service import QueryOrchestrator
    from finsentry.llm_adapters.provider import FakeAdapter
    from finsentry.schemas.query import ChatRequest
    fake=FakeAdapter(); service=QueryOrchestrator(llm_adapter=fake)
    result=service.chat(ChatRequest(text="What will I receive if I deposit Rs 5 lakh for one year?"))
    assert result.routing_source=="LOCAL_CALCULATOR"
    assert "6.50%" in result.response and "DEMO_SYNTHETIC" in result.response
    assert "Estimated maturity" in result.response
    assert result.actual_llm_calls==0 and fake.calls==0
    rates=service.chat(ChatRequest(text="What are the FD rates?"))
    assert rates.routing_source=="LOCAL_KNOWLEDGE" and "6.50%" in rates.response and "DEMO_SYNTHETIC" in rates.rate_provenance
    assert "do not have a verified current rate" in rates.response
    assert "not actual bank rates" in rates.response
    rd_rates=service.chat(ChatRequest(text="What are the RD rates?"))
    assert rd_rates.routing_source=="LOCAL_KNOWLEDGE" and "6.25%" in rd_rates.response and "DEMO_SYNTHETIC" in rd_rates.rate_provenance
    assert "do not have a verified current rate" in rd_rates.response
    assert "not actual bank rates" in rd_rates.response
    longer=service.chat(ChatRequest(text="Calculate FD maturity for Rs 2 lakh over 18 months."))
    assert longer.routing_source=="LOCAL_CALCULATOR" and "18 months" in longer.response and "6.50%" in longer.response
    missing_tenure=service.chat(ChatRequest(text="What interest will I earn if I deposit Rs 3 lakh?"))
    assert missing_tenure.routing_source=="CLARIFICATION" and "tenure" in missing_tenure.response and "annual interest rate" not in missing_tenure.response
    assert fake.calls==0
    # ASGI path uses the same seeded temporary database and fake adapter.
    import asyncio
    from httpx import ASGITransport, AsyncClient
    from finsentry.main import app, query_service
    monkeypatch.setattr(query_service,"llm_adapter",fake)
    async def asgi_call():
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as client:
            return await client.post("/api/v1/chat",json={"text":"What will I receive if I deposit Rs 5 lakh for one year?"})
    api_result=asyncio.run(asgi_call())
    assert api_result.status_code==200 and api_result.json()["routing_source"]=="LOCAL_CALCULATOR"
    assert api_result.json()["actual_llm_calls"]==0 and fake.calls==0
    engine.dispose()

def test_expired_product_rate_is_not_used_or_sent_to_llm(tmp_path,monkeypatch):
    engine,factory=isolated_db(tmp_path/"expired-products.db")
    monkeypatch.setattr("finsentry.routing.service.SessionLocal",factory)
    with factory.begin() as db:
        db.add(Product(id="expired-fd",name="Expired FD Demo",kind="FD",annual_rate="9.99",provenance="DEMO_SYNTHETIC",effective_date="2020-01-01",review_date="2020-12-31",tenure_min_months=1,tenure_max_months=60,customer_category="ALL",compounding_frequency=4,source="Expired synthetic sample"))
    from finsentry.routing.service import QueryOrchestrator
    from finsentry.llm_adapters.provider import FakeAdapter
    from finsentry.schemas.query import ChatRequest
    fake=FakeAdapter(); service=QueryOrchestrator(llm_adapter=fake)
    result=service.chat(ChatRequest(text="What will I receive if I deposit Rs 5 lakh for one year?"))
    assert result.routing_source=="CLARIFICATION" and "annual interest rate" in result.response
    assert "9.99" not in result.response and result.actual_llm_calls==0 and fake.calls==0
    engine.dispose()
