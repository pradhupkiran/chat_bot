"""Editable reply tags."""
import pytest
from fastapi import HTTPException

from app import settings_store
from app.agent.prompt import build_system
from app.agent.reply import apply_tag_rules
from app.api.settings import _clean_tags
from app.models import BUILTIN_TAGS, DEFAULT_TAG_DEFS


def _defs_with(monkeypatch, stored):
    monkeypatch.setattr(settings_store, "get_setting", lambda db, key, default=None: stored)
    return settings_store.tag_defs(None)


def test_defaults_when_nothing_saved(monkeypatch):
    defs = _defs_with(monkeypatch, None)
    assert [t["name"] for t in defs] == BUILTIN_TAGS
    assert all(t["builtin"] for t in defs)


def test_old_plain_name_list_is_upgraded(monkeypatch):
    defs = _defs_with(monkeypatch, ["interested", "complaint", "price_asked"])
    by = {t["name"]: t for t in defs}
    assert by["complaint"]["handover"] is True and by["complaint"]["color"] == "red"
    assert by["price_asked"]["builtin"] is False and by["price_asked"]["label"] == "Price asked"
    assert set(BUILTIN_TAGS) <= set(by)  # missing built-ins come back


def test_saved_edits_win_over_defaults(monkeypatch):
    stored = [{"name": "interested", "label": "Hot!", "color": "red", "hot": True, "handover": True}]
    t = {d["name"]: d for d in _defs_with(monkeypatch, stored)}["interested"]
    assert (t["label"], t["color"], t["handover"]) == ("Hot!", "red", True)


def test_prompt_lists_names_with_descriptions():
    defs = DEFAULT_TAG_DEFS + [{"name": "price_asked", "description": "asks the price"}]
    system = build_system(defs)
    assert "- price_asked: asks the price" in system
    assert "- demo_requested: asks for a demo" in system


def test_tag_rules():
    defs = [{"name": "complaint", "label": "Complaint", "handover": True}, {"name": "interested", "handover": False}]
    assert apply_tag_rules("complaint", False, "", defs) == ("complaint", True, "tagged Complaint")
    assert apply_tag_rules("interested", False, "", defs) == ("interested", False, "")
    assert apply_tag_rules("made_up", True, "r", defs) == ("", True, "r")  # unknown tag dropped


def _all_builtins(**extra):
    rows = [{"name": n, "label": n} for n in BUILTIN_TAGS]
    rows.append({"label": "💰 Price asked!", **extra})
    return rows


def test_clean_tags_makes_name_from_label_and_limits_fields():
    out = _clean_tags(_all_builtins(color="purple", description="x" * 500, hot=1))
    new = out[-1]
    assert new["name"] == "price_asked"
    assert new["color"] == "slate"  # unknown colour replaced
    assert len(new["description"]) == 200 and new["hot"] is True


def test_clean_tags_drops_broken_characters():
    import json
    out = _clean_tags([{"name": n} for n in BUILTIN_TAGS] + [{"label": "Price \udc8f asked", "description": "x\udc8f"}])
    json.dumps(out).encode("utf-8")  # must be sendable back to the browser
    assert out[-1]["label"] == "Price  asked" and out[-1]["description"] == "x"


@pytest.mark.parametrize("rows", [
    [],                                                            # empty
    [{"name": "interested"}],                                      # built-ins removed
    _all_builtins() + [{"label": "💰 Price asked!"}],             # duplicate
    _all_builtins(name="9bad"),                                    # bad name
    [{"name": n} for n in BUILTIN_TAGS] + [{"label": "വില"}],      # label with no latin letters
])
def test_clean_tags_rejects(rows):
    with pytest.raises(HTTPException):
        _clean_tags(rows)
