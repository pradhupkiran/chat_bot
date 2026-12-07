import { useEffect, useState } from "react";
import { api } from "../api";
import { Page, Card, Btn, Input, Select, Textarea, Badge } from "../ui.jsx";

const STATUSES = ["new_lead", "contacted", "called", "demo_taken", "purchased", "renewal_due", "not_interested", "old_lead"];

function blankStep() {
  return { delay_days: 3, stop_on_reply: true, body_en: "", body_ml: "", template_name: "", attachment_document_id: "" };
}

function blankForm() {
  return {
    id: null, name: "", group_id: "", trigger_type: "one_off_date",
    date: "", months: 11, days: 0, status: "demo_taken", days_after: 7,
    body_en: "", body_ml: "", template_name: "", attachment_document_id: "", active: true,
    steps: [],
  };
}

/** campaign from the API -> form fields */
function toForm(c) {
  const t = c.trigger || {};
  return {
    ...blankForm(),
    id: c.id, name: c.name, group_id: String(c.group_id), trigger_type: c.trigger_type,
    date: t.date || "", months: t.months ?? 11, days: t.days ?? 0, status: t.status || "demo_taken",
    days_after: t.days_after ?? 7, body_en: c.body_en, body_ml: c.body_ml, template_name: c.template_name,
    attachment_document_id: c.attachment_document_id ? String(c.attachment_document_id) : "", active: c.active,
    steps: (c.steps || []).map((s) => ({ ...s, attachment_document_id: s.attachment_document_id ? String(s.attachment_document_id) : "" })),
  };
}

function MessageFields({ value, onChange, docs, templates }) {
  const set = (k, v) => onChange({ ...value, [k]: v });
  return (
    <>
      <div className="grid md:grid-cols-2 gap-3">
        <div><label className="text-sm">Message (English)</label><Textarea rows={3} value={value.body_en} onChange={(e) => set("body_en", e.target.value)} placeholder="Hi {name}, ..." /></div>
        <div><label className="text-sm">Message (Malayalam)</label><Textarea rows={3} value={value.body_ml} onChange={(e) => set("body_ml", e.target.value)} placeholder="നമസ്കാരം {name}, ..." /></div>
      </div>
      <div className="grid md:grid-cols-2 gap-3">
        <div><label className="text-sm">Cloud API template <span className="text-xs text-slate-400">(only needed outside the 24-hour window)</span></label>
          <Select value={value.template_name} onChange={(e) => set("template_name", e.target.value)}>
            <option value="">— none (send the message text) —</option>
            {templates.map((t) => <option key={t.id} value={t.name}>{t.name} ({t.language}, {t.status})</option>)}
            {value.template_name && !templates.some((t) => t.name === value.template_name) && <option value={value.template_name}>{value.template_name}</option>}
          </Select>
        </div>
        <div><label className="text-sm">Attach a file <span className="text-xs text-slate-400">(sent right after the message; not with templates)</span></label>
          <Select value={value.attachment_document_id} onChange={(e) => set("attachment_document_id", e.target.value)}>
            <option value="">— no attachment —</option>
            {docs.map((d) => <option key={d.id} value={d.id}>{d.filename}</option>)}
          </Select>
        </div>
      </div>
    </>
  );
}

