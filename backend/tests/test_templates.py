"""Cloud API templates: placeholders, field mapping, Meta sync/submit (Meta faked)."""
import types

import pytest

from app import templates as T
from app.models import Contact, Template

CFG = {"meta_waba_id": "WABA1", "meta_access_token": "TOKEN"}


class _Resp:
    def __init__(self, data, status_code=200):
        self._data, self.status_code, self.text = data, status_code, str(data)

    def json(self):
        return self._data


def test_placeholders():
    assert T.placeholder_count("Hi {{1}}, your {{2}} renewal") == 2
    assert T.placeholder_count("Hi {{ 1 }}") == 1
    assert T.placeholder_count("no params") == 0
    T.check_placeholders("Hi {{1}} {{2}} {{1}}")
    with pytest.raises(ValueError):
        T.check_placeholders("Hi {{1}} and {{3}}")


def test_params_follow_chosen_fields():
    c = Contact(phone="+91", name="Ravi", product="", city="Kochi")
    tpl = Template(name="t", body="Hi {{1}} from {{2}}, about {{3}}", params=["name", "city"])
    # missing mapping for {{3}} falls back to name; empty values become "-"
    assert T.template_params(tpl, c) == ["Ravi", "Kochi", "Ravi"]
    tpl.params = ["product"]
    tpl.body = "Your {{1}}"
    assert T.template_params(tpl, c) == ["-"]


def test_pick_template_prefers_approved_and_language(db):
    db.add_all([
        Template(name="renewal", language="en", body="x", status="APPROVED", params=[]),
        Template(name="renewal", language="ml", body="x", status="APPROVED", params=[]),
        Template(name="draft_only", language="en", body="x", status="draft", params=[]),
    ])
    db.commit()
    assert T.pick_template(db, "renewal", prefer_ml=True).language == "ml"
    assert T.pick_template(db, "renewal").language == "en"
    assert T.pick_template(db, "draft_only").status == "draft"
    assert T.pick_template(db, "missing") is None


def test_sync_follows_paging_and_updates(db, monkeypatch):
    pages = [
        {"data": [{"id": "1", "name": "renewal", "language": "en", "status": "APPROVED", "category": "MARKETING",
                   "components": [{"type": "HEADER", "text": "h"}, {"type": "BODY", "text": "Hi {{1}}"}]}],
         "paging": {"next": "https://graph/next"}},
        {"data": [{"id": "2", "name": "offer", "language": "ml", "status": "REJECTED", "category": "MARKETING",
                   "rejected_reason": "INVALID_FORMAT", "components": [{"type": "BODY", "text": "x"}]}]},
    ]
    urls = []

    def get(url, params=None, headers=None, timeout=None):
        urls.append(url)
        assert headers == {"Authorization": "Bearer TOKEN"}
        return _Resp(pages[len(urls) - 1])

    monkeypatch.setattr(T.httpx, "get", get)
    assert T.sync_from_meta(db, CFG) == {"synced": 2, "new": 2}
    assert urls == ["https://graph.facebook.com/v21.0/WABA1/message_templates", "https://graph/next"]
    rows = {t.name: t for t in db.query(Template)}
    assert rows["renewal"].body == "Hi {{1}}" and rows["renewal"].status == "APPROVED"
    assert rows["offer"].rejected_reason == "INVALID_FORMAT"


def test_submit_sends_body_with_examples(db, monkeypatch):
    seen = {}

    def post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, json=json)
        return _Resp({"id": "99", "status": "PENDING", "category": "MARKETING"})

    monkeypatch.setattr(T.httpx, "post", post)
    tpl = Template(name="renewal", language="en", body="Hi {{1}}, renew {{2}}", category="MARKETING",
                   params=["name", "product"], status="draft")
    db.add(tpl)
    db.commit()
    T.submit_to_meta(db, tpl, CFG)
    assert seen["url"].endswith("/WABA1/message_templates")
    body = seen["json"]["components"][0]
    assert body["example"] == {"body_text": [["Ravi", "POS System"]]}
    assert (tpl.status, tpl.meta_id) == ("PENDING", "99")


def test_meta_errors_are_readable(db, monkeypatch):
    monkeypatch.setattr(T.httpx, "get", lambda *a, **k: _Resp({"error": {"message": "Invalid OAuth access token"}}, 401))
    with pytest.raises(ValueError, match="Invalid OAuth"):
        T.sync_from_meta(db, CFG)
    with pytest.raises(ValueError, match="Business Account ID"):
        T.sync_from_meta(db, {})


def test_api_validation():
    from fastapi import HTTPException
    from app.api.templates import TemplateIn, _validate
    assert _validate(TemplateIn(name="Renewal_1", body="Hi {{1}}", params=["name"])).name == "renewal_1"
    for bad in [TemplateIn(name="has space", body="x"), TemplateIn(name="ok", body=""),
                TemplateIn(name="ok", body="x", category="SPAM"), TemplateIn(name="ok", body="{{2}}"),
                TemplateIn(name="ok", body="x", params=["password_hash"])]:
        with pytest.raises(HTTPException):
            _validate(bad)
