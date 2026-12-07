# Project Status — WhatsApp Sales AI Agent

_Last updated: 2026-12-07 (on the high-spec PC)_

Legend: ✅ done & verified · 🟡 built, not yet tested · ❌ not built yet · 🐞 known bug

---

## 1. Summary

| Area | Built | Tested |
|---|---|---|
| Docker stack (db, redis, api, worker, wa-bridge, web) | ✅ | ✅ all 6 containers run |
| Login + admin/salesperson roles | ✅ | ✅ salesperson sees only own chats/leads; admin-only APIs now locked (was UI-only) |
| API keys from admin UI (encrypted) | ✅ | ✅ Gemini key saved + "Test AI connection" OK |
| AI provider switch (Claude / Gemini / GPT) + any model name | ✅ | 🟡 only **Gemini** tested (`gemini-2.5-flash`) |
| Knowledge base (upload → index → answer only from docs) | ✅ | ✅ English + Malayalam answers correct, no made-up answers |
| KB embedding providers (local / Gemini / OpenAI / custom server) | ✅ | 🟡 local switching + re-index verified live (1024 ↔ 384 dims); Gemini/OpenAI/custom only with mocked tests — need keys/a server |
| KB extraction providers (local / Gemini / Claude / GPT; PDFs + images) | ✅ | 🟡 routing + error messages verified live; real AI extraction needs a key |
| Handover rules (demo / discount / human / complaint) | ✅ | ✅ in Test box |
| Contact import (Excel/CSV + column mapping) | ✅ | ✅ via API: +91 cleanup, trunk-0, re-import updates (no duplicates) |
| Groups (smart + static) | ✅ | ✅ via API: smart counts correct; static add/remove works. UI clicks not yet tried |
| Campaigns / follow-up scheduler | ✅ | 🟡 not tested (no WhatsApp linked yet) |
| WhatsApp QR mode (wa-bridge) | ✅ | 🟡 **fixed** — QR now shown in Settings (Baileys 7.1.1). Needs a real phone scan |
| WhatsApp Cloud API (Meta) | ✅ | 🟡 not tested (needs Meta account + public HTTPS URL) |
| Inbox (live chats, take over / resume AI) | ✅ | 🟡 not tested |
| Leads (assign, status, call-back) | ✅ | 🟡 not tested |
| Dashboard numbers | ✅ | ✅ checked against test data (replies, hot leads, demos, sales, opted out, per salesperson) |
| Database migrations (Alembic) | ✅ | ✅ fresh DB + old create_all DB both upgrade; no schema drift |
| Daily DB backup (`backup` service) | ✅ | ✅ first dump written to `./backups` |
| Editable reply tags (Settings) | ✅ | ✅ live: add tag → used in the AI prompt; built-ins protected |
| In-panel alerts 🔔 (handover, assigned, call-back due) | ✅ | ✅ live: right people alerted, can't read others' alerts |
| Send brochures / files (Inbox 📎, campaign attachment, AI sends "shareable" files) | ✅ | 🟡 everything up to WhatsApp verified; real delivery needs a linked phone |
| Campaign follow-up steps + per-step sent / replied counts | ✅ | ✅ live through scheduler + worker (send itself needs a phone) |
| Cloud API templates page (create, submit, sync, field mapping) | ✅ | 🟡 Meta calls only with mocked tests — needs a Meta account |
| Backend unit tests | ✅ | ✅ 118 / 118 passing (incl. tests on a throwaway database) |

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

## 4. Known bugs / risks

