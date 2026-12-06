# Project Status — WhatsApp Sales AI Agent

_Last updated: 2026-12-06_

Legend: ✅ done & verified · 🟡 built, not yet tested · ❌ not built yet · 🐞 known bug

---

## 1. Summary

| Area | Built | Tested |
|---|---|---|
| Docker stack (db, redis, api, worker, wa-bridge, web) | ✅ | ✅ all 6 containers run |
| Login + admin/salesperson roles | ✅ | 🟡 admin login tested; salesperson view not tested |
| API keys from admin UI (encrypted) | ✅ | ✅ Gemini key saved + "Test AI connection" OK |
| AI provider switch (Claude / Gemini / GPT) + any model name | ✅ | 🟡 only **Gemini** tested (`gemini-2.5-flash`) |
| Knowledge base (upload → index → answer only from docs) | ✅ | ✅ English + Malayalam answers correct, no made-up answers |
| Handover rules (demo / discount / human / complaint) | ✅ | ✅ in Test box |
| Contact import (Excel/CSV + column mapping) | ✅ | 🟡 not tested in UI (unit test only) |
| Groups (smart: renewal due, multi-branch, old leads…) | ✅ | 🟡 not tested in UI |
| Campaigns / follow-up scheduler | ✅ | 🟡 not tested (no WhatsApp linked yet) |
| WhatsApp QR mode (wa-bridge) | ✅ | 🐞 **broken — WhatsApp rejects the connection (code 405), no QR shown. See bug 0.** |
| WhatsApp Cloud API (Meta) | ✅ | 🟡 not tested (needs Meta account + public HTTPS URL) |
| Inbox (live chats, take over / resume AI) | ✅ | 🟡 not tested |
| Leads (assign, status, call-back) | ✅ | 🟡 not tested |
| Dashboard numbers | ✅ | 🟡 page loads; numbers not checked with real data |
| Backend unit tests | ✅ | ✅ 26 / 26 passing |

---

## 2. Verified so far

- `docker compose up --build` builds and runs all 6 services.
- Admin login (`admin@example.com`) through the panel at http://localhost:8080.
- Settings → API keys: key stored **encrypted**, only last 4 chars shown, Clear works, Test AI returns `OK`.
- Settings → Model: free-text model + **Load models from provider** lists the key's real models.
- Knowledge base with `samples/sample_pricelist.txt` (indexed, 2 chunks):
  - "What is the price of POS System?" → ₹999/month, ₹9,999/year ✅
  - Malayalam price question → correct answer **in Malayalam**, no handover ✅
  - "Do you sell laptops?" → refuses to invent, hands over ✅
  - "Free demo?" → answers from FAQ, tag `demo_requested`, hands over ✅
  - "price kurakkamo? any discount?" → hands over ✅
- Worker runs the hourly campaign check (`evaluate_campaigns` succeeded).

---

## 3. To test next (in this order)

1. **Contacts** — import `samples/sample_contacts.csv` (or real file), check mapping, check +91 phone cleanup & duplicates.
2. **Groups** — create "Renewal due", "Old leads", "Multi-branch"; confirm counts look right.
3. **Salesperson** — add one with WhatsApp number; log in as them (private window); confirm they only see their own leads/chats.
4. **WhatsApp QR** — Settings → Show QR → scan with a **test number** (not the main business number).
5. **End-to-end chat** — from a 2nd phone message the linked number:
   - normal question → AI replies, tag shows in Inbox
   - "demo venam" → AI pauses, lead appears in Leads, salesperson gets 🔔 WhatsApp alert
   - reply from Inbox → AI stays paused; **Resume AI** → AI answers again
   - "STOP" → contact marked opted-out, gets no more campaigns
6. **Campaign** — make a 2-contact test group (your own numbers), create campaign, **Run now**; check delays, message text placeholders `{name}`, Dashboard counts.
7. **Other AI providers** — add Claude / OpenAI key, Test AI, ask the same KB questions.
8. **Real documents** — upload actual brochures, comparison PDF, price list, FAQ; re-run the test questions.

---

## 4. Known bugs / risks (fix before going live)

| # | Issue | Impact | Priority |
|---|---|---|---|
| 🐞0 | **QR linking does not work.** `wa-bridge` logs show `Connection closed. code= 405` in a loop, so no QR is ever generated. Cause: Baileys `6.7.9` (pinned in `wa-bridge/package.json`) is too old — WhatsApp now refuses its protocol. **Fix plan:** upgrade Baileys to `6.7.24` (maintained legacy line, same API — try first) or `7.x` (latest `7.1.0`; ESM-only, so `index.js` must become ESM / use `import()`; also handles `@lid` senders, see bug 3). Test each with a small script that only checks "QR produced vs 405" before changing the bridge, then rebuild `wa-bridge`, delete the `wa_session` volume, and re-scan. Testing was started on 2026-12-06 but stopped (Docker Hub timeouts on this PC) — do it on the new PC. | No WhatsApp in QR mode at all | **Critical** |
| 🐞1 | **Business-hours check uses container time (UTC), not IST.** `BUSINESS_HOUR_START/END = 9–20` currently means 14:30–01:30 IST. (`backend/app/scheduler/tasks.py` `_in_business_hours`) | Campaigns sent at wrong hours | **High** |
| 🐞2 | **Opt-out word "മതി" ("enough")** is used in normal sentences — may wrongly opt customers out. Also plain substring match ("stop" inside other words). (`backend/app/services.py` `OPT_OUT_WORDS`) | Customers silently stop getting messages | **High** |
| 🐞3 | **QR mode ignores `@lid` senders.** Newer WhatsApp sometimes sends messages from `…@lid` IDs; bridge only accepts `@s.whatsapp.net`. (`wa-bridge/index.js`) | Some customers' messages never reach the AI | High — check during QR test |
| 🐞4 | **Embedding model loaded twice** (api for Test box + worker). ~2.5 GB each. On this PC (7.4 GB RAM, Docker 3.5 GB) a process can be killed. Fix planned: send Test-box lookup through the worker. | Crash under load on low-RAM PC | Medium (on hold; less important on the high-spec PC) |
| 🐞5 | **Port 8080 can stick after restarts** on Windows (stale relay). Workaround: `docker compose up -d --force-recreate web` | Panel not reachable | Low |
| ⚠️6 | No database migrations (tables created with `create_all`). Model/column changes need manual SQL (e.g. vector size change). Add Alembic before production. | Upgrades harder | Medium |
| ⚠️7 | QR mode = unofficial; WhatsApp can **ban the number** for bulk sending. Use Cloud API for real volume. | Number ban | Business decision |

