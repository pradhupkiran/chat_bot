"""Campaign follow-up steps ("if no reply after N days, send message 2")."""
from datetime import datetime, timedelta, timezone

from app.models import (
    Campaign, CampaignSend, CampaignStep, Contact, Conversation, Group, GroupMember, Message,
)
from app.scheduler.rules import due_contacts, due_followups

NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)


def _setup(db, n_contacts=3, delay_days=3, stop_on_reply=True):
    g = Group(name="test", kind="static", rule={})
    db.add(g)
    db.flush()
    contacts = []
    for i in range(n_contacts):
        c = Contact(phone=f"+91984700010{i}", name=f"C{i}")
        db.add(c)
        db.flush()
        db.add(GroupMember(group_id=g.id, contact_id=c.id))
        contacts.append(c)
    camp = Campaign(name="offer", group_id=g.id, trigger_type="one_off_date",
                    trigger={"date": "2026-01-01"}, body_en="Hi {name}")
    db.add(camp)
    db.flush()
    db.add(CampaignStep(campaign_id=camp.id, step_no=2, delay_days=delay_days, stop_on_reply=stop_on_reply,
                        body_en="Just checking in"))
    db.add(CampaignStep(campaign_id=camp.id, step_no=3, delay_days=5, body_en="Last reminder"))
    db.commit()
    return camp, contacts


def _sent(db, camp, contact, step, days_ago, status="sent"):
    db.add(CampaignSend(campaign_id=camp.id, contact_id=contact.id, step=step, status=status,
                        sent_at=NOW - timedelta(days=days_ago)))
    db.commit()


def _reply(db, contact, days_ago):
    conv = Conversation(contact_id=contact.id)
    db.add(conv)
    db.flush()
    db.add(Message(conversation_id=conv.id, direction="in", body="ok",
                   created_at=NOW - timedelta(days=days_ago)))
    db.commit()


def test_followup_due_only_after_delay(db):
    camp, (a, b, c) = _setup(db)
    _sent(db, camp, a, 1, days_ago=4)   # past the 3-day delay
    _sent(db, camp, b, 1, days_ago=1)   # too soon
    _sent(db, camp, c, 1, days_ago=10, status="failed")  # first message never arrived
    assert [(x.name, s) for x, s in due_followups(db, camp, NOW)] == [("C0", 2)]


def test_reply_stops_followups(db):
    camp, (a, b, _) = _setup(db)
    _sent(db, camp, a, 1, days_ago=4)
    _sent(db, camp, b, 1, days_ago=4)
    _reply(db, a, days_ago=2)       # replied after the first message
    _reply(db, b, days_ago=6)       # wrote before the campaign: doesn't count
    assert [x.name for x, _ in due_followups(db, camp, NOW)] == ["C1"]


def test_reply_ignored_when_stop_on_reply_off(db):
    camp, (a, _, _) = _setup(db, stop_on_reply=False)
    _sent(db, camp, a, 1, days_ago=4)
    _reply(db, a, days_ago=2)
    assert [x.name for x, _ in due_followups(db, camp, NOW)] == ["C0"]


def test_chain_and_no_repeats(db):
    camp, (a, _, _) = _setup(db)
    _sent(db, camp, a, 1, days_ago=20)
    _sent(db, camp, a, 2, days_ago=6)   # step 2 done 6 days ago; step 3 waits 5 days
    assert due_followups(db, camp, NOW) == [(a, 3)]
    _sent(db, camp, a, 3, days_ago=0)
    assert due_followups(db, camp, NOW) == []


def test_opted_out_contacts_get_no_followups(db):
    camp, (a, _, _) = _setup(db)
    _sent(db, camp, a, 1, days_ago=4)
    a.opted_out = True
    db.commit()
    assert due_followups(db, camp, NOW) == []


def test_followup_sends_dont_block_first_message(db):
    camp, (a, b, c) = _setup(db)
    _sent(db, camp, a, 1, days_ago=4)
    # a already got step 1; b and c are still due for the main message
    assert sorted(x.name for x in due_contacts(db, camp)) == ["C1", "C2"]
