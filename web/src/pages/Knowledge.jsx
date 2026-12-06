import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Badge } from "../ui.jsx";

function statusColor(s) {
  return { indexed: "green", error: "red", indexing: "amber", pending: "slate" }[s] || "slate";
}

export default function Knowledge() {
  const [docs, setDocs] = useState([]);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();

  function load() {
    api.get("/kb/documents").then(setDocs).catch((e) => alert(e.message));
  }
  useEffect(() => {
    load();
    const t = setInterval(load, 5000); // poll so "indexing → indexed" updates
    return () => clearInterval(t);
  }, []);

  async function upload(e) {
    const file = e.target.files[0];
    if (!file) return;
    try {
      await api.upload("/kb/documents", file);
      fileRef.current.value = "";
      load();
    } catch (e) {
      alert(e.message);
    }
  }
  async function reindex(id) { await api.post(`/kb/documents/${id}/reindex`); load(); }
  async function toggle(d) { await api.patch(`/kb/documents/${d.id}/enabled?enabled=${!d.enabled}`); load(); }
  async function del(id) { if (confirm("Delete this document?")) { await api.del(`/kb/documents/${id}`); load(); } }

  async function ask() {
    if (!question.trim()) return;
    setBusy(true);
    setAnswer(null);
    try {
      setAnswer(await api.post("/kb/test", { question }));
    } catch (e) {
      alert(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Page title="Knowledge Base" actions={<Btn onClick={() => fileRef.current?.click()}>Upload document</Btn>}>
      <input ref={fileRef} type="file" accept=".pdf,.docx,.xlsx,.txt,.csv,.md" onChange={upload} className="hidden" />
      <p className="text-sm text-slate-500 mb-4">Upload brochures, price lists, comparison PDFs and FAQs. The AI answers only from these documents.</p>

      <Card className="mb-6">
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">File</th><th className="p-3">Status</th><th className="p-3">Chunks</th><th className="p-3">Enabled</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.id} className="border-t">
                <td className="p-3">{d.filename}</td>
                <td className="p-3"><Badge color={statusColor(d.status)}>{d.status}</Badge>{d.error && <div className="text-xs text-red-500 mt-1">{d.error}</div>}</td>
                <td className="p-3">{d.chunk_count}</td>
                <td className="p-3"><input type="checkbox" checked={d.enabled} onChange={() => toggle(d)} /></td>
                <td className="p-3 text-right space-x-2">
                  <Btn variant="ghost" onClick={() => reindex(d.id)}>Re-index</Btn>
                  <Btn variant="danger" onClick={() => del(d.id)}>Delete</Btn>
                </td>
              </tr>
            ))}
            {docs.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="5">No documents yet.</td></tr>}
          </tbody>
        </table>
      </Card>

      <Card className="p-4">
        <h2 className="font-semibold mb-2">Test a question</h2>
        <p className="text-xs text-slate-400 mb-3">Ask in Malayalam or English. See the answer and which passages it used.</p>
        <div className="flex gap-2">
          <Input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="e.g. വില എത്രയാണ്? / What is the price?" onKeyDown={(e) => e.key === "Enter" && ask()} />
          <Btn onClick={ask} disabled={busy}>{busy ? "Asking…" : "Ask"}</Btn>
        </div>
        {answer && (
          <div className="mt-4 space-y-3">
            <div className="bg-emerald-50 border border-emerald-200 rounded p-3">
              <div className="text-xs text-slate-500 mb-1">Answer ({answer.language}){answer.handover && " · would hand over to a human"}</div>
              <div className="whitespace-pre-wrap">{answer.reply}</div>
            </div>
            <details>
              <summary className="cursor-pointer text-sm text-slate-500">Passages used ({answer.passages.length})</summary>
              <div className="mt-2 space-y-2">
                {answer.passages.map((p, i) => (
                  <div key={i} className="text-xs bg-slate-50 border rounded p-2">
                    <div className="text-slate-400 mb-1">{p.source} · score {p.score}</div>
                    <div className="whitespace-pre-wrap">{p.text}</div>
                  </div>
                ))}
              </div>
            </details>
          </div>
        )}
      </Card>
    </Page>
  );
}