---

## 5. Pending work — do next, in this order (on the high-spec PC)

1. **Fix QR linking (bug 0)** — upgrade Baileys, rebuild `wa-bridge`, `docker volume rm chatbot_wa_session`, re-scan QR with a test number.
2. **Fix business hours to use `TIMEZONE` (bug 1)** — in `_in_business_hours` use `datetime.now(ZoneInfo(settings.timezone))`. Add a unit test.
3. **Fix opt-out matching (bug 2)** — remove "മതി"; match opt-out only when the whole message is an opt-out phrase (e.g. "STOP", "unsubscribe", "വേണ്ട"), not a substring. Add tests.
4. **Handle `@lid` senders in the bridge (bug 3)** — accept `@lid` JIDs and map them to the phone number (`key.senderPn` / `remoteJidAlt`, or Baileys 7 LID mapping).
5. **Load the embedding model only in the worker (bug 4)** — have the Knowledge Base Test box run its search through a Celery task instead of loading the model in `api`.
6. **Full end-to-end test** — section 3 above (contacts → groups → salesperson → WhatsApp chat → handover → campaign → dashboard).
7. **Add Alembic migrations** (risk 6) before real customer data goes in.
8. **Go-live security checklist** — section 7.
9. Then the "not built yet" items below, by priority: static-group UI, follow-up steps, templates manager, send brochures (media), in-panel alerts, editable tags.

---

## 6. Not built yet (from the original plan / nice-to-have)

- ❌ Add/remove contacts to **static groups** from the UI (only smart groups can be created in UI).
- ❌ Campaign **follow-up steps** ("if no reply after N days, send message 2").
- ❌ Message templates manager for Cloud API (template name is typed on the campaign).
- ❌ In-panel notifications (handover alerts currently go to the salesperson's WhatsApp only).
- ❌ Per-campaign reply/conversion stats on the Dashboard; date-range charts.
- ❌ Sending images/PDF brochures over WhatsApp (`send_media`).
- ❌ Editable tag list in Settings (tags are fixed: interested, demo_requested, call_back_later, not_interested, complaint).
- ❌ Code protection / licence kill-switch — **deferred by decision**.

---

## 7. Before going live (security)

- [ ] Change `ADMIN_PASSWORD`, `SECRET_KEY`, `POSTGRES_PASSWORD`, `WA_BRIDGE_TOKEN`, `META_VERIFY_TOKEN` in `.env`.
- [ ] Note: API keys saved in the panel are encrypted with `SECRET_KEY` — **change SECRET_KEY first, then enter keys** (changing it later makes saved keys unreadable; just re-enter them).
- [ ] Put the panel behind HTTPS (domain + reverse proxy) — required anyway for the Meta webhook.
- [ ] Restrict CORS (currently `*`) and close port 8000 to the outside (only nginx 8080/443 needed).
- [ ] Set `META_APP_SECRET` so webhook signatures are verified.
- [ ] Database backups (`pg_dump`) on a schedule.

---

## 8. Moving to the high-spec PC

### What goes through git
All code, `docker-compose.yml`, `.env.example`, `samples/`, this file.

### What does NOT go through git (copy by hand or recreate)
| Item | Where it lives | What to do |
|---|---|---|
| `.env` (secrets) | project folder, git-ignored | Copy securely (USB / password manager), or create from `.env.example` |
| API keys entered in the panel | Postgres (encrypted with `SECRET_KEY`) | Simplest: **re-enter them** in Settings on the new PC |
| Contacts, groups, chats, leads | Postgres volume `pgdata` | Nothing important yet → start fresh. Later: `pg_dump` / restore |
| Uploaded KB documents | volume `uploads` | Re-upload on the new PC (only the sample so far) |
| Embedding model (2.2 GB) | volume `models` | Downloads again automatically on first index |
| WhatsApp QR session | volume `wa_session` | Re-scan the QR on the new PC |

### Steps on the new PC
1. Install **Docker Desktop** and **Git**.
2. `git clone <repo-url>` and `cd` into it.
3. Copy `.env` in (or `copy .env.example .env` and fill it in).
4. `docker compose up -d --build`
5. Open http://localhost:8080 → log in → Settings → enter API key → Test AI.
6. Knowledge Base → upload documents → Test a question.
7. Continue with section 5 (pending work), then section 3 (testing).

Recommended for the new PC: **16 GB RAM** or more; give Docker at least 8 GB.

---

## 9. Useful commands

```powershell
docker compose up -d --build              # build + start everything
docker compose ps                         # status of all containers
docker compose logs -f worker             # follow logs (api / worker / wa-bridge / web)
docker compose exec api pytest -q         # run backend tests
docker compose exec api python seed.py    # load demo contacts + groups
docker compose up -d --force-recreate web # fix panel not loading on :8080
docker compose down                       # stop (data is kept in volumes)
```
