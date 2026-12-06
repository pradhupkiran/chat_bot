# WhatsApp Sales Follow-up AI Agent

An AI sales assistant for WhatsApp that imports your customer lists, groups them,
sends scheduled follow-ups (renewals, offers, demo chasers), answers questions in
**Malayalam & English using only your uploaded documents**, hands hot leads to your
sales team, tags every reply, and shows it all on a control panel.

Everything runs with **Docker** — nothing else to install.

---

## 1. What's inside

| Service | What it does |
|---|---|
| `db` | Postgres 16 + pgvector (all data + document embeddings) |
| `redis` | Job queue for the worker |
| `api` | FastAPI backend (REST API, auth, webhooks) — http://localhost:8000 |
| `worker` | Celery worker + beat (AI replies, indexing, scheduled campaigns) |
| `wa-bridge` | Node/Baileys service for QR-linked WhatsApp (QR mode only) |
| `web` | React control panel — **http://localhost:8080** |

---

## 2. First-time setup

```powershell
copy .env.example .env
```

Open `.env` and set at least:

- `SECRET_KEY` — a long random string (`python -c "import secrets;print(secrets.token_urlsafe(48))"`)
- `POSTGRES_PASSWORD` and update the same password inside `DATABASE_URL`
- `ADMIN_EMAIL` / `ADMIN_PASSWORD` — your first admin login
- `WA_BRIDGE_TOKEN` — any random string (shared secret for the QR bridge)
- Your AI key — e.g. `ANTHROPIC_API_KEY=...` (you can also enter this later in the panel)

> `.env` holds all secrets and is git-ignored — never commit it.

Then build and start everything:

```powershell
docker compose up --build
```

First boot downloads the local embedding model (a few hundred MB) the first time a
document is indexed — this is cached afterwards.

Open the panel at **http://localhost:8080** and log in with your `ADMIN_EMAIL` / `ADMIN_PASSWORD`.

### Optional: load demo data

```powershell
docker compose exec api python seed.py
```

This adds a few sample contacts and smart groups. A sample contact file and a sample
price-list document are in the `samples/` folder for testing import and the knowledge base.

---

## 3. Using it

1. **Settings** — pick the AI provider (Claude / Gemini / GPT) and model, paste the API key.
   Choose the WhatsApp mode.
2. **Connect WhatsApp**
   - *QR mode* (quick test): Settings → WhatsApp → **Show QR to link**, scan it from
     WhatsApp → Linked devices. ⚠ Linking a normal number for bulk sending can get it
     banned — use the Cloud API for real volume.
   - *Cloud API* (official): set the Phone number ID + access token, and point your Meta
     webhook to `https://YOUR-DOMAIN/webhooks/meta` with the verify token from `.env`.
3. **Contacts** — Import an Excel/CSV, map the columns, import.
4. **Groups** — Create smart groups (renewal due, multi-branch, old leads, demo-not-purchased…).
5. **Knowledge Base** — Upload brochures / price list / FAQ. Use **Test a question** to
   confirm the AI answers only from your documents (in Malayalam or English).
6. **Campaigns** — Create a follow-up: pick a group, choose when (a date, N months after
   purchase, or N days after a status), write the English + Malayalam message, **Run now**
   or let the scheduler send it.
7. **Inbox** — Live chats. The AI replies automatically; it hands over (and pauses) when a
   customer asks for a demo, price, a human, or complains. Click **Take over** to reply
   yourself, **Resume AI** to hand back.
8. **Leads** — Hot responses first; assign to a salesperson, set status and call-back date.
9. **Dashboard** — Messages sent, replies, reply rate, hot leads, demos, sales.

Salespeople get their own login (Admin → Salespeople) and see only the leads and chats
assigned to them. Add their WhatsApp number to get a 🔔 alert on handover.

---

## 4. How the AI stays accurate

- Documents are chunked and embedded with a **local multilingual model**
  (`intfloat/multilingual-e5-small`, handles Malayalam) stored in pgvector.
- On each message the top matching passages are given to the model with a strict prompt:
  **answer only from these passages**; if the answer isn't there, don't guess — hand over
  to a human. This stops invented features or prices.

---

## 5. Running tests

```powershell
docker compose exec api pytest -q
```

These cover phone normalisation, date parsing, chunking, language detection, the agent's
JSON parsing, import preview, and smart-group rule building.

---

## 6. Notes & limits

- **QR mode ban risk:** Baileys links a normal number; WhatsApp may ban numbers used for
  bulk messaging. The sender adds random delays, a daily cap and business-hours limits
  (see `.env`), but the **official Cloud API is the safe choice for scale**.
- **Cloud API 24-hour rule:** outside 24 hours since the customer's last message you must
  send an approved **template**; set the template name on the campaign.
- **Timezone / business hours** for sending are in `.env` (`TIMEZONE`, `BUSINESS_HOUR_*`).
- **Code protection / licence kill-switch** was intentionally deferred. Secrets already
  live only in `.env` (git-ignored). When you want it, we can add a separate licence
  server with per-install activation and a remote disable switch.

---

## 7. Project layout

```
backend/   FastAPI app, Celery worker, RAG, agent, WhatsApp + LLM providers, tests
wa-bridge/ Node Baileys QR bridge
web/       React + Vite + Tailwind control panel (served by nginx)
samples/   sample contact CSV + sample knowledge-base document
```
