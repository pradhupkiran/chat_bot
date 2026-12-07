import pytest
from app.optout import is_opt_out


@pytest.mark.parametrize("msg", [
    "STOP", "stop", " Stop. ", "stop!!", "Stop 🙏", "unsubscribe", "Unsubscribe.",
    "remove me", "No more messages", "don't message me", "opt-out",
    "വേണ്ട", "വേണ്ട.", "ഇനി മെസ്സേജ് വേണ്ട", "venda", "Message venda",
])
def test_opt_out_phrases(msg):
    assert is_opt_out(msg) is True


@pytest.mark.parametrize("msg", [
    "മതി",                                  # "enough" — removed, used in normal chat
    "ഇത് മതി, price എത്ര?",                 # "this is enough, what's the price?"
    "don't stop the demo",                  # 'stop' inside a sentence
    "Is there a bus stop near your office?",
    "nonstop billing?",                     # substring of another word
    "stopwatch",
    "demo venam",
    "ഈ മോഡൽ വേണ്ട, വേറെ ഉണ്ടോ?",           # "not this model, any other?"
    "no more questions, send the price",
    "",
])
def test_normal_messages_are_not_opt_out(msg):
    assert is_opt_out(msg) is False
