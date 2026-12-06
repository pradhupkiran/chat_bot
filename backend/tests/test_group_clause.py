from app.groups import _clause
from app.models import Contact


def test_eq_clause():
    c = _clause({"field": "status", "op": "eq", "value": "old_lead"})
    assert c is not None
    assert str(c) == str(Contact.status == "old_lead")


def test_gt_clause_branches():
    c = _clause({"field": "branches", "op": "gt", "value": 1})
    assert c is not None


def test_days_ago_between_builds_range():
    c = _clause({"field": "last_purchase_date", "op": "days_ago_between", "min": 330, "max": 365})
    # should be an AND of two comparisons
    assert c is not None
    assert "last_purchase_date" in str(c)


def test_unknown_field_returns_none():
    assert _clause({"field": "nope", "op": "eq", "value": 1}) is None
