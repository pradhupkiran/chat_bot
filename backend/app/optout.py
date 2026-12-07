"""Opt-out detection for inbound WhatsApp messages.

A customer is opted out only when the *whole* message is an opt-out phrase
("STOP", "unsubscribe", "വേണ്ട" ...), not when such a word merely appears
inside a normal sentence ("don't stop the demo", "ഇത് മതി, price?").
"""
import re
import unicodedata

OPT_OUT_PHRASES = {
    # English
    "stop", "stop it", "stop messages", "stop messaging", "stop sending",
    "stop sending messages", "stop all", "unsubscribe", "opt out", "optout",
    "remove me", "remove my number", "no more", "no more messages",
    "dont message", "dont message me", "dont send", "dont send messages",
    "do not message", "do not message me", "do not send", "do not send messages",
    # Malayalam / Manglish
    "വേണ്ട", "മെസ്സേജ് വേണ്ട", "മെസേജ് വേണ്ട", "ഇനി വേണ്ട", "ഇനി മെസ്സേജ് വേണ്ട",
    "venda", "message venda", "ini venda",
}


def _normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower()
    # drop zero-width joiners (Malayalam chillu forms) and apostrophes ("don't")
    text = text.replace("\u200c", "").replace("\u200d", "").replace("'", "").replace("\u2019", "")
    # replace punctuation and symbols/emoji with spaces. Done by Unicode category
    # (P* / S*), not \W, because \W would also strip Malayalam vowel signs.
    text = "".join(" " if unicodedata.category(ch)[0] in "PS" else ch for ch in text)
    return re.sub(r"\s+", " ", text).strip()


_PHRASES = {_normalize(p) for p in OPT_OUT_PHRASES}


def is_opt_out(text: str) -> bool:
    """True if the whole message is an opt-out request."""
    return _normalize(text) in _PHRASES
