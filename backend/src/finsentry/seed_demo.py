"""Initialize and idempotently seed synthetic demonstration records.

Run with: python -m finsentry.seed_demo
"""
from sqlalchemy import select
from finsentry.database import init_db, SessionLocal, User, Profile, Account, Product
from finsentry.authentication.service import hash_password
from finsentry.config import get_settings

def seed():
    init_db(); cfg=get_settings()
    with SessionLocal.begin() as db:
        customer=db.scalar(select(User).where(User.username=="demo.customer"))
        if customer is None:
            customer=User(username="demo.customer",password_hash=hash_password(cfg.demo_customer_password or "DemoCustomer-2026!"),role="CUSTOMER")
            db.add(customer); db.flush(); db.add(Profile(user_id=customer.id,display_name="Synthetic Customer"))
            db.add_all([Account(id="SYN-CUST-0001",user_id=customer.id,balance_minor=2500000),Account(id="SYN-CUST-0002",user_id=customer.id,balance_minor=1000000)])
        operator=db.scalar(select(User).where(User.username=="demo.operator"))
        if operator is None:
            operator=User(username="demo.operator",password_hash=hash_password(cfg.demo_operator_password or "DemoOperator-2026!"),role="COMPLIANCE_OPERATOR")
            db.add(operator); db.flush(); db.add(Profile(user_id=operator.id,display_name="Synthetic Compliance Operator"))
        for ident,name,kind,rate in [("DEMO-FD-1Y","Illustrative Fixed Deposit 1Y","FD","6.50"),("DEMO-RD-1Y","Illustrative Recurring Deposit 1Y","RD","6.25"),("DEMO-SAV-01","Illustrative Savings","SAVINGS","2.00"),("DEMO-LOAN-01","Illustrative Personal Loan","LOAN","12.00")]:
            if db.get(Product,ident) is None: db.add(Product(id=ident,name=name,kind=kind,annual_rate=rate,provenance="DEMO_SYNTHETIC",effective_date="2026-01-01",review_date="2027-01-01",tenure_min_months=1,tenure_max_months=60,customer_category="ALL",compounding_frequency=4,source="FinSentry fictional demonstration catalogue"))
if __name__=="__main__": seed()