export default function Campaigns() {
  const [campaigns, setCampaigns] = useState([]);
  const [groups, setGroups] = useState([]);
  const [docs, setDocs] = useState([]);
  const [templates, setTemplates] = useState([]);
  const [form, setForm] = useState(blankForm());
  const [show, setShow] = useState(false);

  function load() {
    api.get("/campaigns").then(setCampaigns).catch((e) => alert(e.message));
    api.get("/groups").then(setGroups);
    api.get("/kb/documents").then(setDocs).catch(() => {});
    api.get("/templates").then(setTemplates).catch(() => setTemplates([]));
  }
  useEffect(load, []);

  function set(k, v) { setForm((f) => ({ ...f, [k]: v })); }
  function setStep(i, v) { setForm((f) => ({ ...f, steps: f.steps.map((s, j) => (j === i ? v : s)) })); }
  function addStep() { setForm((f) => ({ ...f, steps: [...f.steps, blankStep()] })); }
  function removeStep(i) { setForm((f) => ({ ...f, steps: f.steps.filter((_, j) => j !== i) })); }

  function payload() {
    let trigger = {};
    if (form.trigger_type === "one_off_date") trigger = { date: form.date };
    if (form.trigger_type === "relative_purchase") trigger = { months: Number(form.months), days: Number(form.days) };
    if (form.trigger_type === "status_based") trigger = { status: form.status, days_after: Number(form.days_after) };
    const docId = (v) => (v ? Number(v) : null);
    return {
      name: form.name, group_id: Number(form.group_id), trigger_type: form.trigger_type, trigger,
      body_en: form.body_en, body_ml: form.body_ml, template_name: form.template_name, active: form.active,
      attachment_document_id: docId(form.attachment_document_id),
      steps: form.steps.map((s) => ({ ...s, delay_days: Number(s.delay_days), attachment_document_id: docId(s.attachment_document_id) })),
    };
  }

  async function save() {
    if (!form.name || !form.group_id) return alert("Name and group are required");
    if (form.trigger_type === "one_off_date" && !form.date) return alert("Pick the date to send on");
    try {
      if (form.id) await api.patch(`/campaigns/${form.id}`, payload());
      else await api.post("/campaigns", payload());
      setForm(blankForm());
      setShow(false);
      load();
    } catch (e) { alert(e.message); }
  }
  function edit(c) { setForm(toForm(c)); setShow(true); window.scrollTo(0, 0); }
  async function run(id) { const r = await api.post(`/campaigns/${id}/run`); alert(`Dispatched ${r.dispatched} message(s).`); load(); }
  async function toggle(c) { await api.patch(`/campaigns/${c.id}`, { ...c, active: !c.active }); load(); }
  async function del(id) { if (confirm("Delete campaign?")) { await api.del(`/campaigns/${id}`); load(); } }

  return (
    <Page title="Campaigns & Follow-ups" actions={
      <Btn onClick={() => {
        if (show && !form.id) return setShow(false);
        setForm(blankForm());
        setShow(true);
      }}>{show && !form.id ? "Close" : "New campaign"}</Btn>
    }>
      {show && (
        <Card className="p-5 mb-5 space-y-3">
          <h2 className="font-semibold">{form.id ? `Edit “${form.name}”` : "New campaign"}</h2>
          <div className="grid md:grid-cols-2 gap-3">
            <div><label className="text-sm">Name</label><Input value={form.name} onChange={(e) => set("name", e.target.value)} /></div>
            <div><label className="text-sm">Target group</label>
              <Select value={form.group_id} onChange={(e) => set("group_id", e.target.value)}>
                <option value="">— choose —</option>
                {groups.map((g) => <option key={g.id} value={g.id}>{g.name} ({g.count})</option>)}
              </Select>
            </div>
          </div>

          <div><label className="text-sm">When to send</label>
            <Select value={form.trigger_type} onChange={(e) => set("trigger_type", e.target.value)}>
              <option value="one_off_date">On a specific date (e.g. December offer)</option>
              <option value="relative_purchase">A set time after last purchase (e.g. renewal)</option>
              <option value="status_based">A set time after a status (e.g. demo, no purchase)</option>
            </Select>
          </div>

          {form.trigger_type === "one_off_date" && (
            <div><label className="text-sm">Send on / after</label><Input type="date" value={form.date} onChange={(e) => set("date", e.target.value)} className="max-w-xs" /></div>
          )}
          {form.trigger_type === "relative_purchase" && (
            <div className="flex gap-3">
              <div><label className="text-sm">Months after purchase</label><Input type="number" value={form.months} onChange={(e) => set("months", e.target.value)} className="max-w-[120px]" /></div>
              <div><label className="text-sm">+ extra days</label><Input type="number" value={form.days} onChange={(e) => set("days", e.target.value)} className="max-w-[120px]" /></div>
            </div>
          )}
          {form.trigger_type === "status_based" && (
            <div className="flex gap-3">
              <div><label className="text-sm">Status</label>
                <Select value={form.status} onChange={(e) => set("status", e.target.value)}>
                  {STATUSES.map((s) => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
                </Select>
              </div>
              <div><label className="text-sm">Days after</label><Input type="number" value={form.days_after} onChange={(e) => set("days_after", e.target.value)} className="max-w-[120px]" /></div>
            </div>
          )}

          <h3 className="text-sm font-semibold text-slate-600 pt-2">Message 1</h3>
          <MessageFields value={form} onChange={(v) => setForm(v)} docs={docs} templates={templates} />
          <p className="text-xs text-slate-400">Use {"{name}"}, {"{product}"}, {"{city}"} as placeholders. Malayalam is sent when provided, else English.</p>

          {form.steps.map((s, i) => (
            <div key={i} className="border-l-4 border-emerald-200 pl-4 space-y-2 pt-2">
              <div className="flex items-center gap-2 flex-wrap text-sm">
                <span className="font-semibold text-slate-600">Follow-up {i + 1} (message {i + 2}):</span>
                <span>send</span>
                <Input type="number" min="0" value={s.delay_days} onChange={(e) => setStep(i, { ...s, delay_days: e.target.value })} className="max-w-[80px]" />
                <span>days after message {i + 1}</span>
                <label className="flex items-center gap-1 ml-2">
                  <input type="checkbox" checked={s.stop_on_reply} onChange={(e) => setStep(i, { ...s, stop_on_reply: e.target.checked })} />
                  only if the customer hasn’t replied
                </label>
                <button className="ml-auto text-red-600 text-xs" onClick={() => removeStep(i)}>Remove</button>
              </div>
              <MessageFields value={s} onChange={(v) => setStep(i, v)} docs={docs} templates={templates} />
            </div>
          ))}
          <div><Btn variant="ghost" onClick={addStep}>+ Add follow-up</Btn></div>
          <p className="text-xs text-slate-400">Follow-ups go out with the hourly scheduler (same business hours, delays and daily cap). A customer who opts out or whose chat a salesperson has taken over gets no more messages.</p>

          <div className="flex gap-2">
            <Btn onClick={save}>{form.id ? "Save changes" : "Create campaign"}</Btn>
            {form.id && <Btn variant="ghost" onClick={() => { setForm(blankForm()); setShow(false); }}>Cancel</Btn>}
          </div>
        </Card>
      )}

      <Card>
        <table className="w-full text-sm">
          <thead className="bg-slate-50 text-slate-500 text-left">
            <tr><th className="p-3">Name</th><th className="p-3">Trigger</th><th className="p-3">Due</th><th className="p-3">Sent</th><th className="p-3">Replied</th><th className="p-3">Active</th><th className="p-3"></th></tr>
          </thead>
          <tbody>
            {campaigns.map((c) => (
              <tr key={c.id} className="border-t align-top">
                <td className="p-3 font-medium">
                  {c.name}
                  {c.steps?.length > 0 && <div className="text-xs text-slate-400 font-normal">+ {c.steps.length} follow-up{c.steps.length > 1 ? "s" : ""}</div>}
                </td>
                <td className="p-3 text-xs">{c.trigger_type} {JSON.stringify(c.trigger)}</td>
                <td className="p-3">{c.due}{c.followups_due > 0 && <div className="text-xs text-slate-500">+{c.followups_due} follow-up</div>}</td>
                <td className="p-3">
                  {c.sent}
                  {c.steps?.length > 0 && (
                    <div className="text-xs text-slate-500">
                      {c.steps.map((s) => `msg ${s.step_no}: ${c.sent_by_step?.[s.step_no] || 0}`).join(" · ")}
                    </div>
                  )}
                </td>
                <td className="p-3">{c.replied}{c.sent > 0 && <span className="text-xs text-slate-400"> ({Math.round((100 * c.replied) / c.sent)}%)</span>}</td>
                <td className="p-3"><Badge color={c.active ? "green" : "slate"}>{c.active ? "on" : "off"}</Badge></td>
                <td className="p-3 text-right space-x-2 whitespace-nowrap">
                  <Btn onClick={() => run(c.id)}>Run now</Btn>
                  <Btn variant="ghost" onClick={() => edit(c)}>Edit</Btn>
                  <Btn variant="ghost" onClick={() => toggle(c)}>{c.active ? "Pause" : "Activate"}</Btn>
                  <Btn variant="danger" onClick={() => del(c.id)}>Delete</Btn>
                </td>
              </tr>
            ))}
            {campaigns.length === 0 && <tr><td className="p-6 text-center text-slate-400" colSpan="7">No campaigns yet.</td></tr>}
          </tbody>
        </table>
      </Card>
    </Page>
  );
}
