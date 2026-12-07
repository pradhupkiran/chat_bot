/**
 * wa-bridge — links a normal WhatsApp number by QR (Baileys) and bridges
 * messages to/from the Python backend.
 *
 *   GET  /status  -> { connected, user }            (needs x-bridge-token)
 *   GET  /qr      -> { qr: <dataURL|null>, connected }
 *   POST /send    -> { id }        body: { jid, text, media?: { data: base64, mimetype, filename } }
 *   POST /logout  -> { ok }
 *
 * Incoming messages are POSTed to  BACKEND_URL + /api/webhooks/bridge
 * with header x-bridge-token.
 *
 * Baileys 7.x is ESM-only, so this file is an ES module.
 */
import fs from "node:fs";
import express from "express";
import axios from "axios";
import QRCode from "qrcode";
import pino from "pino";
import makeWASocket, {
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
  jidNormalizedUser,
  isLidUser,
  isPnUser,
} from "@whiskeysockets/baileys";

const PORT = process.env.PORT || 3001;
const TOKEN = process.env.WA_BRIDGE_TOKEN || "change_me_bridge_token";
const BACKEND_URL = process.env.BACKEND_URL || "http://api:8000";
const SESSION_DIR = process.env.SESSION_DIR || "/app/wa-session";

const logger = pino({ level: "warn" });

let sock = null;
let latestQR = null; // raw qr string
let connected = false;
let meUser = null;
let restartTimer = null;

function scheduleStart(ms) {
  if (restartTimer) clearTimeout(restartTimer);
  restartTimer = setTimeout(() => {
    restartTimer = null;
    start().catch((e) => console.error("restart error:", e));
  }, ms);
}

/** Delete the saved login so the next start() shows a fresh QR. */
function clearSession() {
  try {
    for (const f of fs.readdirSync(SESSION_DIR)) {
      fs.rmSync(`${SESSION_DIR}/${f}`, { recursive: true, force: true });
    }
  } catch (e) {
    /* dir may not exist yet */
  }
}

async function getWaVersion() {
  // Baileys 7 ships a recent WA version; fetching the latest is a bonus.
  // If the fetch fails it falls back to the bundled one (never a stale 6.x one,
  // which is what made WhatsApp reject us with code 405).
  try {
    const { version, isLatest } = await fetchLatestBaileysVersion();
    console.log("WA web version", version.join("."), isLatest ? "(latest)" : "(bundled fallback)");
    return version;
  } catch (e) {
    return undefined; // let Baileys use its default
  }
}

/** Phone number (digits only) for an incoming message, or null. */
async function senderPhone(msg) {
  const key = msg.key || {};
  const jid = key.remoteJid || "";
  if (isPnUser(jid)) return jidNormalizedUser(jid).split("@")[0];
  if (!isLidUser(jid)) return null; // group / status / broadcast / newsletter

  // @lid sender: WhatsApp hides the number behind a "linked id". Map it back.
  const alt = key.remoteJidAlt || key.senderPn || "";
  if (isPnUser(alt)) return jidNormalizedUser(alt).split("@")[0];
  try {
    const pn = await sock.signalRepository.lidMapping.getPNForLID(jid);
    if (pn) return jidNormalizedUser(pn).split("@")[0];
  } catch (e) {
    console.error("lid lookup failed:", e.message);
  }
  console.warn("could not map", jid, "to a phone number — message not forwarded");
  return null;
}

async function start() {
  const { state, saveCreds } = await useMultiFileAuthState(SESSION_DIR);
  const version = await getWaVersion();

  sock = makeWASocket({
    ...(version ? { version } : {}),
    auth: state,
    logger,
    markOnlineOnConnect: false,
  });

  sock.ev.on("creds.update", saveCreds);

  sock.ev.on("connection.update", (update) => {
    const { connection, lastDisconnect, qr } = update;
    if (qr) {
      latestQR = qr;
      connected = false;
    }
    if (connection === "open") {
      connected = true;
      latestQR = null;
      meUser = sock.user;
      console.log("WhatsApp connected as", sock.user && sock.user.id);
    }
    if (connection === "close") {
      connected = false;
      const code = lastDisconnect?.error?.output?.statusCode;
      const loggedOut = code === DisconnectReason.loggedOut;
      console.log("Connection closed. code=", code, loggedOut ? "(logged out)" : "");
      if (code === 405) {
        console.warn("WhatsApp rejected the client version (405). Upgrade Baileys.");
      }
      if (loggedOut) {
        // unlinked from the phone: wipe the dead session and show a new QR
        meUser = null;
        latestQR = null;
        clearSession();
        scheduleStart(1500);
      } else {
        scheduleStart(3000);
      }
    }
  });

  sock.ev.on("messages.upsert", async (m) => {
    if (m.type !== "notify") return;
    for (const msg of m.messages) {
      try {
        if (!msg.message || msg.key.fromMe) continue;
        const text =
          msg.message.conversation ||
          msg.message.extendedTextMessage?.text ||
          msg.message.imageMessage?.caption ||
          "";
        if (!text) continue;
        const phone = await senderPhone(msg);
        if (!phone) continue;
        const name = msg.pushName || "";
        await axios
          .post(
            `${BACKEND_URL}/api/webhooks/bridge`,
            { from: phone, text, id: msg.key.id, name },
            { headers: { "x-bridge-token": TOKEN }, timeout: 15000 }
          )
          .catch((e) => console.error("forward failed:", e.message));
      } catch (e) {
        console.error("inbound handling error:", e.message);
      }
    }
  });
}

// ---------------- HTTP API ----------------
const app = express();
app.use(express.json({ limit: "40mb" })); // files arrive base64-encoded (25 MB max file)

app.use((req, res, next) => {
  if (req.headers["x-bridge-token"] !== TOKEN) {
    return res.status(403).json({ error: "bad token" });
  }
  next();
});

app.get("/status", (req, res) => {
  res.json({ connected, user: meUser ? meUser.id : null });
});

app.get("/qr", async (req, res) => {
  if (connected) return res.json({ qr: null, connected: true });
  if (!latestQR) return res.json({ qr: null, connected: false });
  try {
    const dataUrl = await QRCode.toDataURL(latestQR);
    res.json({ qr: dataUrl, connected: false });
  } catch (e) {
    res.json({ qr: null, error: e.message });
  }
});

app.post("/send", async (req, res) => {
  const { jid, text, media } = req.body || {};
  if (!sock || !connected) return res.status(409).json({ error: "not connected" });
  if (!jid || (!text && !media)) return res.status(400).json({ error: "jid and text or media required" });
  try {
    let content = { text };
    if (media) {
      // { data: base64, mimetype, filename } — images show inline, the rest as a document
      const buf = Buffer.from(media.data || "", "base64");
      if (!buf.length) return res.status(400).json({ error: "empty media" });
      const caption = text || undefined;
      content = (media.mimetype || "").startsWith("image/")
        ? { image: buf, mimetype: media.mimetype, caption }
        : { document: buf, mimetype: media.mimetype || "application/octet-stream", fileName: media.filename || "file", caption };
    }
    const sent = await sock.sendMessage(jid, content);
    res.json({ id: sent.key.id });
  } catch (e) {
    res.status(500).json({ error: e.message });
  }
});

app.post("/logout", async (req, res) => {
  try {
    if (sock) await sock.logout();
  } catch (e) {
    /* ignore */
  }
  connected = false;
  meUser = null;
  latestQR = null;
  clearSession();
  res.json({ ok: true });
  scheduleStart(1500);
});

app.listen(PORT, () => console.log(`wa-bridge listening on ${PORT}`));
start().catch((e) => console.error("startup error:", e));
