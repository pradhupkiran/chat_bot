"""Seed demo data. Run:  docker compose exec api python seed.py"""
from datetime import date, timedelta
from app.db import SessionLocal, init_db
from app.models import Contact, Group


def run():
    init_db()
    db = SessionLocal()
    try:
        if db.query(Contact).count() > 0:
            print("Contacts already exist — skipping contact seed.")
        else:
            today = date.today()
            samples = [
                ("Ravi Traders", "+919847000001", "Electronics", "Kochi", "CCTV Kit", today - timedelta(days=345), 1, "purchased"),
                ("Anil Stores", "+919847000002", "Grocery", "Kozhikode", "Billing Software", today - timedelta(days=200), 3, "purchased"),
                ("Meena Textiles", "+919847000003", "Textiles", "Thrissur", "POS System", None, 2, "demo_taken"),
                ("Sunny Mobiles", "+919847000004", "Mobile Shop", "Kannur", "", None, 1, "called"),
                ("Deepa Bakery", "+919847000005", "Bakery", "Kollam", "", None, 1, "old_lead"),
                ("City Supermarket", "+919847000006", "Supermarket", "Kochi", "Inventory Suite", today - timedelta(days=360), 5, "renewal_due"),
            ]
            for name, phone, shop, city, product, lpd, branches, status in samples:
                db.add(Contact(name=name, phone=phone, shop_type=shop, city=city,
                               product=product, last_purchase_date=lpd, branches=branches, status=status))
            db.commit()
            print(f"Inserted {len(samples)} demo contacts.")

        if db.query(Group).count() == 0:
            db.add(Group(name="Renewal due (11-13 months)", kind="smart",
                         rule={"conditions": [{"field": "last_purchase_date", "op": "days_ago_between", "min": 330, "max": 395}]}))
            db.add(Group(name="Multi-branch prospects", kind="smart",
                         rule={"conditions": [{"field": "branches", "op": "gt", "value": 1}]}))
            db.add(Group(name="Old leads", kind="smart",
                         rule={"conditions": [{"field": "status", "op": "eq", "value": "old_lead"}]}))
            db.commit()
            print("Inserted 3 smart groups.")
    finally:
        db.close()


if __name__ == "__main__":
    run()
