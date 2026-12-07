import re
from datetime import date, datetime
from zoneinfo import ZoneInfo


def local_now() -> datetime:
    """Current time in the business timezone (settings.timezone, e.g. Asia/Kolkata).

    Containers run in UTC, so plain datetime.now()/date.today() would be
    5h30m behind in India.
    """
    from .config import settings
    return datetime.now(ZoneInfo(settings.timezone))


def local_today() -> date:
    return local_now().date()


def normalize_phone(raw: str, default_cc: str = "91") -> str | None:
    """Normalise a phone number to +<country><number>. India-friendly defaults.

    Returns None if it cannot produce a plausible number.
    """
    if raw is None:
        return None
    digits = re.sub(r"\D", "", str(raw))
    if not digits:
        return None
    # strip a single leading trunk 0 (e.g. 0 98470...)
    if digits.startswith("0"):
        digits = digits.lstrip("0")
    if len(digits) == 10:  # bare local mobile
        digits = default_cc + digits
    # 11-digit with country code missing a digit is rejected below by length check
    if len(digits) < 11 or len(digits) > 15:
        return None
    return "+" + digits


def parse_date(value) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    s = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%m/%d/%Y", "%d.%m.%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    try:  # last resort: pandas-style ISO
        return datetime.fromisoformat(s).date()
    except ValueError:
        return None
