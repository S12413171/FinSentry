import asyncio
from datetime import datetime, timezone
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from finsentry.database import Base, User, Account, Transaction, Grievance, GrievanceHistory
from finsentry.authentication.service import sessions, Sessions

def setup_api(tmp_path,monkeypatch):
    engine=create_engine(f"sqlite:///{tmp_path/'api.db'}",connect_args={"check_same_thread":False})
    Base.metadata.create_all(engine); factory=sessionmaker(engine,expire_on_commit=False)
    with factory.begin() as db:
        a=User(username="api-a",password_hash="x",role="CUSTOMER"); b=User(username="api-b",password_hash="x",role="CUSTOMER"); op=User(username="api-op",password_hash="x",role="COMPLIANCE_OPERATOR"); db.add_all([a,b,op]); db.flush()
        db.add_all([Account(id="api-account-a",user_id=a.id,balance_minor=50000),Account(id="api-account-b",user_id=b.id,balance_minor=90000),Account(id="api-dest",user_id=b.id,balance_minor=100)])
        db.add_all([Transaction(account_id="api-account-a",amount_minor=12500,kind="CREDIT",reference="api-ref-a"),Transaction(account_id="api-account-b",amount_minor=10,kind="CREDIT",reference="api-ref-b")])
        g=Grievance(id="GR-API-B",user_id=b.id,account_id="api-account-b",category="OTHER",description="sanitized test",status="SUBMITTED",escalated=False); db.add(g); db.flush(); db.add(GrievanceHistory(grievance_id=g.id,status=g.status))
        aid,bid,oid=a.id,b.id,op.id
    import finsentry.main as main
    import finsentry.tools.registry as registry
    monkeypatch.setattr(main,"SessionLocal",factory); monkeypatch.setattr(registry,"SessionLocal",factory)
    return engine,factory,main.app,aid,bid,oid

def test_customer_idor_operator_access_and_authenticated_chat(tmp_path,monkeypatch):
    engine,factory,app,aid,bid,oid=setup_api(tmp_path,monkeypatch)
    ta=sessions.issue(aid,"CUSTOMER"); tb=sessions.issue(bid,"CUSTOMER"); to=sessions.issue(oid,"COMPLIANCE_OPERATOR")
    async def run():
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as c:
            unauth=await c.get("/api/v1/accounts/api-account-a/balance")
            own=await c.get("/api/v1/accounts/api-account-a/balance",headers={"Authorization":"Bearer "+ta})
            other=await c.get("/api/v1/accounts/api-account-b/balance",headers={"Authorization":"Bearer "+ta})
            tx=await c.get("/api/v1/accounts/api-account-b/transactions",headers={"Authorization":"Bearer "+ta})
            grievance=await c.get("/api/v1/grievances/GR-API-B",headers={"Authorization":"Bearer "+ta})
            op_as_customer=await c.get("/api/v1/operator/grievances",headers={"Authorization":"Bearer "+ta})
            metrics_as_customer=await c.get("/api/v1/chat/metrics",headers={"Authorization":"Bearer "+ta})
            op_as_operator=await c.get("/api/v1/operator/grievances",headers={"Authorization":"Bearer "+to})
            transfer_as_operator=await c.post("/api/v1/transfers/prepare",headers={"Authorization":"Bearer "+to},json={"source_account_id":"api-account-a","destination_account_id":"api-account-b","amount_minor":1})
            foreign_source=await c.post("/api/v1/transfers/prepare",headers={"Authorization":"Bearer "+ta},json={"source_account_id":"api-account-b","destination_account_id":"api-dest","amount_minor":1})
            chat_anon=await c.post("/api/v1/chat",json={"text":"What is my account balance?"})
            chat_auth=await c.post("/api/v1/chat",headers={"Authorization":"Bearer "+ta},json={"text":"What is my account balance?"})
            chat_tx=await c.post("/api/v1/chat",headers={"Authorization":"Bearer "+ta},json={"text":"Show my recent transactions."})
            cross_session=await c.post("/api/v1/chat",headers={"Authorization":"Bearer "+ta},json={"text":"What is my balance?","session_id":chat_anon.json()["session_id"]})
            logged=await c.post("/api/v1/auth/logout",headers={"Authorization":"Bearer "+ta})
            after=await c.get("/api/v1/auth/me",headers={"Authorization":"Bearer "+ta})
            return (unauth,own,other,tx,grievance,op_as_customer,metrics_as_customer,op_as_operator,transfer_as_operator,foreign_source,chat_anon,chat_auth,chat_tx,cross_session,logged,after)
    values=asyncio.run(run()); unauth,own,other,tx,grievance,opcust,metrics,oplist,optransfer,foreign_source,anon,chat,chat_tx,cross_session,logged,after=values
    assert unauth.status_code==401 and own.status_code==200 and other.status_code==404
    assert tx.status_code==404 and grievance.status_code==404
    assert opcust.status_code==403 and metrics.status_code==403
    assert oplist.status_code==200 and optransfer.status_code==403
    assert foreign_source.status_code==404
    assert anon.json()["workflow_status"]=="AUTH_REQUIRED"
    assert chat.json()["routing_source"]=="AUTHORIZED_TOOL" and "500.00" in chat.json()["response"]
    assert chat_tx.json()["routing_source"]=="AUTHORIZED_TOOL" and "125.00" in chat_tx.json()["response"]
    assert cross_session.status_code==403
    assert logged.status_code==200 and after.status_code==401
    sessions.revoke(tb); sessions.revoke(to); engine.dispose()

def test_grievance_description_is_sanitized_and_operator_transition_is_audited(tmp_path,monkeypatch):
    engine,factory,app,aid,bid,oid=setup_api(tmp_path,monkeypatch)
    customer=sessions.issue(aid,"CUSTOMER"); operator=sessions.issue(oid,"COMPLIANCE_OPERATOR")
    async def run():
        async with AsyncClient(transport=ASGITransport(app=app),base_url="http://test") as c:
            created=await c.post("/api/v1/grievances",headers={"Authorization":"Bearer "+customer},json={"account_id":"api-account-a","category":"FRAUD","description":"My card number is 4111111111111111 and PAN ABCDE1234F; unauthorized transaction occurred."})
            ref=created.json()["reference"]
            detail=await c.get("/api/v1/operator/grievances/"+ref,headers={"Authorization":"Bearer "+operator})
            updated=await c.post("/api/v1/operator/grievances/"+ref+"/status",headers={"Authorization":"Bearer "+operator},json={"status":"UNDER_REVIEW"})
            return created,detail,updated,ref
    created,detail,updated,ref=asyncio.run(run())
    assert created.status_code==200 and created.json()["escalated"] is True
    assert "4111111111111111" not in detail.json()["description"] and "ABCDE1234F" not in detail.json()["description"]
    assert updated.status_code==200 and updated.json()["status"]=="UNDER_REVIEW"
    with factory() as db:
        row=db.get(Grievance,ref); history=list(db.scalars(select(GrievanceHistory).where(GrievanceHistory.grievance_id==ref)))
        assert row.status=="UNDER_REVIEW" and len(history)==2 and history[-1].actor_user_id==oid
    sessions.revoke(customer); sessions.revoke(operator); engine.dispose()

def test_invalid_and_expired_sessions_are_rejected():
    local=Sessions(ttl=0.001); token=local.issue(1,"CUSTOMER")
    import time; time.sleep(.01)
    assert local.resolve(token) is None and local.resolve("forged") is None
