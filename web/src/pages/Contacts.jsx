import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select } from "../ui.jsx";

const STATUSES = ["new_lead", "contacted", "called", "demo_taken", "purchased", "renewal_due", "not_interested", "old_lead"];

function ImportWizard({ onClose, onDone }) {
  const [preview, setPreview] = useState(null);
  const [mapping, setMapping] = useState({});
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();

  async function upload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setBusy(true);
    try {
      const p = await api.upload("/contacts/import/preview", file);
      setPreview(p);
      // auto-guess mapping by fuzzy name match
      const guess = {};
      p.fields.forEach((f) => {
        const col = p.columns.find((c) => c.toLowerCase().replace(/[^a-z]/g, "").includes(f.replace(/_/g, "").slice(0, 4)));
        if (col) guess[f] = col;
      });
      const phoneCol = p.columns.find((c) => /phone|mobile|number|contact/i.test(c));
      if (phoneCol) guess.phone = phoneCol;
      setMapping(guess);
    } catch (e) {
      alert(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function commit() {
    if (!mapping.phone) return alert("Please map the Phone column.");
    setBusy(true);
    try {
      const r = await api.post("/contacts/import/commit", { path: preview.path, mapping });
      setResult(r);
      onDone();
    } catch (e) {
      alert(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="p-5 mb-4">
      <div className="flex justify-between items-center mb-3">
        <h2 className="font-semibold">Import contacts (Excel / CSV)</h2>
        <Btn variant="ghost" onClick={onClose}>Close</Btn>
      </div>
      {!preview && (
        <input ref={fileRef} type="file" accept=".csv,.xlsx,.xls" onChange={upload} disabled={busy} />
      )}
      {preview && !result && (
        <div>
          <p className="text-sm text-slate-500 mb-3">{preview.rows} rows found. Map your columns to the right fields:</p>
          <div className="grid md:grid-cols-2 gap-3 mb-4">
            {preview.fields.map((f) => (
              <div key={f} className="flex items-center gap-2">
                <span className="w-40 text-sm capitalize">{f.replace(/_/g, " ")}{f === "phone" && <span className="text-red-500">*</span>}</span>
                <Select value={mapping[f] || ""} onChange={(e) => setMapping({ ...mapping, [f]: e.target.value })}>
                  <option value="">— skip —</option>
                  {preview.columns.map((c) => <option key={c} value={c}>{c}</option>)}
                </Select>
              </div>
            ))}
          </div>
          <Btn onClick={commit} disabled={busy}>{busy ? "Importing…" : "Import"}</Btn>
        </div>
      )}
      {result && (
        <div className="text-sm">
          <p className="text-emerald-700 font-medium">Done ✓</p>
          <p>Imported: {result.imported}, Updated: {result.updated}, Skipped: {result.skipped}</p>
          {result.errors?.length > 0 && (
            <details className="mt-2">
              <summary className="cursor-pointer">Skipped rows ({result.errors.length})</summary>
              <ul className="list-disc ml-5 text-slate-500">
                {result.errors.map((e, i) => <li key={i}>Row {e.row}: {e.reason}</li>)}
              </ul>
            </details>
          )}
        </div>
      )}
    </Card>
  );
}

export default function Contacts() {
  const [data, setData] = useState({ items: [], total: 0 });
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [showImport, setShowImport] = useState(false);

  function load() {
    const params = new URLSearchParams({ q, status, limit: "200" });
    api.get(`/contacts?${params}`).then(setData).catch((e) => alert(e.message));
  }
  useEffect(() => { load(); }, [status]);

  async function setContactStatus(c, s) {
    await api.patch(`/contacts/${c.id}`, { status: s });
    load();
  }

  return (
    <Page title="Contacts" actions={<Btn onClick={() => setShowImport((v) => !v)}>Import Excel/CSV</Btn>}>
      {showImport && <ImportWizard onClose={() => setShowImport(false)} onDone={load} />}

      <Card className="p-3 mb-4 flex gap-2 items-center">
        <Input placeholder="Search name / phone / city" value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === "Enter" && load()} className="max-w-xs" />
        <Select value={status} onChange={(e) => setStatus(e.target.value)} className="max-w-xs">
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
        </Select>
        <Btn variant="ghost" onClick={load}>Search</Btn>
        <span className="text-sm text-slate-400 ml-auto">{data.total} contacts</span>
      </Card>

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr>
              <th className="p-3">Name</th><th className="p-3">Phone</th><th className="p-3">Shop</th>
              <th className="p-3">City</th><th className="p-3">Product</th><th className="p-3">Last purchase</th>
              <th className="p-3">Status</th>
            </tr>
          </thead>
          <tbody>
            {data.items.map((c) => (
              <tr key={c.id} className="border-t">
                <td className="p-3">{c.name} {c.opted_out && <span className="text-red-500 text-xs">(opted out)</span>}</td>
                <td className="p-3">{c.phone}</td>
                <td className="p-3">{c.shop_type}</td>
                <td className="p-3">{c.city}</td>
                <td className="p-3">{c.product}</td>
                <td className="p-3">{c.last_purchase_date || "—"}</td>
                <td className="p-3">
                  <Select value={c.status} onChange={(e) => setContactStatus(c, e.target.value)} className="text-xs">
                    {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                  </Select>
                </td>
              </tr>
            ))}
            {data.items.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="7">No contacts yet — import an Excel/CSV to get started.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
