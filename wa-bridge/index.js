/**
 * wa-bridge — links a normal WhatsApp number by QR (Baileys) and bridges
 * messages to/from the Python backend.
 *
 *   GET  /status  -> { connected, user }            (needs x-bridge-token)
 *   GET  /qr      -> { qr: <dataURL|null>, connected }
 *   POST /send    -> { id }        body: { jid, text }
 *   POST /logout  -> { ok }
 *
 * Incoming messages are POSTed to  BACKEND_URL + /api/webhooks/bridge
 * with header x-bridge-token.
 */
const express = require("express");
const axios = require("axios");
const QRCode = require("qrcode");
const pino = require("pino");
const {
  default: makeWASocket,
  useMultiFileAuthState,
  DisconnectReason,
  fetchLatestBaileysVersion,
} = require("@whiskeysockets/baileys");

const PORT = process.env.PORT || 3001;
const TOKEN = process.env.WA_BRIDGE_TOKEN || "change_me_bridge_token";
const BACKEND_URL = process.env.BACKEND_URL || "http://api:8000";
const SESSION_DIR = process.env.SESSION_DIR || "/app/wa-session";

const logger = pino({ level: "warn" });

let sock = null;
let latestQR = null; // raw qr string
let connected = false;
let meUser = null;

async function start() {
  const { state, saveCreds } = await useMultiFileAuthState(SESSION_DIR);
  const { version } = await fetchLatestBaileysVersion();

  sock = makeWASocket({
    version,
    auth: state,
    logger,
    printQRInTerminal: false,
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
      const code =
        lastDisconnect &&
        lastDisconnect.error &&
        lastDisconnect.error.output &&
        lastDisconnect.error.output.statusCode;
      const loggedOut = code === DisconnectReason.loggedOut;
      console.log("Connection closed. code=", code, "reconnect=", !loggedOut);
      if (!loggedOut) setTimeout(start, 3000);
    }
  });

  sock.ev.on("messages.upsert", async (m) => {
    if (m.type !== "notify") return;
    for (const msg of m.messages) {
      try {
        if (!msg.message || msg.key.fromMe) continue;
        const jid = msg.key.remoteJid || "";
        if (!jid.endsWith("@s.whatsapp.net")) continue; // skip groups/status/broadcast
        const text =
          msg.message.conversation ||
          (msg.message.extendedTextMessage && msg.message.extendedTextMessage.text) ||
          (msg.message.imageMessage && msg.message.imageMessage.caption) ||
          "";
        if (!text) continue;
        const phone = jid.split("@")[0];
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
app.use(express.json());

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
  const { jid, text } = req.body || {};
  if (!sock || !connected) return res.status(409).json({ error: "not connected" });
  if (!jid || !text) return res.status(400).json({ error: "jid and text required" });
  try {
    const sent = await sock.sendMessage(jid, { text });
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
  res.json({ ok: true });
  setTimeout(start, 1500);
});

app.listen(PORT, () => console.log(`wa-bridge listening on ${PORT}`));
start().catch((e) => console.error("startup error:", e));
