from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from app.config import settings
from app.scheduler import tasks
from app.utils import local_now

IST = ZoneInfo("Asia/Kolkata")


def test_local_now_uses_configured_timezone():
    assert settings.timezone == "Asia/Kolkata"
    assert local_now().utcoffset() == timedelta(hours=5, minutes=30)


def test_business_hours_in_ist():
    assert tasks._in_business_hours(datetime(2026, 12, 7, 9, 0, tzinfo=IST)) is True
    assert tasks._in_business_hours(datetime(2026, 12, 7, 19, 59, tzinfo=IST)) is True
    assert tasks._in_business_hours(datetime(2026, 12, 7, 8, 59, tzinfo=IST)) is False
    assert tasks._in_business_hours(datetime(2026, 12, 7, 20, 0, tzinfo=IST)) is False


def test_container_utc_clock_no_longer_shifts_hours(monkeypatch):
    # 05:00 UTC = 10:30 IST -> inside hours (old code read hour 5 -> outside)
    utc = datetime(2026, 12, 7, 5, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(tasks, "local_now", lambda: utc.astimezone(IST))
    assert tasks._in_business_hours() is True
    # 16:00 UTC = 21:30 IST -> outside hours (old code read hour 16 -> inside)
    utc = datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(tasks, "local_now", lambda: utc.astimezone(IST))
    assert tasks._in_business_hours() is False


def test_daily_cap_resets_at_local_midnight():
    now = datetime(2026, 12, 7, 2, 15, tzinfo=IST)  # 02:15 IST = 20:45 UTC previous day
    start = tasks._start_of_local_day(now)
    assert start == datetime(2026, 12, 7, 0, 0, tzinfo=IST)
    assert start.astimezone(timezone.utc) == datetime(2026, 12, 6, 18, 30, tzinfo=timezone.utc)
