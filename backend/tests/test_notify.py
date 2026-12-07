"""In-panel alerts (bell)."""
from app.models import Contact, Conversation, Notification, User, ROLE_ADMIN, ROLE_SALES
from app.notify import notify, recipients
from app.services import create_handover_lead


def _users(db):
    a1 = User(email="a1@x", role=ROLE_ADMIN, password_hash="x")
    a2 = User(email="a2@x", role=ROLE_ADMIN, password_hash="x")
    off = User(email="old@x", role=ROLE_ADMIN, password_hash="x", active=False)
    s = User(email="s@x", role=ROLE_SALES, password_hash="x")
    db.add_all([a1, a2, off, s])
    db.commit()
    return a1, a2, off, s


def test_recipients(db):
    a1, a2, off, s = _users(db)
    assert recipients(db, s.id) == [s.id]
    assert sorted(recipients(db, None)) == sorted([a1.id, a2.id])  # inactive admin left out


def test_notify_dedupes(db):
    a1, *_ = _users(db)
    assert notify(db, [a1.id, a1.id], "info", "hello") == 1
    assert db.query(Notification).count() == 1


def test_handover_alerts_assignee_or_admins(db):
    a1, a2, _, s = _users(db)
    c = Contact(phone="+919847000001", name="Ravi")
    db.add(c)
    db.flush()
    conv = Conversation(contact_id=c.id)
    db.add(conv)
    db.commit()

    create_handover_lead(db, conv, "demo_requested", "asked for a demo")
    rows = db.query(Notification).all()
    assert sorted(n.user_id for n in rows) == sorted([a1.id, a2.id])
    assert rows[0].kind == "handover" and "Ravi" in rows[0].title and rows[0].link == f"/inbox?c={conv.id}"

    db.query(Notification).delete()
    conv.assigned_user_id = s.id
    db.commit()
    create_handover_lead(db, conv, "complaint", "")
    assert [n.user_id for n in db.query(Notification)] == [s.id]
