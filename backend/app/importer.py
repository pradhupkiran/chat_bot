"""Import contacts from an uploaded Excel/CSV with a column mapping."""
from pathlib import Path
import pandas as pd
from sqlalchemy.orm import Session

from .models import Contact
from .utils import normalize_phone, parse_date

# canonical fields the UI maps columns onto
FIELDS = ["name", "phone", "shop_type", "city", "product", "last_purchase_date", "branches", "status"]


def read_table(path: str) -> pd.DataFrame:
    ext = Path(path).suffix.lower()
    if ext in (".xlsx", ".xlsm", ".xls"):
        return pd.read_excel(path, dtype=str)
    return pd.read_csv(path, dtype=str)


def preview_columns(path: str) -> dict:
    df = read_table(path).fillna("")
    return {
        "columns": list(df.columns),
        "sample": df.head(5).to_dict(orient="records"),
        "rows": int(len(df)),
    }


def import_rows(db: Session, path: str, mapping: dict[str, str]) -> dict:
    """mapping: {canonical_field: source_column}. Unmapped columns -> custom json."""
    df = read_table(path).fillna("")
    imported = updated = skipped = 0
    errors: list[dict] = []
    mapped_cols = set(mapping.values())

    for idx, row in df.iterrows():
        try:
            phone_col = mapping.get("phone")
            phone = normalize_phone(row.get(phone_col)) if phone_col else None
            if not phone:
                skipped += 1
                errors.append({"row": int(idx) + 2, "reason": "missing/invalid phone"})
                continue

            vals = {}
            for field, col in mapping.items():
                if field not in FIELDS or not col:
                    continue
                raw = row.get(col, "")
                if field == "phone":
                    vals["phone"] = phone
                elif field == "last_purchase_date":
                    vals["last_purchase_date"] = parse_date(raw)
                elif field == "branches":
                    try:
                        vals["branches"] = int(float(raw)) if str(raw).strip() else 1
                    except ValueError:
                        vals["branches"] = 1
                else:
                    vals[field] = str(raw).strip()

            custom = {c: str(row[c]).strip() for c in df.columns if c not in mapped_cols and str(row[c]).strip()}

            existing = db.query(Contact).filter(Contact.phone == phone).one_or_none()
            if existing:
                for k, v in vals.items():
                    if v not in (None, ""):
                        setattr(existing, k, v)
                if custom:
                    merged = dict(existing.custom or {})
                    merged.update(custom)
                    existing.custom = merged
                updated += 1
            else:
                contact = Contact(**vals)
                contact.custom = custom
                db.add(contact)
                imported += 1
        except Exception as e:  # keep importing the rest
            skipped += 1
            errors.append({"row": int(idx) + 2, "reason": str(e)[:200]})

    db.commit()
    return {"imported": imported, "updated": updated, "skipped": skipped, "errors": errors[:50]}
