import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Textarea, Badge } from "../ui.jsx";

const STATUS_COLOR = { APPROVED: "green", PENDING: "amber", REJECTED: "red", PAUSED: "amber", DISABLED: "red", draft: "slate" };
const FIELD_LABEL = { name: "Customer name", product: "Product", city: "City", shop_type: "Shop type", phone: "Phone", last_purchase_date: "Last purchase date" };

function blank() {
  return { id: null, name: "", language: "en", category: "MARKETING", body: "", params: [] };
}
function countPlaceholders(body) {
  const nums = [...(body || "").matchAll(/{{\s*(\d+)\s*}}/g)].map((m) => Number(m[1]));
  return nums.length ? Math.max(...nums) : 0;
}

export default function Templates() {
  const [rows, setRows] = useState([]);
  const [meta, setMeta] = useState({ fields: [], categories: ["MARKETING", "UTILITY"] });
  const [form, setForm] = useState(null);
  const [msg, setMsg] = useState("");

  function load() { api.get("/templates").then(setRows).catch((e) => alert(e.message)); }
  useEffect(() => { load(); api.get("/templates/fields").then(setMeta).catch(() => {}); }, []);

  const n = countPlaceholders(form?.body);
  function set(k, v) { setForm((f) => ({ ...f, [k]: v })); }
  function setParam(i, v) {
    const p = [...(form.params || [])];
    while (p.length < n) p.push("name");
    p[i] = v;
    set("params", p.slice(0, Math.max(n, 0)));
  }

  async function save() {
    const body = { ...form, params: Array.from({ length: n }, (_, i) => form.params?.[i] || "name") };
    try {
      if (form.id) await api.patch(`/templates/${form.id}`, body);
      else await api.post("/templates", body);
      setForm(null);
      load();
    } catch (e) { alert(e.message); }
  }
  async function submit(t) {
    if (!confirm(`Send “${t.name}” to Meta for approval? After this the wording can only be changed in Meta.`)) return;
    try { await api.post(`/templates/${t.id}/submit`); load(); setMsg(`“${t.name}” submitted — Meta usually reviews within minutes to a day. Click Sync to refresh.`); }
    catch (e) { alert(e.message); }
  }
  async function sync() {
    setMsg("Syncing…");
    try { const r = await api.post("/templates/sync"); setMsg(`Synced ${r.synced} template(s) from Meta (${r.new} new).`); load(); }
    catch (e) { setMsg(e.message); }
  }
  async function del(t) {
    if (!confirm(`Remove “${t.name}” from this list? (It stays in your Meta account.)`)) return;
    await api.del(`/templates/${t.id}`);
    load();
  }

  return (
    <Page title="WhatsApp templates" actions={<>
      <Btn variant="ghost" onClick={sync}>Sync from Meta</Btn>
      <Btn onClick={() => setForm(blank())}>New template</Btn>
    </>}>
      <p className="text-sm text-slate-500 mb-4">
        Cloud API only: to message a customer who hasn’t written in the last 24 hours, WhatsApp requires a template that Meta has approved.
        Create one here and submit it, or create it in Meta Business Manager and click <b>Sync</b>. Choose which customer details fill {"{{1}}"}, {"{{2}}"}…
        Needs the WhatsApp Business Account ID and access token in Settings. QR mode doesn’t use templates.
      </p>
      {msg && <Card className="p-3 mb-4 text-sm">{msg}</Card>}

      {form && (
        <Card className="p-5 mb-5 space-y-3">
          <h2 className="font-semibold">{form.id ? `Edit ${form.name}` : "New template"}</h2>
          {form.status && form.status !== "draft" && <p className="text-xs text-amber-700">Already submitted to Meta: only the field mapping can be changed here.</p>}
          <div className="grid md:grid-cols-3 gap-3">
            <div><label className="text-sm">Name <span className="text-xs text-slate-400">(lowercase, numbers, _)</span></label>
              <Input value={form.name} onChange={(e) => set("name", e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "_"))} placeholder="renewal_reminder" />
            </div>
            <div><label className="text-sm">Language code</label>
              <Input list="tpl-langs" value={form.language} onChange={(e) => set("language", e.target.value)} />
              <datalist id="tpl-langs"><option value="en" /><option value="en_US" /><option value="en_GB" /><option value="ml" /></datalist>
            </div>
            <div><label className="text-sm">Category</label>
              <Select value={form.category} onChange={(e) => set("category", e.target.value)}>
                {meta.categories.map((c) => <option key={c} value={c}>{c}</option>)}
              </Select>
            </div>
          </div>
          <div><label className="text-sm">Message <span className="text-xs text-slate-400">(use {"{{1}}"}, {"{{2}}"}… for details that change per customer)</span></label>
            <Textarea rows={4} value={form.body} onChange={(e) => set("body", e.target.value)} placeholder={"Hi {{1}}, your {{2}} subscription is due for renewal this month. Reply YES to renew."} />
          </div>
          {n > 0 && (
            <div className="space-y-1">
              <label className="text-sm">Fill the placeholders from</label>
              {Array.from({ length: n }, (_, i) => (
                <div key={i} className="flex items-center gap-2 text-sm">
                  <code className="w-12">{`{{${i + 1}}}`}</code>
                  <Select value={form.params?.[i] || "name"} onChange={(e) => setParam(i, e.target.value)} className="max-w-xs">
                    {meta.fields.map((f) => <option key={f} value={f}>{FIELD_LABEL[f] || f}</option>)}
                  </Select>
                </div>
              ))}
            </div>
          )}
          <div className="flex gap-2"><Btn onClick={save}>Save</Btn><Btn variant="ghost" onClick={() => setForm(null)}>Cancel</Btn></div>
        </Card>
      )}

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">Name</th><th className="p-3">Lang</th><th className="p-3">Message</th><th className="p-3">Fills</th><th className="p-3">Status</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id} className="border-t align-top">
                <td className="p-3 font-medium">{t.name}<div className="text-xs text-slate-400">{t.category}</div></td>
                <td className="p-3">{t.language}</td>
                <td className="p-3 text-xs text-slate-600 max-w-md whitespace-pre-wrap">{t.body}</td>
                <td className="p-3 text-xs">{(t.params || []).slice(0, t.placeholders).map((p, i) => <div key={i}>{`{{${i + 1}}}`} = {FIELD_LABEL[p] || p}</div>)}</td>
                <td className="p-3">
                  <Badge color={STATUS_COLOR[t.status] || "slate"}>{t.status}</Badge>
                  {t.rejected_reason && <div className="text-xs text-red-600 mt-1">{t.rejected_reason}</div>}
                </td>
                <td className="p-3 text-right space-x-2 whitespace-nowrap">
                  {t.status === "draft" && <Btn onClick={() => submit(t)}>Submit to Meta</Btn>}
                  <Btn variant="ghost" onClick={() => setForm({ ...t })}>Edit</Btn>
                  <Btn variant="danger" onClick={() => del(t)}>Remove</Btn>
                </td>
              </tr>
            ))}
            {rows.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="6">No templates yet — create one or Sync from Meta.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
