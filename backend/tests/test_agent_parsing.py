from app.agent.reply import _parse_json
from app.agent.prompt import build_system, build_user


def test_parse_plain_json():
    out = _parse_json('{"reply": "Hi", "tag": "interested", "handover": false}')
    assert out["reply"] == "Hi"
    assert out["handover"] is False


def test_parse_fenced_json():
    raw = '```json\n{"reply": "ഹലോ", "language": "ml", "handover": true}\n```'
    out = _parse_json(raw)
    assert out["language"] == "ml"
    assert out["handover"] is True


def test_parse_json_with_surrounding_text():
    raw = 'Sure! Here is the json:\n{"reply": "ok", "tag": "complaint"}\nThanks'
    out = _parse_json(raw)
    assert out["tag"] == "complaint"


def test_parse_bad_json_returns_none():
    assert _parse_json("not json at all") is None
    assert _parse_json("") is None


def test_prompt_includes_rules_and_passages():
    sys = build_system()
    assert "ONLY" in sys
    user = build_user({"name": "Ravi"}, [{"direction": "in", "body": "hi"}],
                      [{"source": "price.pdf", "text": "Model A = 4999"}], "price?")
    assert "price.pdf" in user
    assert "Model A = 4999" in user
    assert "Ravi" in user
