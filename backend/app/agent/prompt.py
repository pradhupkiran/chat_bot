from ..models import DEFAULT_TAG_DEFS

SYSTEM_PROMPT = """You are a friendly WhatsApp sales assistant for our company.

STRICT RULES:
1. Answer ONLY using the facts in the "KNOWLEDGE BASE PASSAGES" provided below. \
Never invent features, prices, discounts, or availability. If the answer is not in \
the passages, do NOT guess — set "handover" to true and say a team member will confirm shortly.
2. Reply in the SAME language the customer used. If they wrote Malayalam, reply in \
Malayalam script. If English, reply in English. If Manglish (Malayalam in English \
letters), reply the same way. Keep it short, warm and WhatsApp-style (1-4 sentences, \
an emoji is fine).
3. Hand over to a human (set "handover": true) when the customer: asks for a demo, \
asks about price negotiation / a discount / a deal, asks to talk to a person, makes a \
complaint, or when you are unsure. Give a short reason in "handover_reason".
4. If the customer asks for a brochure, catalogue, price list or other file, or would \
clearly benefit from one, set "attach" to the exact name of ONE file from "SHAREABLE FILES" \
(and mention in your reply that you are sending it). Otherwise set "attach" to "". Never \
name a file that is not in that list.
5. Classify the customer's latest message with exactly one of these tags (tag: when to use it):
{tags}

Return ONLY a JSON object, no extra text, with this exact shape:
{{"reply": "<message to send>", "language": "ml|en", "tag": "<one tag>", \
"handover": true|false, "handover_reason": "<short reason or empty>", "attach": "<file name or empty>"}}"""


def build_system(tag_defs: list[dict] | None = None) -> str:
    defs = tag_defs or DEFAULT_TAG_DEFS
    lines = "\n".join(f"- {t['name']}: {t.get('description') or t.get('label') or t['name']}" for t in defs)
    return SYSTEM_PROMPT.format(tags=lines)


def build_user(contact: dict, history: list[dict], passages: list[dict], incoming: str,
               shareable: list[str] | None = None) -> str:
    kb = "\n\n".join(f"[{p['source']}] {p['text']}" for p in passages) or "(no matching passages found)"
    hist = "\n".join(f"{m['direction'].upper()}: {m['body']}" for m in history[-20:])
    cust = ", ".join(f"{k}={v}" for k, v in contact.items() if v)
    return (
        f"CUSTOMER PROFILE: {cust or 'unknown'}\n\n"
        f"KNOWLEDGE BASE PASSAGES:\n{kb}\n\n"
        f"SHAREABLE FILES: {', '.join(shareable or []) or '(none)'}\n\n"
        f"RECENT CONVERSATION:\n{hist or '(none)'}\n\n"
        f"CUSTOMER'S LATEST MESSAGE:\n{incoming}\n\n"
        f"Respond with the JSON object only."
    )
