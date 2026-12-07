import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "./api";

const ICON = { handover: "🔥", assigned: "👤", callback: "⏰", info: "ℹ️" };
const POLL_MS = 15000;

function ago(iso) {
  if (!iso) return "";
  const s = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
}

/** Sidebar bell: unread count, list of alerts, optional desktop pop-ups. */
export default function Bell() {
  const [data, setData] = useState({ unread: 0, items: [] });
  const [open, setOpen] = useState(false);
  const [perm, setPerm] = useState(typeof Notification !== "undefined" ? Notification.permission : "unsupported");
  const lastSeen = useRef(null);
  const nav = useNavigate();

  function load() {
    api.get("/notifications").then((d) => {
      // desktop pop-up for alerts that arrived since the last poll
      const newest = d.items[0]?.id || 0;
      if (lastSeen.current !== null && perm === "granted") {
        d.items.filter((n) => n.id > lastSeen.current && !n.read).slice(0, 3).forEach((n) => {
          try { new Notification(n.title, { body: n.body || "", tag: `n${n.id}` }); } catch { /* ignore */ }
        });
      }
      lastSeen.current = Math.max(lastSeen.current || 0, newest);
      setData(d);
    }).catch(() => {});
  }
  useEffect(() => {
    load();
    const t = setInterval(load, POLL_MS);
    return () => clearInterval(t);
  }, [perm]);
  useEffect(() => {
    const base = "Sales AI";
    document.title = data.unread ? `(${data.unread}) ${base}` : base;
  }, [data.unread]);

  async function openItem(n) {
    if (!n.read) await api.post(`/notifications/${n.id}/read`).catch(() => {});
    setOpen(false);
    load();
    if (n.link) nav(n.link);
  }
  async function readAll() { await api.post("/notifications/read-all"); load(); }
  async function enableDesktop() { setPerm(await Notification.requestPermission()); }

  return (
    <div className="relative">
      <button onClick={() => setOpen((o) => !o)}
        className="w-full flex items-center justify-between px-3 py-2 rounded text-sm hover:bg-slate-800">
        <span>🔔 Alerts</span>
        {data.unread > 0 && <span className="bg-red-500 text-white text-xs rounded-full px-2 py-0.5">{data.unread}</span>}
      </button>
      {open && (
        <div className="absolute left-full top-0 ml-2 w-80 max-h-[70vh] overflow-auto bg-white text-slate-800 rounded-lg shadow-xl border z-50">
          <div className="flex items-center justify-between px-3 py-2 border-b">
            <span className="font-semibold text-sm">Alerts</span>
            <div className="flex gap-3 text-xs">
              {perm === "default" && <button className="text-emerald-700 underline" onClick={enableDesktop}>Desktop pop-ups</button>}
              {data.unread > 0 && <button className="text-slate-500 underline" onClick={readAll}>Mark all read</button>}
            </div>
          </div>
          {data.items.length === 0 && <p className="p-4 text-sm text-slate-400">No alerts yet.</p>}
          {data.items.map((n) => (
            <button key={n.id} onClick={() => openItem(n)}
              className={`w-full text-left px-3 py-2 border-b last:border-0 hover:bg-slate-50 ${n.read ? "opacity-60" : "bg-emerald-50/50"}`}>
              <div className="text-sm font-medium">{ICON[n.kind] || "🔔"} {n.title}</div>
              {n.body && <div className="text-xs text-slate-500 truncate">{n.body}</div>}
              <div className="text-[10px] text-slate-400 mt-0.5">{ago(n.created_at)}</div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
