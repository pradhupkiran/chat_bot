from app.agent.reply import apply_safety_net


def _r():
    return {"handover": False, "handover_reason": ""}


def test_plain_price_question_is_not_handed_over():
    assert apply_safety_net("What is the price of POS?", _r())["handover"] is False
    assert apply_safety_net("ബില്ലിംഗ് സോഫ്റ്റ്‌വെയറിന്റെ വില എത്രയാണ്?", _r())["handover"] is False
    assert apply_safety_net("Is there any December offer?", _r())["handover"] is False


def test_negotiation_demo_human_complaint_are_handed_over():
    for msg in ["Can you give a discount?", "demo venam", "what is your best price",
                "price kurakkamo", "I want to talk to a human", "I have a complaint",
                "ഡെമോ വേണം", "വില കുറയ്ക്കാമോ?", "പരാതി ഉണ്ട്"]:
        assert apply_safety_net(msg, _r())["handover"] is True, msg


def test_model_handover_is_kept():
    r = apply_safety_net("hello", {"handover": True, "handover_reason": "model unsure"})
    assert r["handover"] is True and r["handover_reason"] == "model unsure"