| # | Issue | Status |
|---|---|---|
| 0 | QR linking failed with code 405 | ✅ **Fixed 2026-12-07.** Bridge moved to Baileys `7.1.1` (ESM, Node 22). Probe on this PC: 6.7.9, 6.7.24 and 7.1.1 all produce a QR when the latest WA version can be fetched, so the 405 on the old PC was most likely the version lookup failing (network) and 6.7.9 falling back to its stale built-in version. 7.1.1's built-in version is current, so it no longer depends on that lookup. Also: unlinking from the phone now wipes the dead session and shows a new QR (it used to stop reconnecting). |
| 1 | Business hours used UTC | ✅ Fixed. Hours, the daily cap's "today", renewal/`days_ago` groups and campaign dates all use `TIMEZONE` (IST). Tests added. |
| 2 | Opt-out "മതി" / substring match | ✅ Fixed (`backend/app/optout.py`). Opt-out only when the whole message is an opt-out phrase ("STOP", "unsubscribe", "വേണ്ട", "venda"…). Tests added. |
| 3 | `@lid` senders ignored | ✅ Fixed in code: `@lid` mapped to the phone via `remoteJidAlt` / Baileys LID store. Unmappable ones are logged ("could not map"). **Watch the wa-bridge log during the phone test.** |
| 4 | Embedding model loaded twice | ✅ Fixed. KB Test box search runs in the worker (`search_kb` task); api stays ~130 MB. |
| 5 | Port 8080 can stick after restarts (Windows) | Workaround: `docker compose up -d --force-recreate web` |
| 6 | No migrations | ✅ Alembic added (`backend/migrations`), runs on api start. See README §6. |
| 7 | QR mode = unofficial; number can be **banned** for bulk sending | Business decision — use Cloud API for volume |
| 8 | **New, fixed:** salespeople could call admin APIs directly (read all contacts, start campaigns, assign any chat to themselves, edit others' leads) — only the UI hid them | ✅ Fixed + tests |
| 9 | **New, fixed:** first embedding-model download hung forever (`hf-xet` client) | ✅ `HF_HUB_DISABLE_XET=1` in the backend image |

---

## 5. Pending work — next, in this order

Done on 2026-12-07: old items 1–5 (bugs 0–4), 7 (Alembic), the code parts of 8 (security), and all of 9
(static groups, follow-up steps, templates, brochures, in-panel alerts, editable tags).

1. **Enter an AI key** — Settings → API keys → Test AI (no key on this PC yet; KB Test box shows a clear error until then).
2. **Scan the QR** with a **test number** — Settings → Show QR. Then watch `docker compose logs -f wa-bridge` for `could not map` lines (bug 3).
3. **End-to-end chat test with phones** — section 3, step 5 (normal question, "demo venam" handover + 🔔 alert, Take over / Resume AI, "STOP").
   Also: Inbox 📎 → send the price list; tick **AI may send** on a brochure and ask "brochure ayakkamo?".
4. **Campaign test** — section 3, step 6 (2-contact static group with your own numbers → Run now).
   Add a follow-up with **0 days** to see it go out on the next hourly run; reply from one phone to check it stops.
5. **Other AI providers** and **real documents** — section 3, steps 7–8.
   With a key in place, also try Settings → Knowledge base: *Test embeddings* with Gemini/OpenAI,
   and upload a scanned PDF / photo of the price list with an AI extractor.
6. **Go-live security** — remaining items in section 7.
7. If you move to the Cloud API: set the Business Account ID, then Templates → Sync / create + Submit.

---

## 6. Not built yet (from the original plan / nice-to-have)

- ✅ Static groups from the UI: create on Groups; Contacts → tick → **Add to group**; Groups → View contacts → Remove. (Built 2026-12-07.)
- ✅ Campaign **follow-up steps** — Campaigns → Edit → + Add follow-up (N days, "only if no reply"). (2026-12-07)
- ✅ **Templates** page for the Cloud API — create + submit to Meta, Sync, choose fields for {{1}}, {{2}}. (2026-12-07)
- ✅ **In-panel alerts** — 🔔 in the sidebar: handovers, assignments, call-backs due (9:00 daily); optional desktop pop-ups. (2026-12-07)
- ✅ **Send brochures/images** — Inbox 📎, campaign attachment, AI sends files marked **AI may send**. (2026-12-07)
- ✅ **Editable reply tags** — Settings → Reply tags (label, colour, AI description, hand over, hot). (2026-12-07)
- 🟡 Per-campaign sent / replied counts are on the Campaigns page; Dashboard date-range charts not built.
- ❌ Customers' incoming photos/PDFs are not read yet (only text messages reach the AI).
- ❌ Code protection / licence kill-switch — **deferred by decision**.

---

## 7. Before going live (security)

- [x] `SECRET_KEY`, `POSTGRES_PASSWORD`, `WA_BRIDGE_TOKEN`, `META_VERIFY_TOKEN` — random values generated in this PC's `.env`.
- [ ] Change `ADMIN_PASSWORD` (still `admin12345`; the api logs a SECURITY warning until changed). `.env` only sets it on the *first* boot (admin already exists here), and the panel has no change-password screen yet. Change it through the API (`PATCH /api/users/1` with `{"password": "..."}`) and also update `.env` so the startup warning stops.
- [ ] Note: API keys saved in the panel are encrypted with `SECRET_KEY` — **change SECRET_KEY first, then enter keys** (changing it later makes saved keys unreadable; just re-enter them).
- [ ] Put the panel behind HTTPS (domain + reverse proxy) — required anyway for the Meta webhook.
- [x] CORS off by default (`CORS_ORIGINS` in `.env`); port 8000 bound to `127.0.0.1` only.
- [ ] Set `META_APP_SECRET` so webhook signatures are verified (verification code exists; api warns if Cloud mode is on without it).
- [x] Daily `pg_dump` by the `backup` service into `./backups` (14 days kept). Copy that folder off the PC regularly.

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
