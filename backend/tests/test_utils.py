from datetime import date
from app.utils import normalize_phone, parse_date


def test_normalize_bare_mobile_gets_india_cc():
    assert normalize_phone("9847012345") == "+919847012345"


def test_normalize_strips_trunk_zero():
    assert normalize_phone("098470 12345") == "+919847012345"


def test_normalize_keeps_existing_cc():
    assert normalize_phone("+91 98470 12345") == "+919847012345"
    assert normalize_phone("919847012345") == "+919847012345"


def test_normalize_handles_punctuation():
    assert normalize_phone("(0984)-701-2345") == "+919847012345"


def test_normalize_rejects_garbage():
    assert normalize_phone("") is None
    assert normalize_phone("abc") is None
    assert normalize_phone("12") is None


def test_parse_date_formats():
    assert parse_date("2025-01-15") == date(2025, 1, 15)
    assert parse_date("15-01-2025") == date(2025, 1, 15)
    assert parse_date("15/01/2025") == date(2025, 1, 15)
    assert parse_date("") is None
    assert parse_date("not a date") is None
