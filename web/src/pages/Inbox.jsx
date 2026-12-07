import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Page, Card, Btn, Input, Badge, useTags, tagInfo } from "../ui.jsx";

function AttachPanel({ convId, onSent, onClose }) {
  const [docs, setDocs] = useState([]);
  const [docId, setDocId] = useState("");
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();
  useEffect(() => { api.get("/inbox/documents").then(setDocs).catch(() => {}); }, []);

  async function done(promise) {
    setBusy(true);
    try {
      const m = await promise;
      if (m.status === "failed") alert(`Not sent: ${m.error || "WhatsApp error"}`);
      onSent();
      onClose();
    } catch (e) { alert(e.message); } finally { setBusy(false); }
  }
  function sendDoc() {
    if (!docId) return alert("Pick a document");
    done(api.post(`/inbox/conversations/${convId}/send-document`, { document_id: Number(docId), caption }));
  }
  function sendUpload(e) {
    const file = e.target.files[0];
    if (file) done(api.upload(`/inbox/conversations/${convId}/send-file`, file, { caption }));
  }

  return (
    <div className="p-3 border-t bg-slate-50 space-y-2">
      <div className="flex gap-2 items-center">
        <select className="border rounded text-sm px-2 py-1.5 flex-1 bg-white" value={docId} onChange={(e) => setDocId(e.target.value)}>
          <option value="">— a knowledge-base file (brochure, price list…) —</option>
          {docs.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
        </select>
        <Btn onClick={sendDoc} disabled={busy}>Send file</Btn>
      </div>
      <div className="flex gap-2 items-center">
        <Input value={caption} onChange={(e) => setCaption(e.target.value)} placeholder="Caption (optional)" />
        <input ref={fileRef} type="file" accept=".pdf,.doc,.docx,.xls,.xlsx,.pptx,.jpg,.jpeg,.png,.webp" className="hidden" onChange={sendUpload} />
        <Btn variant="ghost" onClick={() => fileRef.current?.click()} disabled={busy} className="whitespace-nowrap">Upload from computer</Btn>
        <Btn variant="ghost" onClick={onClose}>Cancel</Btn>
      </div>
      <p className="text-[11px] text-slate-400">PDF, Word, Excel or JPG/PNG. Sending a file pauses the AI for this chat, like a typed reply.</p>
    </div>
  );
}

export default function Inbox({ user }) {
  const [convs, setConvs] = useState([]);
  const [params] = useSearchParams();
  const [sel, setSel] = useState(params.get("c") ? Number(params.get("c")) : null);
  const [thread, setThread] = useState(null);
  const [text, setText] = useState("");
  const [users, setUsers] = useState([]);
  const bottomRef = useRef();
  const tags = useTags();
  const [attach, setAttach] = useState(false);

  function loadConvs() {
    api.get("/inbox/conversations").then(setConvs).catch((e) => alert(e.message));
  }
  function loadThread(id) {
    api.get(`/inbox/conversations/${id}/messages`).then(setThread).catch((e) => alert(e.message));
  }
  useEffect(() => {
    loadConvs();
    if (user.role === "admin") api.get("/users").then(setUsers).catch(() => {});
    const t = setInterval(loadConvs, 6000);
    return () => clearInterval(t);
  }, []);
  useEffect(() => {  // opening an alert link (/inbox?c=12) while already on the Inbox
    if (params.get("c")) setSel(Number(params.get("c")));
  }, [params]);
  useEffect(() => {
    if (!sel) return;
    loadThread(sel);
    const t = setInterval(() => loadThread(sel), 5000);
    return () => clearInterval(t);
  }, [sel]);
  useEffect(() => { bottomRef.current?.scrollIntoView(); }, [thread]);

  async function send() {
    if (!text.trim()) return;
    await api.post(`/inbox/conversations/${sel}/send`, { text });
    setText("");
    loadThread(sel);
  }
  async function pause() { await api.post(`/inbox/conversations/${sel}/pause`); loadThread(sel); }
  async function resume() { await api.post(`/inbox/conversations/${sel}/resume`); loadThread(sel); }
  async function assign(uid) { await api.post(`/inbox/conversations/${sel}/assign`, { assigned_user_id: uid ? Number(uid) : null }); loadThread(sel); }

  const conv = thread?.conversation;

  return (
    <Page title="Inbox">
      <div className="grid grid-cols-3 gap-4" style={{ height: "calc(100vh - 140px)" }}>
        <Card className="overflow-auto">
          {convs.map((c) => (
            <div key={c.id} onClick={() => setSel(c.id)}
              className={`p-3 border-b cursor-pointer ${sel === c.id ? "bg-emerald-50" : "hover:bg-slate-50"}`}>
              <div className="flex justify-between">
                <span className="font-medium text-sm">{c.contact?.name || c.contact?.phone}</span>
                {!c.ai_paused ? <Badge color="green">AI</Badge> : <Badge color="amber">Human</Badge>}
              </div>
              <div className="text-xs text-slate-500 truncate">{c.last_message}</div>
            </div>
          ))}
          {convs.length === 0 && <div className="p-6 text-center text-slate-400 text-sm">No conversations yet.</div>}
        </Card>

        <Card className="col-span-2 flex flex-col">
          {!conv && <div className="flex-1 flex items-center justify-center text-slate-400">Select a conversation</div>}
          {conv && (
            <>
              <div className="p-3 border-b flex items-center justify-between">
                <div>
                  <div className="font-medium">{conv.contact?.name || conv.contact?.phone}</div>
                  <div className="text-xs text-slate-500">{conv.contact?.phone} · {conv.contact?.city}</div>
                </div>
                <div className="flex items-center gap-2">
                  {user.role === "admin" && (
                    <select className="border rounded text-xs px-2 py-1" value={conv.assigned_user_id || ""} onChange={(e) => assign(e.target.value)}>
                      <option value="">Unassigned</option>
                      {users.map((u) => <option key={u.id} value={u.id}>{u.name || u.email}</option>)}
                    </select>
                  )}
                  {conv.ai_paused
                    ? <Btn onClick={resume}>Resume AI</Btn>
                    : <Btn variant="ghost" onClick={pause}>Take over</Btn>}
                </div>
              </div>

              <div className="flex-1 overflow-auto p-4 space-y-2 bg-slate-50">
                {thread.messages.map((m) => (
                  <div key={m.id} className={`flex ${m.direction === "out" ? "justify-end" : "justify-start"}`}>
                    <div className={`max-w-[70%] rounded-lg px-3 py-2 text-sm ${m.direction === "out" ? "bg-emerald-600 text-white" : "bg-white border"}`}>
                      {m.file && (
                        <button onClick={() => api.download(`/inbox/messages/${m.id}/file`, m.file.filename).catch((e) => alert(e.message))}
                          className={`block underline text-left ${m.direction === "out" ? "text-white" : "text-emerald-700"}`}>
                          📎 {m.file.filename}
                        </button>
                      )}
                      {(!m.file || m.body !== `📎 ${m.file.filename}`) && <div className="whitespace-pre-wrap">{m.body}</div>}
                      {m.status === "failed" && <div className="text-[11px] mt-1 bg-red-100 text-red-700 rounded px-1">not sent{m.error ? `: ${m.error}` : ""}</div>}
                      <div className={`text-[10px] mt-1 ${m.direction === "out" ? "text-emerald-100" : "text-slate-400"}`}>
                        {m.sent_by || m.direction}{m.tag && ` · ${tagInfo(tags, m.tag).label}`}
                      </div>
                    </div>
                  </div>
                ))}
                <div ref={bottomRef} />
              </div>

              {attach && <AttachPanel convId={sel} onSent={() => loadThread(sel)} onClose={() => setAttach(false)} />}
              <div className="p-3 border-t flex gap-2">
                <Btn variant="ghost" onClick={() => setAttach((a) => !a)} title="Send a brochure or file">📎</Btn>
                <Input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === "Enter" && send()} placeholder="Type a reply… (this pauses the AI)" />
                <Btn onClick={send}>Send</Btn>
              </div>
            </>
          )}
        </Card>
      </div>
    </Page>
  );
}
