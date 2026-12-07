"""Smart-group / segment resolution.

A smart-group rule is {"conditions": [ {field, op, value?, min?, max?}, ... ]} ANDed.
Supported ops:
  eq, ne, gt, gte, lt, lte, in, contains
  days_ago_between  (for date fields: today-max <= field <= today-min)
"""
from datetime import date, timedelta
from sqlalchemy import and_
from sqlalchemy.orm import Session, Query
from .models import Contact
from .utils import local_today

_FIELD = {
    "name": Contact.name, "phone": Contact.phone, "shop_type": Contact.shop_type,
    "city": Contact.city, "product": Contact.product, "status": Contact.status,
    "branches": Contact.branches, "last_purchase_date": Contact.last_purchase_date,
    "opted_out": Contact.opted_out,
}


def _clause(cond: dict):
    col = _FIELD.get(cond.get("field"))
    if col is None:
        return None
    op = cond.get("op", "eq")
    val = cond.get("value")
    if op == "eq":
        return col == val
    if op == "ne":
        return col != val
    if op == "gt":
        return col > val
    if op == "gte":
        return col >= val
    if op == "lt":
        return col < val
    if op == "lte":
        return col <= val
    if op == "in":
        return col.in_(val if isinstance(val, list) else [val])
    if op == "contains":
        return col.ilike(f"%{val}%")
    if op == "days_ago_between":
        today = local_today()
        lo = today - timedelta(days=int(cond.get("max", 0)))
        hi = today - timedelta(days=int(cond.get("min", 0)))
        return and_(col >= lo, col <= hi)
    return None


def resolve(db: Session, rule: dict, include_opted_out: bool = False) -> Query:
    q = db.query(Contact)
    for cond in (rule or {}).get("conditions", []):
        clause = _clause(cond)
        if clause is not None:
            q = q.filter(clause)
    if not include_opted_out:
        q = q.filter(Contact.opted_out.is_(False))
    return q
